-- ============================================================================
-- メシログ: 全国 過去店舗（閉店・移転旧店舗・居抜き履歴）再取得データ（2026-12-27 JST確認）
-- ・対象テーブル: public.master_places のみ（public.spot_reviews は一切変更しません）
-- ・実行前に「うなぎ」カテゴリ追加の ALTER TABLE 制約更新を完了させてください。
-- ・緯度経度が一次/信頼出典で確認済みの28件のみ INSERT/UPDATE 対象（推測座標ゼロ）
--   ※うち「うなぎ」閉店店舗は全4件とも座標確定済み
-- ・座標未取得の6件は末尾に参照コメントとして整理しています。
-- ============================================================================

insert into public.master_places
  (osm_id, shop_name, category, address, lat, lng, status, closed_at, source_url, is_featured)
values
  -- Block A: 北海道・東北（座標確認済み 5件）
  ('imozuru:hokkaido-asahikawa-ramen-aoba-honten-old-closed', '旭川らぅめん青葉 本店（旧店舗）', 'ラーメン', '北海道旭川市2条通8丁目 二条ビル名店街', 43.766733, 142.361096, 'closed', null, 'https://shoku-tabi.net/asahikawa-aoba-new-shop/', false),
  ('imozuru:hokkaido-rokkatei-hokudai-elm-closed', '六花亭 北大エルム店', 'スイーツ・パン', '北海道札幌市北区北21条西8丁目3-5', 43.085100, 141.338241, 'closed', '2026-11-15 00:00:00+09', 'https://sapporo.8agarage.co.jp/rokkatei-hokudai-elm-closing-1115-2026/', false),
  ('imozuru:iwate-polaire-kitakami-closed', '珈琲&軽食 POLAIRE（ポレール）', 'カフェ・喫茶', '岩手県北上市大通り1丁目2-12 K&Kビル2F', 39.282638, 141.121014, 'closed', '2026-12-25 00:00:00+09', 'https://hanamaki-kitakami-tono.goguynet.jp/2026/12/24/polaire-closing/', false),
  ('imozuru:iwate-chihiro-kashikobo-morioka-closed', 'ちひろ菓子工房', 'スイーツ・パン', '岩手県盛岡市上田1丁目20-5', 39.711568, 141.139863, 'closed', '2026-12-25 00:00:00+09', 'https://matineta.com/morioka-chihiro-kashikobo-close-2026/', false),
  ('imozuru:miyagi-sendai-jinya-closed', '自家製麺 仙台中華蕎麦 仁屋', 'ラーメン', '宮城県仙台市青葉区本町1丁目12-12 GMビル1F', 38.266506, 140.878487, 'closed', '2026-08-25 00:00:00+09', 'https://sendai-tushin.jp/2026/08/01/post-520419/', false),

  -- Block B: 関東・甲信越（座標確認済み 3件）
  ('imozuru:aoshima-tokimesse-closed', '青島食堂 司菜 トキメッセ店', 'ラーメン', '新潟県新潟市中央区万代島7-1（ときめきラーメン万代島内）', 37.926093, 139.061392, 'closed', '2026-12-10 00:00:00+09', 'https://www.tokimesse.com/topics/detail?id=367', false),
  ('imozuru:aoshima-minamibandai-closed', '青島食堂 司菜 南万代店', 'ラーメン', '新潟県新潟市中央区南万代町2-14', 37.914743, 139.056741, 'closed', null, 'https://gatachira.com/local/open-close/10198259/', false),
  ('imozuru:tokyo-unagin-takanodai-closed', '大蒲焼 うなぎん', 'うなぎ', '東京都練馬区高野台2丁目3-9', 35.747817, 139.622240, 'closed', '2026-09-23 00:00:00+09', 'https://www.narimasu.tokyo/?p=54351', false),

  -- Block C: 北陸・東海（座標確認済み 5件）
  ('imozuru:fukui-ikedaya-gonchan-closed', '池田屋ごんちゃん', 'ラーメン', '福井県敦賀市本町2-11-1', 35.646717, 136.075219, 'closed', '2026-08-15 00:00:00+09', 'https://wakasabay.jp/news/741/', false),
  ('imozuru:shizuoka-chugoku-restaurant-shiki-closed', '中国レストラン四季', '中華', '静岡県浜松市中央区佐鳴台3-26-26', 34.704662, 137.696407, 'closed', '2026-11-22 00:00:00+09', 'https://www.at-s.com/life/article/ats/2023021.html', false),
  ('imozuru:shizuoka-curry-yasaka-closed', 'カレー処ヤサカ', 'カレー・エスニック', '静岡県浜松市中央区領家1-7-30', 34.699439, 137.752248, 'closed', '2026-12-27 00:00:00+09', 'https://www.at-s.com/life/article/ats/2023021.html', false),
  ('imozuru:shizuoka-passeretti-closed', 'CAFE＆DINING Passeretti（パセレッティ）', '洋食・イタリアン', '静岡県浜松市中央区連尺町307', 34.707800, 137.727353, 'closed', '2026-11-28 00:00:00+09', 'https://www.at-s.com/life/article/ats/2023021.html', false),
  ('imozuru:aichi-unagi-naruse-chikusa-closed', '鰻の成瀬 千種店', 'うなぎ', '愛知県名古屋市千種区千種1-21-6', 35.164647, 136.927004, 'closed', '2026-01-26 00:00:00+09', 'https://chiku-san.com/20260224-naruse-chikusa-close/', false),

  -- Block D: 近畿（座標確認済み 4件）
  ('imozuru:kyoto-ramen-fukuya-old', 'ラーメン ふくや（旧店舗）', 'ラーメン', '京都府向日市寺戸町渋川1-4', 34.952576, 135.705125, 'closed', '2026-12-09 00:00:00+09', 'https://kansai-kaiten.com/ramenfukuya-higashimuko2612/', false),
  ('imozuru:wakayama-wa-dining-kiyono-honten-closed', '和 dining 清乃 本店', 'ラーメン', '和歌山県有田市野510 パーラーキング1F', 34.078654, 135.131407, 'closed', '2026-11-30 00:00:00+09', 'https://kansai-kaiten.com/chukasobaharada-wakayamaarida2612/', false),
  ('imozuru:hyogo-araya-motomachi-closed', 'あら家', '和食・定食', '兵庫県神戸市中央区元町通2-3-17', 34.688053, 135.187477, 'closed', null, 'https://magazine.tabelog.com/articles/503392', false),
  ('imozuru:osaka-hiraoka-coffee-old', '平岡珈琲店（旧店舗）', 'カフェ・喫茶', '大阪府大阪市中央区瓦町3-6-11', 34.685959, 135.501443, 'closed', '2025-12-28 00:00:00+09', 'https://www.cafe-hiraoka.jp/news/338', false),

  -- Block E: 中国・四国（座標確認済み 5件）
  ('imozuru:hiroshima-shukaen-seimensho-old', '有限会社朱華園製麺所（旧・朱華園関連拠点）', 'ラーメン', '広島県尾道市十四日元町6-16', 34.408808, 133.203858, 'closed', '2019-06-18 00:00:00+09', 'https://bisan.co.jp/%E6%9C%B1%E8%8F%AF%E5%9C%92%E3%81%AE%E4%B8%AD%E8%8F%AF%E3%81%9D%E3%81%B0-Shukaen-p-Shukaen/', false),
  ('imozuru:hiroshima-unagiya-haduki-closed', 'うなぎ屋 羽付', 'うなぎ', '広島県広島市西区横川町3-1-33', 34.410057, 132.451783, 'closed', '2025-10-31 00:00:00+09', 'https://kaiten-heiten.com/unagiya-haduki/', false),
  ('imozuru:okayama-yoshokuya-ruann-closed', '洋食屋ルーアン', '洋食・イタリアン', '岡山県岡山市北区津島笹が瀬4-3 アルフォーレ1F', 34.684976, 133.901554, 'closed', null, 'https://okayamanakaku-minamiku-higashiku.goguynet.jp/2025/03/11/ruann/', false),
  ('imozuru:ehime-flying-scotsman-kiyamachi-closed', 'フライングスコッツマン 木屋町店', 'カフェ・喫茶', '愛媛県松山市木屋町3-10-2', 33.852807, 132.759934, 'closed', '2026-01-25 00:00:00+09', 'https://matsuyama.goguynet.jp/2026/01/22/flyingscotsmankiyachou/', false),
  ('imozuru:ehime-izakaya-hachinosu-closed', '居酒屋 八乃寿', '居酒屋', '愛媛県松山市二番町2丁目5-1', 33.839292, 132.771127, 'closed', '2026-03-21 00:00:00+09', 'https://matsuyama.goguynet.jp/2026/04/16/hachinosuheiten/', false),

  -- Block F: 九州・沖縄（座標確認済み 6件）
  ('imozuru:fukuoka-oki-shokudo-old', '沖食堂（旧店舗）', 'ラーメン', '福岡県久留米市篠山町330', 33.322953, 130.506885, 'closed', null, 'https://jp.maptons.com/p/8579002583', false),
  ('imozuru:fukuoka-unagi-yamamichi-yakuin-closed', 'うなぎ処 山道 薬院店', 'うなぎ', '福岡県福岡市中央区薬院4丁目3-10 1F', 33.578017, 130.399309, 'closed', '2022-06-30 00:00:00+09', 'https://kaiten-heiten.com/unagiyamamichi-yakuin/', false),
  ('imozuru:fukuoka-sobado-misuzuan-closed', 'そば処 みすゞ庵', 'そば', '福岡県福岡市中央区天神1丁目9-4', 33.590851, 130.401409, 'closed', '2025-12-20 00:00:00+09', 'https://news.tnc.co.jp/news/articles/NID2025112028091', false),
  ('imozuru:fukuoka-sushi-kappa-hirao-closed', '寿司味処 河童', '寿司・海鮮', '福岡県福岡市中央区平尾2丁目17-20 グランド平尾106', 33.574453, 130.402518, 'closed', null, 'https://retty.me/area/PRE40/ARE124/SUB12404/100001332638/', false),
  ('imozuru:fukuoka-ichiyanogohan-haruyoshi-closed', '一やのごはん 春吉店', '和食・定食', '福岡県福岡市中央区春吉2-6-8 春吉丸山ビル', 33.587188, 130.407569, 'closed', '2025-07-27 00:00:00+09', 'https://umaga.net/column/86446/', false),
  ('imozuru:okinawa-kinchichi-soba-mutsumi-closed', '金月そば 国際通りむつみ食堂店', 'その他', '沖縄県那覇市牧志2丁目1-16', 26.217031, 127.688239, 'closed', '2024-10-20 00:00:00+09', 'https://omalblog.com/2024/11/23/naha-kinchichisobanaha/', false)
