#!/usr/bin/env python3
"""
メシログ: GitHub Actions 用 imozuru 式 自動調査・検証・GitHub JSON 更新スクリプト
- 固定16カテゴリ（うなぎ分離・うどん/そば分離）を sync_osm_places.classify_category と共有
- 実行日の日本時間 (Asia/Tokyo) を基準に、未来のオープン予定店舗は完全除外
- Supabase ではなく GitHub 管理の data/places_<block>.json と data/index.json を直接更新
- 既存の imozuru:* 手動検証済みデータ（closed判定・rating・source_url）は破壊しない
- 6ブロック（北海道・東北 / 関東・甲信越 / 北陸・東海 / 近畿 / 中国・四国 / 九州・沖縄）を週次ローテーション
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_osm_places as base_sync  # noqa: E402
import build_places_json as store_json  # noqa: E402

JST = timezone(timedelta(hours=9))
TODAY_JST = datetime.now(JST).date().isoformat()

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.ru/api/interpreter",
]

# 6ブロック代表調査エリア（south, west, north, east）
BLOCKS: dict[str, dict] = {
    "hokkaido_tohoku": {
        "label": "北海道・東北",
        "areas": [
            ("札幌", (43.02, 141.30, 43.10, 141.40)),
            ("仙台", (38.23, 140.84, 38.29, 140.92)),
            ("旭川", (43.74, 142.33, 43.80, 142.40)),
            ("盛岡", (39.68, 141.12, 39.72, 141.18)),
        ],
    },
    "kanto_koshinetsu": {
        "label": "関東・甲信越",
        "areas": [
            ("東京（新宿・渋谷・銀座）", (35.65, 139.68, 35.72, 139.79)),
            ("横浜", (35.42, 139.60, 35.48, 139.67)),
            ("新潟", (37.89, 139.02, 37.94, 139.09)),
            ("長野", (36.62, 138.16, 36.67, 138.22)),
        ],
    },
    "hokuriku_tokai": {
        "label": "北陸・東海",
        "areas": [
            ("名古屋", (35.14, 136.86, 35.20, 136.94)),
            ("金沢", (36.54, 136.62, 36.59, 136.69)),
            ("富山", (36.67, 137.19, 36.72, 137.24)),
            ("静岡・浜松", (34.69, 137.70, 34.74, 137.76)),
        ],
    },
    "kinki": {
        "label": "近畿",
        "areas": [
            ("大阪（梅田・難波）", (34.65, 135.47, 34.72, 135.53)),
            ("京都", (34.98, 135.73, 35.04, 135.80)),
            ("神戸", (34.67, 135.16, 34.71, 135.22)),
        ],
    },
    "chugoku_shikoku": {
        "label": "中国・四国",
        "areas": [
            ("広島", (34.37, 132.42, 34.42, 132.49)),
            ("岡山", (34.64, 133.90, 34.69, 133.95)),
            ("高松", (34.32, 134.02, 34.37, 134.07)),
            ("松山", (33.82, 132.74, 33.86, 132.79)),
        ],
    },
    "kyushu_okinawa": {
        "label": "九州・沖縄",
        "areas": [
            ("福岡（博多・天神・中洲）", (33.57, 130.38, 33.61, 130.43)),
            ("久留米", (33.30, 130.49, 33.34, 130.54)),
            ("長崎", (32.73, 129.85, 32.77, 129.90)),
            ("那覇", (26.20, 127.66, 26.24, 127.72)),
        ],
    },
}

BLOCK_ORDER = list(BLOCKS.keys())


def is_future_date(date_str: str | None) -> bool:
    """日本時間の今日より未来の日付なら True（開業予定・未開業店舗の除外用）"""
    if not date_str:
        return False
    s = str(date_str).strip().replace("/", "-")
    m_full = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m_full:
        d = f"{m_full.group(1)}-{int(m_full.group(2)):02d}-{int(m_full.group(3)):02d}"
        return d > TODAY_JST
    m_ym = re.match(r"^(\d{4})-(\d{1,2})", s)
    if m_ym:
        ym = f"{m_ym.group(1)}-{int(m_ym.group(2)):02d}"
        return ym > TODAY_JST[:7]
    return False


def build_address(tags: dict) -> str:
    parts = [
        tags.get("addr:province") or tags.get("addr:state") or "",
        tags.get("addr:city") or "",
        tags.get("addr:suburb") or tags.get("addr:quarter") or "",
        tags.get("addr:street") or "",
        tags.get("addr:housenumber") or "",
    ]
    addr = "".join(p for p in parts if p).strip()
    level = tags.get("level") or ""
    if level and addr and f"{level}F" not in addr:
        addr = f"{addr} {level}F"
    return addr


def fetch_overpass(bbox: tuple[float, float, float, float]) -> list[dict]:
    s, w, n, e = bbox
    query = f"""
