# 旧シードSQL（実行不要）

このフォルダ内の SQL ファイルは、店舗マスタを Supabase に入れていた旧構成の名残です。
現在は店舗マスタ（全国6ブロック・閉店／居抜き履歴）を GitHub の `data/*.json` で管理し、
GitHub Actions から自動更新する構成へ移行済みのため、**Supabase で実行する必要はありません**。

初回セットアップ時に Supabase SQL Editor で実行するのは、ひとつ上の階層の **`supabase/schema.sql` のみ**です。
