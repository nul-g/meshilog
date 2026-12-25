#!/usr/bin/env python3
"""
メシログ：最終ログインから180日以上アクセスがない一般ユーザー（is_owner=false）の
投稿・Storage画像を自動削除し、usersテーブルを論理削除（status='inactive'）するスクリプト。

※オーナー（is_owner=true）は絶対に削除対象外。
※Supabase新APIキー仕様（sb_secret_...）に合わせ、apikeyヘッダーのみを使用。
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "180"))
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"
BUCKET = "review-images"


def sb_request(base_url, api_key, method, path, body=None, extra_headers=None):
    url = f"{base_url.rstrip('/')}{path}"
    headers = {
        "apikey": api_key,
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        err_text = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} {method} {path}: {err_text}") from e


def main():
    sb_url = os.environ.get("SUPABASE_URL", "").strip()
    sb_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not sb_url or not sb_key:
        print("ERROR: SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is missing.")
        sys.exit(1)

    cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).isoformat()
    print(f"Checking inactive users older than {RETENTION_DAYS} days (cutoff={cutoff}, DRY_RUN={DRY_RUN})")

    encoded_cutoff = urllib.parse.quote(cutoff, safe="")
    _, expired_users = sb_request(
        sb_url,
        sb_key,
        "GET",
        f"/rest/v1/users?select=id,line_display_name,last_login_at,is_owner&is_owner=eq.false&status=eq.active&last_login_at=lt.{encoded_cutoff}",
    )

    if not expired_users:
        print("No expired inactive users found.")
        return

    print(f"Found {len(expired_users)} expired user(s).")
    for u in expired_users:
        uid = u["id"]
        if u.get("is_owner"):
            print(f"SKIP owner: {uid}")
            continue
        print(f"Processing user {uid} (last_login_at={u.get('last_login_at')})")

        _, reviews = sb_request(
            sb_url,
            sb_key,
            "GET",
            f"/rest/v1/spot_reviews?select=id,image_path&author_id=eq.{uid}",
        )
        reviews = reviews or []
        storage_paths = []
        for r in reviews:
            raw = str(r.get("image_path") or "").strip()
            if not raw:
                continue
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        for item in parsed:
                            s = str(item or "").strip()
                            if s and not s.startswith(("http", "data:")):
                                storage_paths.append(s)
                        continue
                except Exception:
                    pass
            if not raw.startswith(("http", "data:")):
                storage_paths.append(raw)
        print(f"  reviews={len(reviews)}, images={len(storage_paths)}")

        if DRY_RUN:
            print("  DRY_RUN enabled: skipping deletions.")
            continue

        # 1. Storage画像削除
        for i in range(0, len(storage_paths), 50):
            chunk = storage_paths[i : i + 50]
            sb_request(
                sb_url,
                sb_key,
                "DELETE",
                f"/storage/v1/object/{BUCKET}",
                body={"prefixes": chunk},
            )

        # 2. 投稿削除（review_group_sharesはON DELETE CASCADEで削除）
        sb_request(
            sb_url,
            sb_key,
            "DELETE",
            f"/rest/v1/spot_reviews?author_id=eq.{uid}",
        )

        # 3. ユーザー論理削除（グループ構造を壊さないため行は残す）
        sb_request(
            sb_url,
            sb_key,
            "PATCH",
            f"/rest/v1/users?id=eq.{uid}",
            body={
                "status": "inactive",
                "avatar_url": None,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        print(f"  Deleted data and marked inactive: {uid}")


if __name__ == "__main__":
    main()
