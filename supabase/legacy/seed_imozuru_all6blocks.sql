-- メシログ 全国版 imozuru 第3弾（全6ブロック一括・48件：営業中43件＋閉業/移転5件）
-- 一次出典（NAVITIME・公式サイト・地域ニュース）確認済／偽評価・捏造データ排除済
-- Supabase SQL Editor にそのまま貼り付けて実行してください。

alter table public.master_places
  add column if not exists source_url text,
  add column if not exists rating numeric(2,1),
  add column if not exists is_featured boolean not null default false;

insert into public.master_places (
  osm_id, shop_name, category, address, lat, lng,
  status, closed_at, source_url, rating, is_featured
)
values
  -- === 九州・沖縄 ===
  ('imozuru:saga-ide-chanpon-honten', '井手ちゃんぽん 本店', 'ラーメン', '佐賀県武雄市北方町大字志久1928', 33.220459, 130.064236, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-13700026', 4.1, true),
  ('imozuru:kumamoto-imakin-shokudo', 'いまきん食堂', '和食・定食', '熊本県阿蘇市内牧290', 32.974932, 131.039249, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1600341', 4.3, true),
  ('imozuru:oita-toyoken-beppu', 'レストラン東洋軒', '中華', '大分県別府市石垣東7-8-22', 33.300937, 131.499563, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1600239', 4.2, true),
  ('imozuru:miyazaki-ogura-honten', 'おぐら 本店', '洋食・イタリアン', '宮崎県宮崎市橘通東3-4-24', 31.915880, 131.423631, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1600044n', 4.2, true),
  ('imozuru:okinawa-jacks-steak-house', 'ジャッキーステーキハウス', 'レストラン', '沖縄県那覇市西1-7-3', 26.212994, 127.672380, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1300749', 4.2, true),
  ('imozuru:fukuoka-taiho-ramen-honten', '大砲ラーメン 本店', 'ラーメン', '福岡県久留米市通外町11-8', 33.315271, 130.525679, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1600267', 4.3, true),
  ('imozuru:kagoshima-tosenkyo-somen', '指宿市営唐船峡そうめん流し', '和食・定食', '鹿児島県指宿市開聞十町5967', 31.220141, 130.542594, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1301536', 4.2, true),
  -- === 中国・四国 ===
  ('imozuru:tottori-sumire-shokudo', 'すみれ食堂', 'ラーメン', '鳥取県東伯郡琴浦町大字浦安189', 35.492931, 133.692939, 'open', null, 'https://www.navitime.co.jp/poi?spot=01125-12548r', 4.3, true),
  ('imozuru:shimane-haneya-honten', '献上そば羽根屋本店', 'そば', '島根県出雲市今市町549', 35.364365, 132.760760, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2700074', 4.4, true),
  ('imozuru:okayama-hashino-shokudo', '橋野食堂', '焼肉・鉄板', '岡山県津山市川崎549-9', 35.062097, 134.026851, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-4900146', 3.8, true),
  ('imozuru:yamaguchi-takase-minami-honkan', '元祖瓦そばたかせ 川棚南本館', 'そば', '山口県下関市豊浦町川棚5437', 34.138446, 130.936842, 'open', null, 'https://www.navitime.co.jp/poi?spot=02022-1114927', 4.1, true),
  ('imozuru:tokushima-binbiya', '活魚料理 びんび家', '寿司・海鮮', '徳島県鳴門市北灘町粟田字ハシカ谷20-2', 34.225778, 134.536279, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2800029', 4.2, true),
  ('imozuru:ehime-hakurakuten-imabari-honten', '白楽天 今治本店', '中華', '愛媛県今治市常盤町4-1-19', 34.064323, 132.998589, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-pn0002771', 3.9, true),
  ('imozuru:kochi-kaidaya', 'かいだ屋', '和食・定食', '高知県南国市浜改田1330-3', 33.534557, 133.649041, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-t2432', 4.3, true),
  ('imozuru:hiroshima-shukaen-seimensho-old', '有限会社朱華園製麺所（旧・朱華園関連拠点）', 'ラーメン', '広島県尾道市十四日元町6-16', 34.408808, 133.203858, 'closed', '2019-06-18 00:00:00+09', 'https://www.navitime.co.jp/poi?spt=00011.070251706', null, false),
  -- === 近畿 ===
  ('imozuru:shiga-tsuruyapan-honten', '木之本つるやパン 本店', 'スイーツ・パン', '滋賀県長浜市木之本町木之本1105', 35.505258, 136.225267, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-4700353', null, true),
  ('imozuru:nara-saika-ramen-honten', '彩華ラーメン 本店', 'ラーメン', '奈良県天理市岩室町91', 34.595482, 135.811509, 'open', null, 'https://www.navitime.co.jp/poi?spot=02300-1014836', 4.1, true),
  ('imozuru:wakayama-ide-shouten', '和歌山中華そば 井出商店', 'ラーメン', '和歌山県和歌山市田中町4-84', 34.228464, 135.189459, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-pn0000787', null, true),
  ('imozuru:hyogo-shinseiken-himeji', '新生軒', 'ラーメン', '兵庫県姫路市南町59', 34.829363, 134.690393, 'open', null, 'https://www.navitime.co.jp/poi?spot=01125-J000488968', 4.1, false),
  ('imozuru:kyoto-nakamura-tokichi-uji', '中村藤吉本店', 'カフェ・喫茶', '京都府宇治市宇治壱番10', 34.889323, 135.801606, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1700069', 4.4, true),
  ('imozuru:osaka-kanbukuro-sakai', 'かん袋', 'スイーツ・パン', '大阪府堺市堺区新在家町東1-2-1', 34.571894, 135.468793, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1903294', 4.4, true),
  ('imozuru:kyoto-ramen-fukuya-old', 'ラーメン ふくや（旧店舗）', 'ラーメン', '京都府向日市寺戸町渋川1-4', 34.952576, 135.705125, 'closed', '2026-12-09 00:00:00+09', 'https://www.navitime.co.jp/poi?spot=01125-13566r', null, false),
  -- === 北陸・東海 ===
  ('imozuru:toyama-nishicho-taiki-honten', '西町大喜 西町本店', 'ラーメン', '富山県富山市太田口通り1-1-7', 36.688291, 137.214540, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-4000037', 3.3, true),
  ('imozuru:fukui-tsuruga-europaken-honten', '敦賀ヨーロッパ軒 本店', '和食・定食', '福井県敦賀市相生町2-7', 35.656106, 136.070109, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2500594', 4.0, true),
  ('imozuru:shizuoka-maruten-uogashi', '魚河岸 丸天 魚河岸店', '寿司・海鮮', '静岡県沼津市千本港町114-1', 35.082730, 138.858349, 'open', null, 'https://www.navitime.co.jp/poi?spt=02301.2100046', 3.9, true),
  ('imozuru:gifu-maruaki-takayama', '丸明 飛騨高山店', '焼肉・鉄板', '岐阜県高山市天満町6-8', 36.142581, 137.254165, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-4100568n', 4.1, true),
  ('imozuru:mie-wadakin-matsusaka', '和田金', '焼肉・鉄板', '三重県松阪市中町1878', 34.577309, 136.531090, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-t7370', 4.5, true),
  ('imozuru:mie-akafuku-honten', '赤福 本店', 'スイーツ・パン', '三重県伊勢市宇治中之切町26', 34.462628, 136.723496, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2300113', 4.4, true),
  ('imozuru:aichi-taishoan-kamaharu-honten', '大正庵釜春 本店', 'うどん', '愛知県岡崎市中岡崎町6-9', 34.955456, 137.153393, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2300290', 4.1, true),
  ('imozuru:fukui-ikedaya-gonchan-closed', '池田屋ごんちゃん', 'ラーメン', '福井県敦賀市本町2丁目11-1', 35.646717, 136.075219, 'closed', '2026-08-15 00:00:00+09', 'https://www.fnn.jp/articles/-/1092630?display=full', null, false),
  -- === 関東・甲信越 ===
  ('imozuru:utsunomiya-minmin-honten', '宇都宮みんみん 本店', '中華', '栃木県宇都宮市馬場通り4-2-3', 36.561607, 139.887322, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2900368', 3.9, true),
  ('imozuru:moritaya-sohonten', '森田屋総本店', 'ラーメン', '栃木県佐野市堀米町70', 36.322213, 139.586343, 'open', null, 'https://www.navitime.co.jp/poi?spot=01125-5493171', 3.9, true),
  ('imozuru:matsugoro-mito', '茨城スタミナラーメン総本家 松五郎', 'ラーメン', '茨城県水戸市袴塚1-4-14', 36.394515, 140.449081, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-pn0002321', 3.9, true),
  ('imozuru:hanayama-udon-honten', '花山うどん 本店', 'うどん', '群馬県館林市本町2-3-48', 36.246100, 139.529108, 'open', null, 'https://www.navitime.co.jp/poi?spot=91001-ani00928', 4.2, true),
  ('imozuru:nosaka-chichibu', '野さか', '和食・定食', '埼玉県秩父市野坂町1-13-11', 35.987226, 139.083362, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-3000551', 4.2, true),
  ('imozuru:tomita-matsudo', '中華蕎麦 とみ田', 'ラーメン', '千葉県松戸市松戸1339 高橋ビル', 35.781791, 139.900931, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-3000326', 4.1, true),
  ('imozuru:sakurai-udon-fujiyoshida', '桜井うどん', 'うどん', '山梨県富士吉田市下吉田5-1-33', 35.489131, 138.802179, 'open', null, 'https://www.navitime.co.jp/poi?spot=02022-1241162', null, false),
  ('imozuru:aoshima-miyauchi', '青島食堂 宮内駅前店', 'ラーメン', '新潟県長岡市宮内3-5-3', 37.422037, 138.840797, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2500402n', 4.2, true),
  ('imozuru:aoshima-tokimesse-closed', '青島食堂 司菜 トキメッセ店', 'ラーメン', '新潟県新潟市中央区万代島7-1', 37.926093, 139.061392, 'closed', '2026-12-10 00:00:00+09', 'https://gatachira.com/local/open-close/10232219/', null, false),
  ('imozuru:aoshima-minamibandai-closed', '青島食堂 司菜 南万代店', 'ラーメン', '新潟県新潟市中央区南万代町2-14', 37.914743, 139.056741, 'closed', null, 'https://www.viewtabi.jp/articles/24072301', null, false),
  -- === 北海道・東北 ===
  ('imozuru:lucky-pierrot-bayarea', 'ラッキーピエロ ベイエリア本店', 'ファストフード', '北海道函館市末広町23-18', 41.765740, 140.714864, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1501370', 4.3, true),
  ('imozuru:aoba-asahikawa-honten', '旭川らぅめん青葉 本店', 'ラーメン', '北海道旭川市2条通8丁目 2条ビル名店街', 43.766733, 142.361096, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1500102', 4.2, true),
  ('imozuru:pancho-obihiro', '元祖豚丼のぱんちょう', '和食・定食', '北海道帯広市西1条南11丁目19番地', 42.919214, 143.203322, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-pn0002223', null, true),
  ('imozuru:ajinosapporo-onishi', '味の札幌 大西', 'ラーメン', '青森県青森市古川1-15-6 大西クリエイトビル1F', 40.824739, 140.736800, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2600188n', 4.0, true),
  ('imozuru:sato-yosuke-sohonten', '佐藤養助 総本店', 'うどん', '秋田県湯沢市稲庭町字稲庭80', 39.107041, 140.582432, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-3600035', 4.4, true),
  ('imozuru:ryushanghai-akayu-honten', '赤湯ラーメン 龍上海 赤湯本店', 'ラーメン', '山形県南陽市二色根6-18', 38.050373, 140.163194, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-3400125', 4.0, true),
  ('imozuru:bannai-shokudo-kitakata', '坂内食堂 本店', 'ラーメン', '福島県喜多方市字細田7230', 37.651058, 139.873509, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-2600262', 4.2, true),
  ('imozuru:pairon-morioka-honten', '白龍 本店', 'その他', '岩手県盛岡市内丸5-15', 39.702257, 141.152121, 'open', null, 'https://www.navitime.co.jp/poi?spot=02301-1300211', 4.0, true)
on conflict (osm_id) do update set
  shop_name = excluded.shop_name,
  category = excluded.category,
  address = excluded.address,
  lat = excluded.lat,
  lng = excluded.lng,
  status = excluded.status,
  closed_at = excluded.closed_at,
  source_url = excluded.source_url,
  rating = excluded.rating,
  is_featured = excluded.is_featured,
  last_seen_at = now();
