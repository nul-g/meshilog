#!/usr/bin/env python3
"""
メシログ: ユーザー登録済み（特に過去・閉店・曖昧）店舗の週次裏取りスクリプト
- ユーザーの思い出（shop_name / address / lat / lng / comment / image_path）は絶対に自動上書きしない
- data/places_*.json（公式・imozuru検証済みマスター）および OpenStreetMap Nominatim で照合し、
  信頼度 >= 0.72 の差異がある候補のみ verification_status='suggested' と verification_suggestion(jsonb) を書き込む
- すでに公式マスターと一致している記録は verification_status='verified' を記録する
- GitHub Actions から週次（日曜 04:30 JST）または手動実行
"""
from __future__ import annotations

import json
import math
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
JST = timezone(timedelta(hours=9))
NOW_ISO = datetime.now(JST).isoformat(timespec="seconds")

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
CONFIDENCE_THRESHOLD = 0.72
COORD_DIFF_METERS_THRESHOLD = 50.0
MAX_REVIEWS_PER_RUN = int(os.environ.get("MAX_REVIEWS_PER_RUN") or "80")

ALLOWED_CATEGORIES = {
    'ラーメン', 'うどん', 'そば', 'レストラン', '居酒屋', 'カフェ', '喫茶',
    'スイーツ', 'パン', '和食', '定食', '焼肉', '鉄板', '寿司', '海鮮',
    'うなぎ', 'カレー', 'エスニック', '中華', '洋食', 'イタリアン',
    'ファストフード', '駅弁', 'その他'
}


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", str(text)).lower().strip()
    s = re.sub(r"[（）()\[\]「」『』・、。,.!！?？\s\-ー―_／/]", "", s)
    return s


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def name_similarity(a: str, b: str) -> float:
    na, nb = normalize_text(a), normalize_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        shorter, longer = (na, nb) if len(na) <= len(nb) else (nb, na)
        if len(shorter) >= 2:
            return max(0.82, len(shorter) / len(longer))
    return SequenceMatcher(None, na, nb).ratio()


def load_local_master() -> list[dict]:
    index_path = DATA_DIR / "index.json"
    if not index_path.exists():
        return []
    with index_path.open("r", encoding="utf-8") as f:
        idx = json.load(f)
    items: list[dict] = []
    for block in idx.get("blocks") or []:
        p = ROOT / block["file"]
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        rows = data.get("places", []) if isinstance(data, dict) else data
        for r in rows:
            if r.get("lat") is not None and r.get("lng") is not None:
                items.append(r)
    return items


def match_against_local_master(review: dict, master: list[dict]) -> tuple[dict | None, float]:
    r_name = review.get("shop_name") or ""
    r_lat = review.get("lat")
    r_lng = review.get("lng")
    if not r_name or r_lat is None or r_lng is None:
        return None, 0.0

    best_item = None
    best_score = 0.0
    for m in master:
        m_name = m.get("shop_name") or ""
        sim = name_similarity(r_name, m_name)
        if sim < 0.55:
            continue
        dist_m = haversine_m(float(r_lat), float(r_lng), float(m["lat"]), float(m["lng"]))
        if dist_m > 3000:
            # 3km超離れている場合は同名別店舗リスクが高いため大幅減点
            score = sim * 0.5
        elif dist_m <= 150:
            score = min(1.0, sim * 0.85 + 0.15)
        elif dist_m <= 800:
            score = min(0.95, sim * 0.80 + 0.10)
        else:
            score = sim * 0.78

        if score > best_score:
            best_score = score
            best_item = m
    return best_item, round(best_score, 3)


def query_nominatim(shop_name: str, lat: float | None, lng: float | None) -> tuple[dict | None, float]:
    params = {
        "q": shop_name,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": 3,
        "countrycodes": "jp",
    }
    if lat is not None and lng is not None:
        d = 0.05
        params["viewbox"] = f"{lng - d},{lat + d},{lng + d},{lat - d}"
        params["bounded"] = 0
    url = f"{NOMINATIM_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "meshilog-user-spot-verifier/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            results = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"[warn] Nominatim lookup failed for {shop_name}: {exc}")
        return None, 0.0

    best_cand = None
    best_score = 0.0
    for item in results or []:
        c_name = (item.get("name") or "").strip()
        if not c_name:
            continue
        c_lat = float(item["lat"])
        c_lng = float(item["lon"])
        sim = name_similarity(shop_name, c_name)
        if sim < 0.65:
            continue
        dist_m = haversine_m(float(lat), float(lng), c_lat, c_lng) if (lat is not None and lng is not None) else 9999.0
        if dist_m > 3000:
            continue
        score = min(0.95, sim * 0.8 + (0.15 if dist_m <= 200 else 0.08))
        if score > best_score:
            best_score = score
            addr_text = item.get("display_name") or ""
            # 日本向けに逆順や郵便番号を軽く整形（完全一致でなければ提案に使う）
            addr_clean = re.sub(r",?\s*日本\s*$", "", addr_text).strip()
            best_cand = {
                "shop_name": c_name,
                "category": None,
                "address": addr_clean or None,
                "lat": round(c_lat, 6),
                "lng": round(c_lng, 6),
                "status": "open",
                "closed_at": None,
                "source_url": f"https://www.openstreetmap.org/{item.get('osm_type', 'node')}/{item.get('osm_id', '')}",
            }
    return best_cand, round(best_score, 3)


