#!/usr/bin/env python3
"""
Validate the 6-block GitHub JSON store master files under data/
and rebuild data/index.json manifest with counts and JST timestamp.
"""
import json
import os
import sys
from datetime import datetime, timezone, timedelta

ALLOWED_CATEGORIES = {
    'ラーメン', 'うどん', 'そば', 'レストラン', '居酒屋', 'カフェ・喫茶',
    'スイーツ・パン', '和食・定食', '焼肉・鉄板', '寿司・海鮮', 'うなぎ',
    'カレー・エスニック', '中華', '洋食・イタリアン', 'ファストフード', 'その他'
}

BLOCKS = [
    ("hokkaido_tohoku", "北海道・東北"),
    ("kanto_koshinetsu", "関東・甲信越"),
    ("hokuriku_tokai", "北陸・東海"),
    ("kinki", "近畿"),
    ("chugoku_shikoku", "中国・四国"),
    ("kyushu_okinawa", "九州・沖縄"),
]

def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(repo_root, "data")
    os.makedirs(data_dir, exist_ok=True)

    today_jst = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
    now_jst = datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")

    seen_ids = set()
    manifest_blocks = []
    total = total_open = total_closed = 0

    for bid, label in BLOCKS:
        fname = f"places_{bid}.json"
        fpath = os.path.join(data_dir, fname)
        if not os.path.exists(fpath):
            print(f"ERROR: Missing {fpath}", file=sys.stderr)
            sys.exit(1)
        with open(fpath, "r", encoding="utf-8") as f:
            items = json.load(f)
        if not isinstance(items, list):
            print(f"ERROR: {fname} must be a JSON array", file=sys.stderr)
            sys.exit(1)

        cleaned = []
        for idx, item in enumerate(items):
            osm_id = str(item.get("osm_id") or "").strip()
            name = str(item.get("shop_name") or "").strip()
            cat = str(item.get("category") or "").strip()
            status = str(item.get("status") or "open").strip()
            lat = item.get("lat")
            lng = item.get("lng")

            if not osm_id or not name:
                print(f"ERROR: {fname}[{idx}] missing osm_id or shop_name", file=sys.stderr)
                sys.exit(1)
            if osm_id in seen_ids:
                print(f"ERROR: duplicate osm_id across blocks: {osm_id}", file=sys.stderr)
                sys.exit(1)
            seen_ids.add(osm_id)
            if cat not in ALLOWED_CATEGORIES:
                print(f"ERROR: {fname}[{idx}] invalid category '{cat}' for {name}", file=sys.stderr)
                sys.exit(1)
            if status not in ("open", "closed"):
                print(f"ERROR: {fname}[{idx}] invalid status '{status}' for {name}", file=sys.stderr)
                sys.exit(1)
            if lat is None or lng is None or not (20 <= float(lat) <= 46 and 122 <= float(lng) <= 154):
                print(f"ERROR: {fname}[{idx}] invalid JP coords ({lat}, {lng}) for {name}", file=sys.stderr)
                sys.exit(1)

            # Exclude future-opening open shops (JST anchor)
            first_seen = str(item.get("first_seen_at") or "")[:10]
            if status != "closed" and first_seen and len(first_seen) == 10 and first_seen > today_jst:
                print(f"SKIP future-opening shop: {name} ({first_seen})")
                continue

            cleaned.append(item)

        cleaned.sort(key=lambda x: (x.get("status") == "closed", x.get("category", ""), x.get("shop_name", "")))
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(cleaned, f, ensure_ascii=False, indent=2)

        open_c = sum(1 for x in cleaned if x.get("status") != "closed")
        closed_c = sum(1 for x in cleaned if x.get("status") == "closed")
        total += len(cleaned)
        total_open += open_c
        total_closed += closed_c
        manifest_blocks.append({
            "id": bid,
            "label": label,
            "file": f"data/{fname}",
            "count": len(cleaned),
            "open_count": open_c,
            "closed_count": closed_c,
        })
        print(f"OK {fname}: {len(cleaned)} shops (open={open_c}, closed={closed_c})")

    manifest = {
        "schema_version": 1,
        "updated_at": now_jst,
        "total_count": total,
        "open_count": total_open,
        "closed_count": total_closed,
        "blocks": manifest_blocks,
    }
    with open(os.path.join(data_dir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Manifest updated: total={total} (open={total_open}, closed={total_closed})")

if __name__ == "__main__":
    main()
