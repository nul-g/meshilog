# メシログ 本番セットアップ＆再発防止ガイド（完全無料枠構成）

## 1. Supabaseのセットアップ
1. [Supabase](https://supabase.com/) で新しいプロジェクトを作成（Freeプラン）。
2. 左メニュー **SQL Editor ＞ New query** を開き、`supabase/schema.sql` の内容をすべて貼り付けて **Run** を実行。
   - テーブル作成・RLS（行レベルセキュリティ）・無限再帰防止関数（`is_group_member` / `is_review_author`）・ロール権限（`GRANT`）がまとめて反映されます。
3. 左メニュー **Storage** から **New bucket** を押し、名前 `review-images`・**Public bucket を ON** にして作成。
4. **Edge Functions** 画面で **Via Editor** から `line-auth` を作成し、`supabase/functions/line-auth/index.ts` のコードをデプロイ。
   - **Verify JWT with legacy secret** は必ず **OFF** にする（LINE `idToken` を自前検証し、`APP_JWT_SECRET` で HS256 JWT を発行する構成のため）。
5. **Edge Functions ＞ Secrets** に以下を登録：
   - `LINE_CHANNEL_ID`: LINEログインチャネルの Channel ID
   - `APP_JWT_SECRET`: Project Settings ＞ JWT Keys にある Legacy JWT Secret の値

## 2. LINE Developersのセットアップ
1. [LINE Developersコンソール](https://developers.line.biz/console/) でプロバイダーを作成し、**LINEログインチャネル** を新規作成。
2. チャネル内の **LIFF** タブから **追加** を押し、以下を設定：
   - サイズ：`Full`
   - エンドポイントURL：GitHub Pagesで公開するURL（例：`https://あなたのID.github.io/meshilog/`）
   - Scope：`profile` と `openid` にチェック
   - シェアターゲットピッカー：**ON**
3. 発行された **LIFF ID** を控える。
4. 友達を招待するときは、チャネルステータスを **「開発中」→「公開」** に切り替える。

## 3. GitHub Pages・店舗マスタ同期・自動停止防止の設定
1. GitHubリポジトリに以下のファイルを配置（`index.html` の `APP_CONFIG` は手動で書き換えず、GitHub Actions が自動注入する）：
   - `index.html`
   - `scripts/sync_osm_places.py`
   - `.github/workflows/deploy-pages.yml`
   - `.github/workflows/supabase-keepalive.yml`
   - `.github/workflows/sync-places.yml`
   - `supabase/schema.sql`（参照・バックアップ用）
   - `supabase/functions/line-auth/index.ts`（参照・バックアップ用）
2. リポジトリの **Settings ＞ Pages** で **Source: GitHub Actions** を選択。
3. リポジトリの **Settings ＞ Secrets and variables ＞ Actions** に以下4つを登録：
   - `LIFF_ID`
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`（`sb_publishable_...` キー）
   - `SUPABASE_SERVICE_ROLE_KEY`（`sb_secret_...` キー・店舗マスタ同期用）
4. **Actions** タブで各ワークフローを実行確認：
   - `Deploy to GitHub Pages`：Secrets を `_site/index.html` に注入して公開
   - `Supabase Keep-Alive`：毎日 `03:00 JST`（UTC `18:00`）に自動疎通
   - `Sync OSM Places (New & Closed)`：初回は手動実行（Run workflow）で店舗データを `master_places` に取り込み

## 4. 今後の修正で守るべき確定ルール（再発防止チェックリスト）

- **LIFF SDK URL**
  - 公式 Edge URL は `https://static.line-scdn.net/liff/edge/2/sdk.js`（フォールバックは `versions/2.32.1/sdk.js`）。
  - `static.line-cdn.net`（`s` 抜け）や旧版（2.20.0〜2.31.0）は使用しない。
- **`APP_CONFIG` の自動注入**
  - `deploy-pages.yml` は `.replace(..., 1)` で **1回だけ**置換する（全置換すると初期設定チェック条件まで置換され、常に未設定扱いになる）。
  - `index.html` の初期設定チェック文字列は `'YOUR_' + 'LIFF_ID'` のように分割したままにする。
- **Supabase 新APIキー仕様（`sb_publishable_...` / `sb_secret_...`）**
  - curl / Python の Keep-Alive や OSM 同期では `apikey` ヘッダーのみ使用し、非JWTキーに `Authorization: Bearer` を付けない。
- **テーブル権限（GRANT）と RLS の3点セット**
  - 新しいテーブルを追加するときは、**RLSポリシー**・**`security definer` 関数**（相互参照の無限再帰 `42P17` 防止）・**`GRANT`** をセットで定義する。
  - 確定権限：`anon` は Keep-Alive 対象テーブルに `SELECT`、`service_role` は全テーブルに `ALL`、`authenticated` は全テーブルに `SELECT, INSERT, UPDATE, DELETE`。
- **Edge Function のエラー切り分け**
  - `line-auth` は処理ステップ名（`db_select_user` 等）をレスポンスとログに出力する。
- **Supabase Free の自動停止**
  - `exit code 6`（ホスト名解決不可）が出たときは、まず Supabase ダッシュボードでプロジェクトが Paused / 復元中になっていないか確認する。