[out:json][timeout:25];
(
  node["amenity"~"^(restaurant|cafe|fast_food|bar|pub|izakaya|ice_cream)$"]["name"]({s},{w},{n},{e});
  way["amenity"~"^(restaurant|cafe|fast_food|bar|pub|izakaya|ice_cream)$"]["name"]({s},{w},{n},{e});
  node["shop"~"^(bakery|pastry|confectionery|chocolate|ice_cream)$"]["name"]({s},{w},{n},{e});
  node["disused:amenity"~"^(restaurant|cafe|fast_food|bar|pub|izakaya)$"]["name"]({s},{w},{n},{e});
  node["was:amenity"~"^(restaurant|cafe|fast_food|bar|pub|izakaya)$"]["name"]({s},{w},{n},{e});
);
out center 250;
""".strip()
    body = urllib.parse.urlencode({"data": query}).encode("utf-8")
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(
                endpoint,
                data=body,
                headers={"User-Agent": "meshilog-imozuru-sync/2.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                return payload.get("elements") or []
        except Exception as exc:
            print(f"[warn] Overpass failed ({endpoint}): {exc}")
    return []


def transform_element(el: dict) -> tuple[dict | None, str]:
    """戻り値: (row_or_none, reason) — reason は 'open' / 'closed' / 'skip_future' / 'skip_invalid'"""
    tags = el.get("tags") or {}
    name = (tags.get("name") or "").strip()
    if not name:
        return None, "skip_invalid"
    lat = el.get("lat") or (el.get("center") or {}).get("lat")
    lng = el.get("lon") or (el.get("center") or {}).get("lon")
    if lat is None or lng is None:
        return None, "skip_invalid"

    start_date = tags.get("start_date") or tags.get("opening_date") or ""
    end_date = tags.get("end_date") or ""
    is_closed = bool(
        tags.get("disused:amenity")
        or tags.get("was:amenity")
        or (end_date and not is_future_date(end_date))
    )

    if not is_closed and is_future_date(start_date):
        return None, "skip_future"

    categories = base_sync.classify_categories(tags)
    category = categories[0]
    osm_id = f"osm:{el.get('type')}/{el.get('id')}"
    source_url = tags.get("website") or tags.get("contact:website") or f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}"
    row = {
        "osm_id": osm_id,
        "shop_name": name,
        "category": category,
        "categories": categories,
        "address": build_address(tags) or None,
        "lat": round(float(lat), 6),
        "lng": round(float(lng), 6),
        "status": "closed" if is_closed else "open",
        "first_seen_at": start_date if (start_date and not is_future_date(start_date)) else None,
        "closed_at": end_date if (is_closed and end_date) else None,
        "source_url": source_url,
        "rating": None,
        "is_featured": False,
    }
    return row, ("closed" if is_closed else "open")


def select_blocks(requested: str) -> list[str]:
    req = (requested or "auto").strip().lower()
    if req == "all":
        return BLOCK_ORDER
    if req in BLOCKS:
        return [req]
    week_num = datetime.now(JST).isocalendar().week
    return [BLOCK_ORDER[week_num % len(BLOCK_ORDER)]]


def write_summary(lines: list[str]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    text = "\n".join(lines) + "\n"
    print(text)
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(text)


def main() -> int:
    dry_run = (os.environ.get("DRY_RUN") or "false").lower() == "true"
    block_arg = os.environ.get("BLOCK_ID") or "auto"

    target_blocks = select_blocks(block_arg)
    upserted_open = 0
    upserted_closed = 0
    skipped_future = 0
    skipped_invalid = 0
    total_added = 0
    total_updated = 0
    total_unique = 0
    ambiguous_rows: dict[str, dict] = {}

    for bid in target_blocks:
        info = BLOCKS[bid]
        rows_by_id: dict[str, dict] = {}
        print(f"=== 調査ブロック: {info['label']} ({bid}) ===")
        for city, bbox in info["areas"]:
            elements = fetch_overpass(bbox)
            print(f"  - {city}: OSM {len(elements)}件取得")
            for el in elements:
                row, status = transform_element(el)
                if status == "skip_future":
                    skipped_future += 1
                    continue
                if status == "skip_invalid" or row is None:
                    skipped_invalid += 1
                    continue
                rows_by_id[row["osm_id"]] = row
                if row.get("category") in ("レストラン", "その他") and not (el.get("tags") or {}).get("cuisine"):
                    ambiguous_rows[row["osm_id"]] = {
                        "shop_name": row["shop_name"],
                        "category": row["category"],
                        "address": row.get("address") or city,
                        "source_url": row.get("source_url") or "",
                    }
                if status == "closed":
                    upserted_closed += 1
                else:
                    upserted_open += 1

        block_rows = list(rows_by_id.values())
        total_unique += len(block_rows)
        if not dry_run and block_rows:
            added, updated = store_json.upsert_block_places(bid, block_rows)
            total_added += added
            total_updated += updated
            print(f"  -> data/places_{bid}.json: +{added} 追加 / {updated} 更新")

    manifest_total = None
    if not dry_run:
        manifest = store_json.rebuild_manifest(strict=True)
        manifest_total = manifest["total_count"]

    summary_lines = [
        "## メシログ imozuru GitHub JSON 自動同期レポート",
        f"- **基準日（日本時間）**: `{TODAY_JST}`",
        f"- **対象ブロック**: {', '.join(BLOCKS[b]['label'] for b in target_blocks)}",
        f"- **実行モード**: {'DRY RUN（ファイル更新なし）' if dry_run else '本番更新（data/places_*.json・data/index.json のみ更新）'}",
        f"- **営業中（取得対象）**: {upserted_open}件",
        f"- **閉店検知（closed 記録）**: {upserted_closed}件",
        f"- **未来情報として除外**: {skipped_future}件",
        f"- **座標/店名不足で除外**: {skipped_invalid}件",
        f"- **ユニーク処理件数**: {total_unique}件（新規 +{total_added} / 更新 {total_updated}）",
    ]
    if manifest_total is not None:
        summary_lines.append(f"- **全国JSON合計**: {manifest_total}件")
    amb_list = list(ambiguous_rows.values())
    summary_lines.append(f"- **要imozuru確認（cuisine未設定のレストラン/その他）**: {len(amb_list)}件")
    if amb_list:
        summary_lines.append("")
        summary_lines.append("### 判定しにくい店舗（要imozuru確認・最大40件）")
        summary_lines.append("| 店名 | 暫定カテゴリ | エリア/住所 | 出典 |")
        summary_lines.append("| :--- | :--- | :--- | :--- |")
        for a in amb_list[:40]:
            nm = str(a["shop_name"]).replace("|", "｜")
            ad = str(a["address"]).replace("|", "｜")
            ur = a["source_url"]
            link = f"[リンク]({ur})" if ur else "—"
            summary_lines.append(f"| {nm} | {a['category']} | {ad} | {link} |")
    write_summary(summary_lines)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
