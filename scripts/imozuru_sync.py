"""
メシログ: GitHub Actions 用 imozuru 式 自動調査・検証・Supabase 同期スクリプト
- 固定16カテゴリ（うなぎ分離・うどん/そば分離）を sync_osm_places.classify_category と共有
- 実行日の日本時間 (Asia/Tokyo) を基準に、未来のオープン予定店舗は完全除外
- public.master_places のみを on_conflict=osm_id で更新し、public.spot_reviews は一切変更・削除しない
- 6ブロック（北海道・東北 / 関東・甲信越 / 北陸・東海 / 近畿 / 中国・四国 / 九州・沖縄）を週次ローテーション
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

# 同じディレクトリにある sync_osm_places.py の 16カテゴリ判定ロジックを共有
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_osm_places as base_sync  # noqa: E402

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
                headers={"User-Agent": "meshilog-imozuru-sync/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                return payload.get("elements") or []
        except Exception as exc:
            print(f"[warn] Overpass failed ({endpoint}): {exc}")
    return []


def supabase_request(url: str, key: str, path: str, method: str = "GET", payload=None, extra_headers=None):
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(f"{url}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8")
        return json.loads(text) if text else None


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

    # 未来の開業予定店舗は登録しない（今行ってレビューを書ける開業済み店舗のみ）
    if not is_closed and is_future_date(start_date):
        return None, "skip_future"

    category = base_sync.classify_category(tags)
    osm_id = f"osm:{el.get('type')}/{el.get('id')}"
    source_url = tags.get("website") or tags.get("contact:website") or f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}"
    row = {
        "osm_id": osm_id,
        "shop_name": name,
        "category": category,
        "address": build_address(tags),
        "lat": round(float(lat), 6),
        "lng": round(float(lng), 6),
        "status": "closed" if is_closed else "open",
        "closed_at": end_date if (is_closed and end_date) else None,
        "source_url": source_url,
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
    supabase_url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ""
    dry_run = (os.environ.get("DRY_RUN") or "false").lower() == "true"
    block_arg = os.environ.get("BLOCK_ID") or "auto"

    if not dry_run and (not supabase_url or not service_key):
        print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required unless DRY_RUN=true", file=sys.stderr)
        return 1

    target_blocks = select_blocks(block_arg)
    upserted_open = 0
    upserted_closed = 0
    skipped_future = 0
    skipped_invalid = 0
    rows_by_id: dict[str, dict] = {}

    for bid in target_blocks:
        info = BLOCKS[bid]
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
                if status == "closed":
                    upserted_closed += 1
                else:
                    upserted_open += 1

    rows = list(rows_by_id.values())
    if not dry_run and rows:
        chunk_size = 200
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i : i + chunk_size]
            supabase_request(
                supabase_url,
                service_key,
                "/rest/v1/master_places?on_conflict=osm_id",
                method="POST",
                payload=chunk,
                extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
            )

    summary_lines = [
        "## メシログ imozuru 自動同期レポート",
        f"- **基準日（日本時間）**: `{TODAY_JST}`",
        f"- **対象ブロック**: {', '.join(BLOCKS[b]['label'] for b in target_blocks)}",
        f"- **実行モード**: {'DRY RUN（DB書き込みなし）' if dry_run else '本番同期（master_places のみ更新・spot_reviews 不変）'}",
        f"- **営業中（検証・反映対象）**: {upserted_open}件",
        f"- **閉店検知（closed 記録）**: {upserted_closed}件",
        f"- **未来情報として除外**: {skipped_future}件",
        f"- **座標/店名不足で除外**: {skipped_invalid}件",
        f"- **ユニーク同期件数**: {len(rows)}件",
    ]
    write_summary(summary_lines)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
