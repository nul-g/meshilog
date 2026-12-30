#!/usr/bin/env python3
"""
メシログ: data/seed_*.json の未測位レコードを国土地理院 AddressSearch API で測位し、
6ブロックJSON (data/places_*.json) と data/index.json へ安全にマージするスクリプト。
- 推測値は一切使わず、国土地理院APIが返したWGS84座標のみを採用
- 既存マスター店舗と重複する場合はカテゴリ・closed状態・source_urlを非破壊でマージ
- 実行日の日本時間 (Asia/Tokyo) を基準に未来オープン店を除外
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SEED_FILES = sorted(DATA_DIR.glob("seed_*.json"))

JST = timezone(timedelta(hours=9))
TODAY_JST = datetime.now(JST).date().isoformat()
USER_AGENT = "meshilog-geocode-seeds/1.0 (https://github.com/nul-g/meshilog)"

ALLOWED_BLOCKS = (
    "hokkaido_tohoku",
    "kanto_koshinetsu",
    "hokuriku_tokai",
    "kinki",
    "chugoku_shikoku",
    "kyushu_okinawa",
)
BLOCK_LABELS = {
    "hokkaido_tohoku": "北海道・東北",
    "kanto_koshinetsu": "関東・甲信越",
    "hokuriku_tokai": "北陸・東海",
    "kinki": "近畿",
    "chugoku_shikoku": "中国・四国",
    "kyushu_okinawa": "九州・沖縄",
}


def norm_key(s: str) -> str:
    return re.sub(r"[\s\u3000・‐\-ー_（）()]+", "", str(s or "").lower())


def strip_building(address: str) -> str:
    """ビル名・階数を落として国土地理院AddressSearchに通りやすい番地形式へ整形"""
    s = str(address or "").strip()
    m = re.match(r"^(.+?(?:\d+丁目)?\d+(?:[-ー−]\d+){0,3}(?:番地?)?)", s)
    return m.group(1) if m else s


def gsi_geocode(address: str) -> tuple[float, float] | None:
    """国土地理院 AddressSearch API で住所→(lat, lng) を取得"""
    candidates = [address.strip()]
    short = strip_building(address)
    if short and short != address.strip():
        candidates.append(short)
    for q in candidates:
        if not q:
            continue
        url = f"https://msearch.gsi.go.jp/address-search/AddressSearch?q={urllib.parse.quote(q)}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            print(f"[warn] GSI error for {q}: {exc}")
            continue
        if isinstance(data, list) and data:
            coords = data[0].get("geometry", {}).get("coordinates")
            if isinstance(coords, list) and len(coords) >= 2:
                lng, lat = float(coords[0]), float(coords[1])
                if 20.0 <= lat <= 46.5 and 122.0 <= lng <= 154.5:
                    return round(lat, 6), round(lng, 6)
    return None


def make_osm_id(seed_name: str, block: str, shop_name: str, lat: float, lng: float) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", seed_name.lower()).strip("_") or "seed"
    return f"imozuru:{slug}:{block}:{norm_key(shop_name)[:24]}:{lat:.4f}_{lng:.4f}"


def is_future_open(first_seen_at: str, is_closed: bool) -> bool:
    if is_closed or not first_seen_at:
        return False
    s = str(first_seen_at).strip().replace("/", "-")
    m_full = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m_full:
        d = f"{m_full.group(1)}-{int(m_full.group(2)):02d}-{int(m_full.group(3)):02d}"
        return d > TODAY_JST
    m_ym = re.match(r"^(\d{4})-(\d{1,2})", s)
    if m_ym:
        ym = f"{m_ym.group(1)}-{int(m_ym.group(2)):02d}"
        return ym > TODAY_JST[:7]
    return False


def main() -> None:
    if not SEED_FILES:
        print("No seed_*.json files found.")
        return

    # Load existing 6 block files
    blocks_data: dict[str, list[dict]] = {}
    for b in ALLOWED_BLOCKS:
        fp = DATA_DIR / f"places_{b}.json"
        if fp.exists():
            blocks_data[b] = json.loads(fp.read_text(encoding="utf-8"))
        else:
            blocks_data[b] = []

    total_geocoded = 0
    total_added = 0
    total_merged = 0
    total_skipped = 0

    for seed_path in SEED_FILES:
        rows = json.loads(seed_path.read_text(encoding="utf-8"))
        seed_changed = False
        for row in rows:
            block = row.get("block")
            if block not in ALLOWED_BLOCKS:
                total_skipped += 1
                continue
            is_closed = row.get("status") == "closed"
            if is_future_open(row.get("first_seen_at", ""), is_closed):
                total_skipped += 1
                continue

            if row.get("lat") is None or row.get("lng") is None:
                res = gsi_geocode(row.get("address", ""))
                if res:
                    row["lat"], row["lng"] = res
                    seed_changed = True
                    total_geocoded += 1
                else:
                    print(f"[skip] unresolvable address: {row.get('shop_name')} ({row.get('address')})")
                    total_skipped += 1
                time.sleep(0.25)

            lat, lng = row.get("lat"), row.get("lng")
            if lat is None or lng is None:
                continue

            shop_name = str(row.get("shop_name", "")).strip()
            cats = list(row.get("categories") or [row.get("category") or "日本酒居酒屋"])
            primary = row.get("category") or cats[0]

            # Match existing shop in same block by normalized name + close coordinate (~200m)
            existing = None
            target_key = norm_key(shop_name)
            for ex in blocks_data[block]:
                if norm_key(ex.get("shop_name", "")) == target_key:
                    if ex.get("lat") is not None and ex.get("lng") is not None:
                        if abs(float(ex["lat"]) - float(lat)) < 0.002 and abs(float(ex["lng"]) - float(lng)) < 0.002:
                            existing = ex
                            break

            if existing is not None:
                merged_cats = list(existing.get("categories") or ([existing["category"]] if existing.get("category") else []))
                for c in cats:
                    if c not in merged_cats:
                        merged_cats.append(c)
                existing["categories"] = merged_cats
                if is_closed and existing.get("status") != "closed":
                    existing["status"] = "closed"
                if row.get("closed_at") and not existing.get("closed_at"):
                    existing["closed_at"] = row["closed_at"]
                if row.get("first_seen_at") and not existing.get("first_seen_at"):
                    existing["first_seen_at"] = row["first_seen_at"]
                if row.get("source_url") and not existing.get("source_url"):
                    existing["source_url"] = row["source_url"]
                total_merged += 1
            else:
                record = {
                    "osm_id": make_osm_id(seed_path.stem, block, shop_name, float(lat), float(lng)),
                    "shop_name": shop_name,
                    "category": primary,
                    "categories": cats,
                    "address": str(row.get("address", "")).strip(),
                    "lat": float(lat),
                    "lng": float(lng),
                    "status": "closed" if is_closed else "open",
                    "first_seen_at": str(row.get("first_seen_at") or ""),
                    "closed_at": str(row.get("closed_at") or ""),
                    "source_url": str(row.get("source_url") or ""),
                    "is_featured": False,
                }
                if row.get("note"):
                    record["note"] = row["note"]
                blocks_data[block].append(record)
                total_added += 1

        if seed_changed:
            seed_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Write updated block JSONs & index.json
    now_iso = datetime.now(JST).isoformat(timespec="seconds")
    index_blocks = []
    total_all = 0
    open_all = 0
    closed_all = 0

    for b in ALLOWED_BLOCKS:
        items = blocks_data[b]
        items.sort(key=lambda x: (0 if x.get("status") == "open" else 1, x.get("shop_name", "")))
        fp = DATA_DIR / f"places_{b}.json"
        fp.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        cnt = len(items)
        op = sum(1 for x in items if x.get("status") != "closed")
        cl = cnt - op
        total_all += cnt
        open_all += op
        closed_all += cl
        index_blocks.append({
            "id": b,
            "label": BLOCK_LABELS[b],
            "file": f"data/places_{b}.json",
            "count": cnt,
            "open_count": op,
            "closed_count": cl,
        })

    manifest = {
        "schema_version": 1,
        "updated_at": now_iso,
        "total_count": total_all,
        "open_count": open_all,
        "closed_count": closed_all,
        "blocks": index_blocks,
        "total": total_all,
        "generated_at": now_iso,
    }
    (DATA_DIR / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"GEOCODE_SEEDS_OK geocoded={total_geocoded} added={total_added} merged={total_merged} skipped={total_skipped} total={total_all}")


if __name__ == "__main__":
    main()
