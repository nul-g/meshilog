#!/usr/bin/env python3
"""
Validate and maintain the 6-block GitHub JSON store master files under data/
and rebuild data/index.json manifest with counts and JST timestamp.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone, timedelta

ALLOWED_CATEGORIES = {
    'ラーメン', 'うどん', 'そば', 'レストラン', '居酒屋', 'カフェ', '喫茶',
    'スイーツ', 'パン', '和食', '定食', 'とんかつ', '焼肉', '鉄板', '寿司', '海鮮', 'うなぎ',
    'カレー', 'エスニック', '中華', '洋食', 'イタリアン', 'ファストフード', '日本酒居酒屋', '駅弁', 'その他'
}

BLOCKS = [
    ("hokkaido_tohoku", "北海道・東北"),
    ("kanto_koshinetsu", "関東・甲信越"),
    ("hokuriku_tokai", "北陸・東海"),
    ("kinki", "近畿"),
    ("chugoku_shikoku", "中国・四国"),
    ("kyushu_okinawa", "九州・沖縄"),
]

BLOCK_PREFS = {
    "hokkaido_tohoku": ('北海道', '青森', '岩手', '宮城', '秋田', '山形', '福島'),
    "kanto_koshinetsu": ('茨城', '栃木', '群馬', '埼玉', '千葉', '東京', '神奈川', '新潟', '山梨', '長野'),
    "hokuriku_tokai": ('富山', '石川', '福井', '岐阜', '静岡', '愛知', '三重'),
    "kinki": ('滋賀', '京都', '大阪', '兵庫', '奈良', '和歌山'),
    "chugoku_shikoku": ('鳥取', '島根', '岡山', '広島', '山口', '徳島', '香川', '愛媛', '高知'),
    "kyushu_okinawa": ('福岡', '佐賀', '長崎', '熊本', '大分', '宮崎', '鹿児島', '沖縄'),
}

JST = timezone(timedelta(hours=9))


def get_repo_data_dir() -> str:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(repo_root, "data")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def detect_block(address: str | None, lat: float | None = None, lng: float | None = None) -> str:
    addr = str(address or "")
    for bid, _ in BLOCKS:
        if any(p in addr for p in BLOCK_PREFS[bid]):
            return bid
    if lat is not None and lng is not None:
        if lat >= 37.8 and lng >= 139.0:
            return "hokkaido_tohoku"
        if lat >= 34.8 and lng >= 137.8:
            return "kanto_koshinetsu"
        if lat >= 33.7 and lng >= 135.7:
            return "hokuriku_tokai"
        if lat >= 33.4 and lng >= 134.2:
            return "kinki"
        if lat >= 32.7 and lng >= 130.8:
            return "chugoku_shikoku"
    return "kyushu_okinawa"


def load_block_places(block_id: str, data_dir: str | None = None) -> list[dict]:
    d = data_dir or get_repo_data_dir()
    fpath = os.path.join(d, f"places_{block_id}.json")
    if not os.path.exists(fpath):
        return []
    with open(fpath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def save_block_places(block_id: str, items: list[dict], data_dir: str | None = None) -> None:
    d = data_dir or get_repo_data_dir()
    items_sorted = sorted(
        items,
        key=lambda x: (x.get("status") == "closed", x.get("category", ""), x.get("shop_name", "")),
    )
    fpath = os.path.join(d, f"places_{block_id}.json")
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(items_sorted, f, ensure_ascii=False, indent=2)


def upsert_block_places(block_id: str, incoming: list[dict], data_dir: str | None = None) -> tuple[int, int]:
    """Merge incoming places into data/places_<block_id>.json without clobbering curated imozuru:* entries."""
    d = data_dir or get_repo_data_dir()
    today_jst = datetime.now(JST).strftime("%Y-%m-%d")
    existing = load_block_places(block_id, d)
    by_id: dict[str, dict] = {str(x["osm_id"]): x for x in existing if x.get("osm_id")}

    added = 0
    updated = 0
    for item in incoming:
        osm_id = str(item.get("osm_id") or "").strip()
        if not osm_id or not item.get("shop_name"):
            continue
        cat = str(item.get("category") or "その他")
        if cat not in ALLOWED_CATEGORIES:
            cat = "その他"
        status = "closed" if item.get("status") == "closed" else "open"
        first_seen = str(item.get("first_seen_at") or "")[:10]
        if status != "closed" and first_seen and len(first_seen) == 10 and first_seen > today_jst:
            continue
        lat = item.get("lat")
        lng = item.get("lng")
        if lat is None or lng is None or not (20 <= float(lat) <= 46 and 122 <= float(lng) <= 154):
            continue

        raw_cats = item.get("categories")
        cats = [cat]
        if isinstance(raw_cats, list):
            for c in raw_cats:
                cs = str(c or "").strip()
                if cs in ALLOWED_CATEGORIES and cs not in cats:
                    cats.append(cs)
        normalized = {
            "osm_id": osm_id,
            "shop_name": str(item["shop_name"]).strip(),
            "category": cat,
            "categories": cats,
            "address": (item.get("address") or "").strip() or None,
            "lat": round(float(lat), 6),
            "lng": round(float(lng), 6),
            "status": status,
            "first_seen_at": item.get("first_seen_at") or None,
            "closed_at": item.get("closed_at") or None,
            "source_url": item.get("source_url") or None,
            "rating": float(item["rating"]) if item.get("rating") is not None else None,
            "is_featured": bool(item.get("is_featured", False)),
        }

        prev = by_id.get(osm_id)
        if not prev:
            by_id[osm_id] = normalized
            added += 1
            continue

        # Curated imozuru:* entries preserve closed status, rating, source_url, and address unless newly supplied
        is_curated = osm_id.startswith("imozuru:")
        merged = {
            **prev,
            **{k: v for k, v in normalized.items() if v is not None},
        }
        if is_curated and prev.get("status") == "closed" and normalized["status"] == "open":
            merged["status"] = "closed"
            merged["closed_at"] = prev.get("closed_at")
        if prev.get("rating") is not None and normalized.get("rating") is None:
            merged["rating"] = prev["rating"]
        if prev.get("is_featured") and not normalized.get("is_featured"):
            merged["is_featured"] = True
        if prev.get("source_url") and not normalized.get("source_url"):
            merged["source_url"] = prev["source_url"]
        merged_cats = []
        for c in (prev.get("categories") or [prev.get("category")]) + (normalized.get("categories") or [normalized.get("category")]):
            cs = str(c or "").strip()
            if cs in ALLOWED_CATEGORIES and cs not in merged_cats:
                merged_cats.append(cs)
        if merged_cats:
            merged["categories"] = merged_cats

        if merged != prev:
            by_id[osm_id] = merged
            updated += 1

    save_block_places(block_id, list(by_id.values()), d)
    return added, updated


def rebuild_manifest(data_dir: str | None = None, strict: bool = True) -> dict:
    d = data_dir or get_repo_data_dir()
    today_jst = datetime.now(JST).strftime("%Y-%m-%d")
    now_jst = datetime.now(JST).isoformat(timespec="seconds")

    seen_ids = set()
    manifest_blocks = []
    total = total_open = total_closed = 0

    for bid, label in BLOCKS:
        fname = f"places_{bid}.json"
        fpath = os.path.join(d, fname)
        if not os.path.exists(fpath):
            if strict:
                print(f"ERROR: Missing {fpath}", file=sys.stderr)
                sys.exit(1)
            save_block_places(bid, [], d)
        items = load_block_places(bid, d)
        cleaned = []
        for idx, item in enumerate(items):
            osm_id = str(item.get("osm_id") or "").strip()
            name = str(item.get("shop_name") or "").strip()
            cat = str(item.get("category") or "").strip()
            status = str(item.get("status") or "open").strip()
            lat = item.get("lat")
            lng = item.get("lng")

            if not osm_id or not name:
                if strict:
                    print(f"ERROR: {fname}[{idx}] missing osm_id or shop_name", file=sys.stderr)
                    sys.exit(1)
                continue
            if osm_id in seen_ids:
                if strict:
                    print(f"ERROR: duplicate osm_id across blocks: {osm_id}", file=sys.stderr)
                    sys.exit(1)
                continue
            seen_ids.add(osm_id)
            if cat not in ALLOWED_CATEGORIES:
                if strict:
                    print(f"ERROR: {fname}[{idx}] invalid category '{cat}' for {name}", file=sys.stderr)
                    sys.exit(1)
                item["category"] = "その他"
            if status not in ("open", "closed"):
                if strict:
                    print(f"ERROR: {fname}[{idx}] invalid status '{status}' for {name}", file=sys.stderr)
                    sys.exit(1)
                item["status"] = "open"
            if lat is None or lng is None or not (20 <= float(lat) <= 46 and 122 <= float(lng) <= 154):
                if strict:
                    print(f"ERROR: {fname}[{idx}] invalid JP coords ({lat}, {lng}) for {name}", file=sys.stderr)
                    sys.exit(1)
                continue

            first_seen = str(item.get("first_seen_at") or "")[:10]
            if item.get("status") != "closed" and first_seen and len(first_seen) == 10 and first_seen > today_jst:
                print(f"SKIP future-opening shop: {name} ({first_seen})")
                continue

            cleaned.append(item)

        save_block_places(bid, cleaned, d)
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
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Manifest updated: total={total} (open={total_open}, closed={total_closed})")
    return manifest


def main() -> None:
    rebuild_manifest(strict=True)


if __name__ == "__main__":
    main()