def has_meaningful_diff(review: dict, cand: dict) -> bool:
    r_name = (review.get("shop_name") or "").strip()
    c_name = (cand.get("shop_name") or "").strip()
    if c_name and r_name != c_name:
        return True
    r_addr = (review.get("address") or "").strip()
    c_addr = (cand.get("address") or "").strip()
    if c_addr and (not r_addr or len(r_addr) < 6 or r_addr != c_addr):
        return True
    if cand.get("lat") is not None and cand.get("lng") is not None and review.get("lat") is not None and review.get("lng") is not None:
        if haversine_m(float(review["lat"]), float(review["lng"]), float(cand["lat"]), float(cand["lng"])) > COORD_DIFF_METERS_THRESHOLD:
            return True
    if cand.get("status") == "closed":
        return True
    return False


def build_suggestion_payload(cand: dict, confidence: float, matched_by: str) -> dict:
    cat = cand.get("category")
    if cat not in ALLOWED_CATEGORIES:
        cat = None
    return {
        "shop_name": cand.get("shop_name"),
        "category": cat,
        "address": cand.get("address"),
        "lat": round(float(cand["lat"]), 6) if cand.get("lat") is not None else None,
        "lng": round(float(cand["lng"]), 6) if cand.get("lng") is not None else None,
        "status": cand.get("status") or "open",
        "closed_at": cand.get("closed_at"),
        "source_url": cand.get("source_url"),
        "confidence": confidence,
        "matched_by": matched_by,
        "checked_at": NOW_ISO,
    }


def supabase_request(url: str, key: str, method: str = "GET", payload: dict | None = None) -> list | dict | None:
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else None


def write_summary(lines: list[str]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    text = "\n".join(lines) + "\n"
    print(text)
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(text)


def main() -> int:
    supabase_url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    service_key = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    dry_run = (os.environ.get("DRY_RUN") or "false").lower() == "true"
    use_nominatim = (os.environ.get("USE_NOMINATIM") or "true").lower() == "true"

    master = load_local_master()
    print(f"[info] Loaded local master: {len(master)} verified places")

    if not supabase_url or not service_key:
        write_summary([
            "## メシログ 過去店舗裏取りレポート",
            "- ⚠️ `SUPABASE_URL` または `SUPABASE_SERVICE_ROLE_KEY` が未設定のためスキップしました。",
            f"- ローカルマスター読込件数: {len(master)}件",
        ])
        return 0

    query_url = (
        f"{supabase_url}/rest/v1/spot_reviews"
        "?select=id,shop_name,category,address,lat,lng,visit_date,verification_status"
        "&verification_status=eq.unverified"
        f"&order=created_at.desc&limit={MAX_REVIEWS_PER_RUN}"
    )
    try:
        reviews = supabase_request(query_url, service_key, method="GET") or []
    except Exception as exc:
        write_summary([
            "## メシログ 過去店舗裏取りレポート",
            f"- ❌ `spot_reviews` 取得エラー（`ALTER TABLE` 未実行の可能性があります）: `{exc}`",
        ])
        return 0

    suggested_cnt = 0
    verified_cnt = 0
    unchanged_cnt = 0
    report_rows: list[str] = []

    for rev in reviews:
        cand, conf = match_against_local_master(rev, master)
        matched_by = "local_master"
        if (cand is None or conf < CONFIDENCE_THRESHOLD) and use_nominatim:
            time.sleep(1.1)  # Nominatim レート制限遵守
            nom_cand, nom_conf = query_nominatim(rev.get("shop_name") or "", rev.get("lat"), rev.get("lng"))
            if nom_cand and nom_conf > conf:
                cand, conf = nom_cand, nom_conf
                matched_by = "osm_nominatim"

        if cand is None or conf < CONFIDENCE_THRESHOLD:
            unchanged_cnt += 1
            continue

        patch_url = f"{supabase_url}/rest/v1/spot_reviews?id=eq.{urllib.parse.quote(str(rev['id']))}"
        if has_meaningful_diff(rev, cand):
            suggestion = build_suggestion_payload(cand, conf, matched_by)
            patch_body = {
                "verification_status": "suggested",
                "verification_suggestion": suggestion,
                "verified_at": NOW_ISO,
                "verification_note": f"{matched_by} で候補検出 (信頼度 {conf:.2f})",
            }
            suggested_cnt += 1
            report_rows.append(
                f"| {rev.get('shop_name')} | {cand.get('shop_name')} | {cand.get('status') or 'open'} | {conf:.2f} | {matched_by} |"
            )
        else:
            patch_body = {
                "verification_status": "verified",
                "verification_suggestion": None,
                "verified_at": NOW_ISO,
                "verification_note": f"{matched_by} で一致確認 (信頼度 {conf:.2f})",
            }
            verified_cnt += 1

        if not dry_run:
            try:
                supabase_request(patch_url, service_key, method="PATCH", payload=patch_body)
            except Exception as exc:
                print(f"[warn] PATCH failed for {rev.get('id')}: {exc}")

    lines = [
        "## メシログ ユーザー登録店舗 週次裏取りレポート",
        f"- **実行日時 (JST)**: `{NOW_ISO}`",
        f"- **モード**: {'DRY RUN（DB更新なし）' if dry_run else '本番更新（承認待ち候補の記録のみ／元データは上書きせず）'}",
        f"- **対象（unverified）**: {len(reviews)}件",
        f"- **修正候補あり（ユーザー承認待ち）**: {suggested_cnt}件",
        f"- **既存情報で一致確認**: {verified_cnt}件",
        f"- **該当候補なし／要手動確認**: {unchanged_cnt}件",
    ]
    if report_rows:
        lines.extend([
            "",
            "| ユーザー登録店名 | 裏取り候補名 | 営業状態 | 信頼度 | 照合元 |",
            "| :--- | :--- | :--- | ---: | :--- |",
            *report_rows[:40],
        ])
    write_summary(lines)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
