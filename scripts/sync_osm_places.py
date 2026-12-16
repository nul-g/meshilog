#!/usr/bin/env python3
"""OpenStreetMap (Overpass API) から対象エリアの飲食店を取得し、
Supabase の master_places テーブルへ新店舗登録・閉店差分更新を行うスクリプト。"""

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]

# 取得対象エリア（南緯, 西経, 北緯, 東経）必要に応じてエリアを追加可能
TARGET_AREAS = [
    {"name": "福岡市中心部（博多・天神）", "bbox": (33.54, 130.35, 33.63, 130.46)},
]

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def classify_category(tags: dict) -> str:
    cuisine = (tags.get("cuisine") or "").lower()
    name = (tags.get("name") or "").lower()
    amenity = (tags.get("amenity") or "").lower()

    if "ramen" in cuisine or "ラーメン" in name or "らーめん" in name or "中華そば" in name:
        return "ラーメン"
    if any(k in cuisine for k in ("udon", "soba", "noodle")) or "うどん" in name or "そば" in name or "蕎麦" in name:
        return "うどん・そば"
    if amenity in ("pub", "bar", "izakaya", "biergarten") or "居酒屋" in name or "焼鳥" in name or "やきとり" in name:
        return "居酒屋"
    return "レストラン"


def fetch_overpass(bbox):
    s, w, n, e = bbox
    query = f"""
    [out:json][timeout:60];
    (
      node["amenity"~"restaurant|fast_food|pub|bar|izakaya|cafe"]({s},{w},{n},{e});
      way["amenity"~"restaurant|fast_food|pub|bar|izakaya|cafe"]({s},{w},{n},{e});
    );
    out center tags;
    """
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    req = urllib.request.Request(OVERPASS_URL, data=data, method="POST")
    req.add_header("User-Agent", "MeshilogSyncBot/1.0")
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8")).get("elements", [])


def supabase_request(path, method="GET", payload=None):
    url = f"{SUPABASE_URL}/rest/v1/{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("apikey", SERVICE_KEY)
    req.add_header("Authorization", f"Bearer {SERVICE_KEY}")
    req.add_header("Content-Type", "application/json")
    if method in ("POST", "PATCH"):
        req.add_header("Prefer", "resolution=merge-duplicates,return=minimal")
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else None


def sync_area(area):
    s, w, n, e = area["bbox"]
    print(f"Syncing {area['name']}...")
    elements = fetch_overpass(area["bbox"])
    now_iso = datetime.now(timezone.utc).isoformat()

    current_map = {}
    for el in elements:
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name:
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lng = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None or lng is None:
            continue

        osm_id = f"{el['type']}/{el['id']}"
        addr = "".join(
            filter(None, [tags.get("addr:city"), tags.get("addr:suburb"), tags.get("addr:quarter"), tags.get("addr:housenumber")])
        )
        current_map[osm_id] = {
            "osm_id": osm_id,
            "shop_name": name,
            "category": classify_category(tags),
            "address": addr or None,
            "lat": float(lat),
            "lng": float(lng),
            "status": "open",
            "last_seen_at": now_iso,
            "closed_at": None,
        }

    # Upsert current open places in batches
    rows = list(current_map.values())
    for i in range(0, len(rows), 200):
        batch = rows[i : i + 200]
        supabase_request("master_places?on_conflict=osm_id", method="POST", payload=batch)

    # Detect closed places (previously 'open' in this bbox, missing now)
    existing = supabase_request(
        f"master_places?select=id,osm_id&status=eq.open&lat=gte.{s}&lat=lte.{n}&lng=gte.{w}&lng=lte.{e}"
    ) or []
    closed_ids = [r["id"] for r in existing if r["osm_id"] not in current_map]
    for cid in closed_ids:
        supabase_request(
            f"master_places?id=eq.{cid}",
            method="PATCH",
            payload={"status": "closed", "closed_at": now_iso},
        )

    print(f"Done {area['name']}: open={len(rows)}, newly_closed={len(closed_ids)}")


if __name__ == "__main__":
    for area in TARGET_AREAS:
        sync_area(area)