on conflict (osm_id) do update set
  shop_name = excluded.shop_name,
  category = excluded.category,
  address = excluded.address,
  lat = excluded.lat,
  lng = excluded.lng,
  status = excluded.status,
  closed_at = excluded.closed_at,
  source_url = excluded.source_url,
  is_featured = excluded.is_featured;

/*
  【座標未取得のためSQL未収録（6件・推測座標ゼロ原則により除外）】
  - あけぼのラーメン | ラーメン | 北海道札幌市南区真駒内本町4丁目2-1 | 閉店 2026-04-30 | 後継: ラーメン今日もまこまない。（2026-08-01開業・番地表記揺れ4-2-1/4-2-2あり）
  - 聘珍樓 横濱本店 | 中華 | 神奈川県横浜市中区山下町149 | 閉店 2022-05-15 | 同一地番が広域のため単一建物座標未確定（周辺参考: 35.443451〜35.443829, 139.645774〜139.645896）
  - 蛇之目寿司本店 | 寿司・海鮮 | 石川県金沢市片町1-1-12 | 2026-03閉店報道（3/31の日付は未確認） | 座標付きPOI未検出
  - うどん亭 大黒屋 | うどん | 石川県金沢市長土塀2-18-23 | 閉店 2026-12-10 | 座標付きPOI未検出
  - モスバーガー 四条河原町店 | ファストフード | 京都府京都市下京区四条通寺町東入御旅町29-2 | 閉店 2025-12-30 17時 | 座標付きPOI未検出
  - 手打ちうどん 大蔵（旧店舗） | うどん | 香川県高松市花ノ宮町3-4-12 K&A花ノ宮1F | 閉店 2024-02-29（齟齬解消：2024-04に錦町2-8-18へ移転し「手打ちうどん 大蔵〜絆〜」となり、2025-06に閉業） | 3-4-12自体の座標未検出（隣接3-4-18は34.323259, 134.046389）
*/