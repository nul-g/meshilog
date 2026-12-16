# メシログ 本番セットアップ手順（すべて無料枠で運用可能）

## 1. Supabaseのセットアップ
1. [Supabase](https://supabase.com/) で新しいプロジェクトを作成（Freeプラン）。
2. 左メニュー **SQL Editor ＞ New query** を開き、`supabase/schema.sql` の内容を貼り付けて **Run** を実行。
3. 左メニュー **Storage** から **New bucket** を押し、名前 `review-images`・**Public bucket を ON** にして作成。
4. **Edge Functions** 画面で `line-auth` を作成し、`supabase/functions/line-auth/index.ts` のコードをデプロイ（`Verify JWT with legacy secret` は **OFF** にする）。
5. **Edge Functions ＞ Secrets** に以下を登録：
   - `LINE_CHANNEL_ID`: LINEログインチャネルの Channel ID
   - `APP_JWT_SECRET`: Project Settings ＞ API ＞ JWT Secret の値

## 2. LINE Developersのセットアップ
1. [LINE Developersコンソール](https://developers.line.biz/console/) でプロバイダーを作成し、**LINEログインチャネル** を新規作成。
2. チャネル内の **LIFF** タブから **追加** を押し、以下を設定：
   - サイズ：`Full`
   - エンドポイントURL：GitHub Pagesで公開するURL（例：`https://あなたのID.github.io/meshilog/`）
   - Scope：`profile` と `openid` にチェック
   - シェアターゲットピッカー：**ON**
3. 発行された **LIFF ID** を控える。

## 3. GitHub Pages・店舗マスタ同期・自動停止防止の設定
1. GitHubでリポジトリを作成し、以下のファイルをすべてアップロード：
   - `index.html`（冒頭の `APP_CONFIG` に `LIFF_ID`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` を記入）
   - `scripts/sync_osm_places.py`（対象エリアを増やす場合は `TARGET_AREAS` に緯度経度範囲を追加）
   - `.github/workflows/supabase-keepalive.yml`
   - `.github/workflows/sync-places.yml`
2. リポジトリの **Settings ＞ Pages** から公開ブランチを設定し、GitHub Pagesを有効化。
3. リポジトリの **Settings ＞ Secrets and variables ＞ Actions** に以下3つを登録：
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`（`sb_publishable_...` キー）
   - `SUPABASE_SERVICE_ROLE_KEY`（`sb_secret_...` キー・店舗マスタ同期用）
4. **Actions** タブから `Sync OSM Places` を手動実行（Run workflow）すると、初回分の飲食店データが `master_places` に取り込まれ、以降は毎週自動で新店・閉店差分が蓄積されます。
