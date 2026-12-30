#!/usr/bin/env python3
"""OpenStreetMap (Overpass API) から対象エリアの飲食店を取得し、
GitHub 管理の 6ブロック別 JSON (data/places_*.json / data/index.json) へ
新店舗登録・閉店差分更新を行うスクリプト（Supabase 書き込み不要）。"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_places_json as store_json  # noqa: E402

JST = timezone(timedelta(hours=9))
TODAY_JST = datetime.now(JST).date().isoformat()

# 取得対象エリア（南緯, 西経, 北緯, 東経）と保存先ブロック
TARGET_AREAS = [
    {"name": "福岡市中心部（博多・天神）", "block": "kyushu_okinawa", "bbox": (33.54, 130.35, 33.63, 130.46)},
]

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def classify_category(tags: dict) -> str:
    cuisine = (tags.get("cuisine") or "").lower()
    cuisine_set = {s.strip() for s in cuisine.split(";") if s.strip()}
    name_raw = tags.get("name") or ""
    name = name_raw.lower()
    amenity = (tags.get("amenity") or "").lower()
    shop = (tags.get("shop") or "").lower()

    def has_cuisine(keys):
        return any(k in cuisine_set or k in cuisine for k in keys)

    def has_any(keys):
        return any(k in name for k in keys)

    # 日本酒居酒屋（日本酒専門・地酒・焼酎・泡盛・蔵元直営・角打ち）
    if has_any(("日本酒居酒屋", "日本酒専門", "日本酒バル", "日本酒バー", "日本酒原価酒蔵", "日本酒dining", "sake bar", "sake stand", "蔵元直営", "蔵元居酒屋", "角打ち", "地酒バー", "ぽんしゅ館", "酒処", "清龍", "稲田屋", "焼酎居酒屋", "焼酎バー", "焼酎bar", "焼酎専門", "焼酎ダイニング", "焼酎dining", "焼酎酒場", "焼酎蔵", "焼酎屋", "焼酎処", "焼酎天国", "焼酎ばー", "本格焼酎", "黒糖焼酎", "泡盛バー", "泡盛bar", "泡盛専門", "awamori", "shochu bar", "shochubar", "芋蔵", "まえわり")):
        return "日本酒居酒屋"

    # とんかつ・かつ丼・味噌カツ・ソースカツ丼・タレカツ丼・デミカツ丼
    if has_any(("とんかつ", "トンカツ", "豚かつ", "豚カツ", "かつ丼", "カツ丼", "かつどん", "ソースカツ丼", "タレカツ丼", "味噌かつ", "味噌カツ", "みそかつ", "デミカツ丼", "カツレツ", "かつれつ", "tonkatsu", "katsudon", "かつや", "松のや", "和幸", "さぼてん", "まい泉", "矢場とん", "かつくら", "ヨーロッパ軒", "勝烈亭", "浜勝", "濱かつ", "かつ庵", "かつはな亭", "とんかつ檍", "とんき")):
        return "とんかつ"

    # 駅弁（改札内・駅構内売り場・shop=bento 等を優先回収）
    if has_any(("駅弁", "駅弁当", "旅弁当", "ekiben", "駅弁屋", "弁菜亭", "あなごめし うえの", "峠の釜めし", "いかめし阿部商店", "かにめし本舗かなや", "氏家待合所", "崎陽軒本店ショップ", "東筑軒 折尾本店")) or (
        shop == "bento" and re.search(r"駅|新幹線|ホーム|改札", name_raw)
    ):
        return "駅弁"

    if not amenity and shop in ("seafood", "butcher", "supermarket", "convenience", "greengrocer"):
        return "その他"

    if has_any(("丸亀製麺", "はなまるうどん", "こがね製麺所", "日の出製麺所", "資さんうどん", "牧のうどん")):
        return "うどん"
    if has_any(("町田商店", "一蘭", "一風堂", "天下一品", "来来亭", "山岡家", "幸楽苑", "魁力屋", "丸源ラーメン", "日高屋", "スガキヤ", "神座", "ずんどう屋", "魂心家", "壱角家", "吉村家", "王道家", "田所商店", "花月嵐", "蒙古タンメン中本", "六厘舎", "舎鈴", "三田製麺所", "つじ田", "afuri", "麺屋武蔵", "豚山", "ラーメンショップ", "ラーショ", "大勝軒", "無鉄砲", "塩元帥", "希望軒", "博多一幸舎", "博多一双", "元祖長浜屋", "長浜ナンバーワン", "坂内食堂", "中華蕎麦とみ田", "中華蕎麦 とみ田", "娘娘", "娘々", "漫々亭", "漫漫亭", "スタミナラーメン")):
        return "ラーメン"
    if has_any(("ロイヤルホスト", "ガスト", "サイゼリヤ", "ジョイフル", "デニーズ", "ココス", "びっくりドンキー", "炭焼きレストランさわやか", "ジョリーパスタ", "バーミヤン")):
        return "レストラン"
    if has_any(("吉野家", "すき家", "松屋", "なか卯", "ほっともっと", "ほっかほっか亭", "オリジン弁当", "とよ唐亭", "鶏笑", "マクドナルド", "モスバーガー", "ケンタッキー", "バーガーキング", "サブウェイ", "ドミノ・ピザ", "ドミノピザ", "ピザーラ", "ピザハット")):
        return "ファストフード"
    if amenity == "fast_food" and has_cuisine(("pizza",)):
        return "ファストフード"

    if (
        shop == "bakery"
        or has_cuisine(("bakery",))
        or has_any(("ベーカリー", "bakery", "ブーランジェリー", "boulangerie", "パン屋", "カレーパン"))
        or (re.search(r"(?:^|[\s・])パン(?:屋|工房|店|$)", name_raw) or (re.search(r"パン(?:\s|本店|支店|店|$)", name_raw) and not re.search(r"(ジャパン|フライパン|チャンピオン|パンダ|カンパニー|パネル|パンツ|スパン|スペイン)", name_raw)))
    ):
        return "パン"

    if (
        amenity == "ice_cream"
        or shop in ("pastry", "confectionery", "chocolate", "ice_cream")
        or has_cuisine(("pastry", "cake", "dessert", "donut", "crepe", "ice_cream"))
        or has_any(("パティスリー", "patisserie", "ケーキ", "スイーツ", "洋菓子", "菓子工房", "菓子司", "菓匠", "和菓子", "甘味処", "あんみつ", "きんつば", "たい焼き", "鯛焼", "ジェラート", "アイスクリーム", "かき氷", "ドーナツ", "タルト", "クレープ", "チョコレート", "ショコラ", "ドルチェ"))
    ):
        return "スイーツ"

    if has_any(("純喫茶", "喫茶", "喫茶室", "珈琲館", "珈琲店", "珈琲")) and not has_any(("カフェ", "cafe", "café")):
        return "喫茶"

    if (
        amenity == "cafe"
        or has_cuisine(("coffee_shop", "tea", "teahouse", "bubble_tea"))
        or has_any(("カフェ", "cafe", "café", "コーヒー", "ロースタリー", "roastery", "自家焙煎", "エスプレッソ", "茶寮", "茶房", "和カフェ", "ティールーム"))
    ):
        return "カフェ"

    is_sara_udon = "皿うどん" in name
    if not is_sara_udon and (
        "udon" in cuisine_set
        or has_any(("うどん", "ウドン", "饂飩", "おうどん", "讃岐", "さぬき", "きしめん", "ほうとう", "ひもかわ", "カレーうどん", "味噌煮込みうどん", "釜揚げ"))
    ):
        return "うどん"

    is_chinese_soba_like = has_any(("中華そば", "中華蕎麦", "支那そば", "鶏そば", "煮干そば", "塩そば", "醤油そば", "味噌そば", "油そば", "まぜそば", "台湾まぜそば", "つけそば"))
    is_yakisoba = has_any(("焼きそば", "やきそば", "ヤキソバ", "そばめし"))
    ramen_keywords = (
        "ラーメン", "らーめん", "らぁ麺", "らぁめん", "らあめん", "らぅめん", "拉麺", "蘭州拉麺",
        "つけ麺", "つけめん", "油そば", "まぜそば", "台湾まぜそば", "担々麺", "担担麺", "坦々麺", "坦坦麺", "汁なし",
        "中華そば", "中華蕎麦", "支那そば", "鶏そば", "煮干", "白湯",
        "ちゃんぽん", "チャンポン", "皿うどん",
        "麺屋", "麵屋", "麪屋", "麺家", "麺道", "麺匠", "麺房", "麺場", "麺酒場", "麺食堂",
        "豚骨", "とんこつ", "トンコツ", "家系", "二郎", "ヌードル",
    )
    if not has_any(("四川料理", "中華料理", "飯店", "酒家", "菜館")) and (has_cuisine(("ramen", "tsukemen")) or has_any(ramen_keywords)):
        return "ラーメン"

    if (
        not is_chinese_soba_like
        and not is_yakisoba
        and "のそば" not in name_raw
        and (
            ("soba" in cuisine_set and "ramen" not in cuisine_set)
            or has_any(("そば", "ソバ", "蕎麦", "蕎麥", "更科", "さらしな", "藪そば", "へぎそば", "出雲そば", "越前そば", "わんこそば", "出石そば", "瓦そば", "戸隠そば", "信州そば", "沖縄そば", "ソーキそば", "八重山そば", "宮古そば"))
        )
    ):
        return "そば"

    if has_any(("麺処", "麵処", "製麺", "製麺所")) and not has_any(("うどん", "そば", "蕎麦")):
        return "ラーメン"

    clean_chinese_name = name_raw.replace("中華街", "")
    if (
        has_cuisine(("chinese", "sichuanese", "cantonese", "hunanese", "taiwanese", "dim_sum", "dumplings", "gyoza", "hotpot"))
        or re.search(r"中華(?!そば)", clean_chinese_name)
        or has_any(("中国料理", "中国レストラン", "中国菜", "中国名菜", "町中華", "街中華", "四川", "広東", "北京", "上海", "香港", "台湾料理", "飲茶", "点心", "點心", "小籠包", "餃子", "ギョーザ", "ぎょうざ", "焼売", "シュウマイ", "豚まん", "肉まん", "麻婆", "マーボー", "麻辣湯", "麻辣烫", "マーラータン", "刀削麺", "火鍋", "飯店", "菜館", "酒家"))
    ):
        return "中華"

    if amenity in ("pub", "bar", "biergarten", "izakaya") or (
        "イタリアンバル" not in name
        and has_any(("居酒屋", "酒場", "酒亭", "大衆酒場", "立ち飲み", "立呑み", "角打ち", "カクウチ", "炉端", "炉ばた", "ろばた", "串カツ", "串かつ", "串揚げ", "やきとん", "もつ焼き", "焼鳥", "焼き鳥", "やきとり", "もつ鍋", "モツ酒場", "おでん", "横丁", "ダイニングバー", "和ダイニング", "ワインバル", "肉バル", "バル"))
    ):
        return "居酒屋"

    if has_cuisine(("unagi", "eel")) or has_any(("うなぎ", "鰻", "ウナギ", "ひつまぶし", "うな重", "うな丼", "蒲焼", "蒲焼き", "白焼", "白焼き", "鰻重", "鰻丼")):
        return "うなぎ"

    if has_cuisine(("sushi",)) or has_any(("寿司", "すし", "鮨", "寿し", "鮓", "回転寿司", "回転寿し", "立ち食い寿司", "江戸前")):
        return "寿司"

    if has_cuisine(("seafood", "fish")) or has_any(("海鮮丼", "マグロ丼", "うに丼", "いくら丼", "サーモン丼", "魚河岸", "活魚", "鮮魚", "海鮮", "浜焼き", "磯焼き", "牡蠣小屋", "カキ小屋", "かに道楽", "ふぐ", "河豚", "フグ", "てっちり", "鮪", "マグロ", "しらす")):
        return "海鮮"

    is_gyutan_teishoku = has_any(("牛タン", "牛たん", "たん焼", "たんや")) and not has_any(("焼肉", "ホルモン"))
    if not is_gyutan_teishoku:
        if has_cuisine(("teppanyaki", "okonomiyaki", "savory_pancakes")) or has_any(("鉄板焼", "鉄板焼き", "もんじゃ", "お好み焼き", "お好み焼", "広島焼", "ねぎ焼き", "ネギ焼き", "たこ焼き")):
            return "鉄板"
        if has_cuisine(("yakiniku", "bbq", "steak_house")) or has_any(("焼肉", "焼き肉", "ジンギスカン", "成吉思汗", "サムギョプサル", "ステーキ", "炭火焼肉")) or ("ホルモン" in name and "鍋" not in name):
            return "焼肉"

    if has_cuisine(("curry",)) or has_any(("カレー", "カリー", "curry", "スープカレー", "スープカリー", "スパイスカレー", "インドカレー", "グリーンカレー")):
        return "カレー"

    if (
        has_cuisine(("indian", "south_indian", "nepalese", "sri_lankan", "pakistani", "bangladeshi", "tibetan", "thai", "vietnamese", "rice_noodle", "pho", "indonesian", "malaysian", "singaporean", "filipino", "korean", "mexican", "tex-mex", "tacos", "peruvian", "turkish", "kebab", "middle_eastern", "arab", "falafel", "ethnic"))
        or has_any(("スリランカ", "インド料理", "ネパール料理", "ネパール", "ビリヤニ", "ビリヤーニ", "biryani", "タンドリー", "ミールス", "ダルバート", "チーズナン", "エスニック", "アジアン", "アジア料理", "タイ料理", "ガパオ", "カオマンガイ", "ベトナム料理", "バインミー", "バインセオ", "phở", "インドネシア", "ナシゴレン", "マレーシア", "シンガポール", "韓国料理", "チゲ", "スンドゥブ", "メキシコ料理", "メキシカン", "タコス", "タコライス", "ブリトー", "トルコ料理", "ケバブ", "中東", "ファラフェル", "ペルー料理"))
        or re.search(r"\bpho\b", name_raw, re.I)
        or re.search(r"(ベトナム|フォー専門|鶏フォー)", name_raw)
    ):
        return "エスニック"

    if has_cuisine(("italian", "pizza", "pasta")) or has_any(("イタリアンバル", "イタリアン", "イタリア料理", "トラットリア", "オステリア", "ピッツェリア", "ピッツァ", "ピザ", "リストランテ", "パスタ", "スパゲッティ", "スパゲティ")):
        return "イタリアン"

    if has_cuisine(("french", "western")) or has_any(("フレンチ", "フランス料理", "ビストロ", "ブラッスリー", "ガレット", "クレープリー", "洋食", "グリル", "ハンバーグ", "オムライス", "グラタン", "ドリア", "カツレツ")):
        return "洋食"

    if amenity == "fast_food" or has_cuisine(("burger", "beef_bowl", "kebab", "tacos", "hot_dog", "sandwich")) or has_any(("ハンバーガー", "バーガー", "フライドチキン", "唐揚げ専門", "からあげ専門", "からあげ", "唐揚げ", "牛丼", "豚丼", "弁当", "お弁当", "おにぎり", "おむすび", "ホットドッグ", "サンドイッチ", "サンドウィッチ", "ファストフード", "テイクアウト専門")):
        return "ファストフード"

    if has_cuisine(("tonkatsu",)) or has_any(("定食", "食堂", "とんかつ", "トンカツ", "豚カツ", "牛タン", "牛たん", "たん焼", "たんや", "天丼", "親子丼", "丼")):
        return "定食"

    if has_cuisine(("japanese", "kyo_ryouri", "tempura")) or has_any(("和食", "日本料理", "割烹", "小料理", "料亭", "会席", "懐石", "御膳", "天ぷら", "天麩羅", "しゃぶしゃぶ", "すき焼き", "水炊き", "郷土料理")):
        return "和食"

    if amenity == "restaurant" or has_any(("ファミレス", "ファミリーレストラン", "レストラン", "ビュッフェ", "ブッフェ", "バイキング", "オールデイダイニング", "ダイニング")):
        return "レストラン"

    return "その他"



def classify_categories(tags: dict) -> list[str]:
    """Return deduplicated multi-tag categories (primary first) allowing cross-category overlaps."""
    primary = classify_category(tags)
    cats: list[str] = []

    def add(c: str):
        if c and c not in cats:
            cats.append(c)

    add(primary)
    cuisine = (tags.get("cuisine") or "").lower()
    cuisine_set = {s.strip() for s in cuisine.split(";") if s.strip()}
    name_raw = tags.get("name") or ""
    name = name_raw.lower()
    amenity = (tags.get("amenity") or "").lower()
    shop = (tags.get("shop") or "").lower()

    def has_cuisine(keys):
        return any(k in cuisine_set or k in cuisine for k in keys)

    def has_any(keys):
        return any(k in name for k in keys)

    # うどん・そば併記店舗（専門店は分離、両方出す店のみ重複付与）
    has_udon_name = "皿うどん" not in name and has_any(("うどん", "ウドン", "饂飩"))
    has_soba_name = (
        has_any(("そば", "ソバ", "蕎麦", "蕎麥"))
        and not has_any(("中華そば", "中華蕎麦", "支那そば", "鶏そば", "煮干そば", "塩そば", "醤油そば", "味噌そば", "油そば", "まぜそば", "台湾まぜそば", "つけそば", "焼きそば", "やきそば", "ヤキソバ", "そばめし"))
        and "のそば" not in name_raw
    )
    if has_udon_name and has_soba_name:
        add("うどん")
        add("そば")

    # 沖縄そば系：そば + ラーメン重複許可
    if has_any(("沖縄そば", "ソーキそば", "八重山そば", "宮古そば")) or (
        ("okinawa_soba" in cuisine_set or "okinawan" in cuisine_set) and "そば" in name
    ):
        add("そば")
        add("ラーメン")

    # ちゃんぽん / 皿うどん
    if has_any(("ちゃんぽん", "チャンポン")):
        add("ラーメン")
        add("中華")
    if has_any(("皿うどん",)):
        add("ラーメン")
        add("うどん")
        add("中華")

    # 中華系麺類・台湾系麺類・刀削麺・麻辣湯
    if has_any(("担々麺", "担担麺", "坦々麺", "坦坦麺", "台湾ラーメン", "台湾まぜそば", "酸辣湯麺")):
        add("ラーメン")
        add("中華")
    if has_any(("刀削麺", "麻辣湯", "麻辣烫", "マーラータン")):
        add("中華")
        add("ラーメン")

    # 焼きそば / そばめし
    if has_any(("焼きそば", "やきそば", "ヤキソバ")):
        add("そば")
        add("中華")
    if has_any(("そばめし",)):
        add("そば")
        add("中華")
        add("鉄板")

    # カレー系麺類
    if has_any(("カレーうどん",)):
        add("うどん")
        add("カレー")
    if has_any(("カレーラーメン",)):
        add("ラーメン")
        add("カレー")
    if has_any(("カレーそば",)):
        add("そば")
        add("カレー")

    # ベーカリーカフェ（パン + カフェ）
    is_bakery = shop == "bakery" or has_cuisine(("bakery",)) or has_any(("ベーカリー", "bakery", "ブーランジェリー", "boulangerie", "パティスリー", "patisserie", "パン屋"))
    is_cafe = amenity == "cafe" or has_cuisine(("coffee_shop", "tea", "teahouse")) or has_any(("カフェ", "cafe", "café", "喫茶", "珈琲", "コーヒー"))
    if is_bakery and is_cafe:
        add("パン")
        add("カフェ")

    # ラーメン居酒屋 / 麺酒場
    if has_any(("麺酒場", "ラーメン居酒屋", "ラーメンバー", "らーめん居酒屋")):
        add("ラーメン")
        add("居酒屋")

    # とんかつ・かつ丼系：「定食」も重複付与（カツカレーは「カレー」も）
    if primary == "とんかつ":
        add("定食")
        if has_any(("カツカレー", "かつカレー", "かつかれー")):
            add("カレー")

    # 日本酒居酒屋・焼酎バー・泡盛専門：常に「居酒屋」も重複付与
    if primary == "日本酒居酒屋" or (
        (amenity in ("izakaya", "bar", "pub") or has_any(("居酒屋", "酒場", "バル", "バー", "bar")))
        and has_any(("日本酒", "焼酎", "泡盛", "地酒", "黒糖焼酎", "本格焼酎"))
    ):
        add("日本酒居酒屋")
        add("居酒屋")

    # OSMの複数cuisineタグ重複反映
    if len(cuisine_set) >= 2:
        if has_cuisine(("ramen", "tsukemen")):
            add("ラーメン")
        if "udon" in cuisine_set:
            add("うどん")
        if "soba" in cuisine_set:
            add("そば")
        if has_cuisine(("chinese", "sichuanese", "cantonese", "taiwanese", "dim_sum", "dumplings", "gyoza")):
            add("中華")
        if has_cuisine(("unagi", "eel")):
            add("うなぎ")
        if has_cuisine(("sushi",)):
            add("寿司")
        if has_cuisine(("seafood", "fish")):
            add("海鮮")
        if has_cuisine(("yakiniku", "bbq", "teppanyaki", "okonomiyaki")):
            add("鉄板")
        if has_cuisine(("curry", "indian", "nepalese", "thai", "vietnamese", "korean", "ethnic")):
            add("カレー")

    non_other = [c for c in cats if c != "その他"]
    return non_other if non_other else cats


def fetch_overpass(bbox):
    s, w, n, e = bbox
    query = f"""
    [out:json][timeout:60];
    (
      node["amenity"~"restaurant|fast_food|pub|bar|izakaya|cafe"]({s},{w},{n},{e});
      way["amenity"~"restaurant|fast_food|pub|bar|izakaya|cafe"]({s},{w},{n},{e});
      node["shop"="bento"]({s},{w},{n},{e});
      node["shop"="kiosk"]["name"~"駅弁"]({s},{w},{n},{e});
      node["name"~"駅弁"]({s},{w},{n},{e});
    );
    out center tags;
    """
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    req = urllib.request.Request(OVERPASS_URL, data=data, method="POST")
    req.add_header("User-Agent", "MeshilogSyncBot/1.0")
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8")).get("elements", [])


def sync_area(area, dry_run: bool = False):
    s, w, n, e = area["bbox"]
    block_id = area["block"]
    print(f"Syncing {area['name']} -> data/places_{block_id}.json ...")
    elements = fetch_overpass(area["bbox"])
    now_iso = datetime.now(JST).isoformat(timespec="seconds")

    current_map: dict[str, dict] = {}
    for el in elements:
        tags = el.get("tags") or {}
        name = (tags.get("name") or "").strip()
        if not name:
            continue
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lng = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None or lng is None:
            continue

        start_date = (tags.get("start_date") or tags.get("opening_date") or "")[:10]
        if start_date and len(start_date) == 10 and start_date > TODAY_JST:
            continue

        osm_id = f"osm:{el['type']}/{el['id']}"
        addr = "".join(
            filter(None, [tags.get("addr:province") or tags.get("addr:state"), tags.get("addr:city"), tags.get("addr:suburb"), tags.get("addr:quarter"), tags.get("addr:housenumber")])
        )
        source_url = tags.get("website") or tags.get("contact:website") or f"https://www.openstreetmap.org/{el['type']}/{el['id']}"
        current_map[osm_id] = {
            "osm_id": osm_id,
            "shop_name": name,
            "category": classify_categories(tags)[0],
            "categories": classify_categories(tags),
            "address": addr or None,
            "lat": round(float(lat), 6),
            "lng": round(float(lng), 6),
            "status": "open",
            "first_seen_at": start_date or None,
            "closed_at": None,
            "source_url": source_url,
            "rating": None,
            "is_featured": False,
        }

    # Detect closed OSM places (only osm:* IDs inside this bbox that disappeared; never touch imozuru:* curated rows)
    existing = store_json.load_block_places(block_id)
    newly_closed: list[dict] = []
    for r in existing:
        oid = str(r.get("osm_id") or "")
        if not oid.startswith("osm:"):
            continue
        if r.get("status") != "open":
            continue
        rlat, rlng = r.get("lat"), r.get("lng")
        if rlat is None or rlng is None:
            continue
        if s <= float(rlat) <= n and w <= float(rlng) <= e and oid not in current_map:
            newly_closed.append({**r, "status": "closed", "closed_at": now_iso})

    rows = list(current_map.values()) + newly_closed
    if not dry_run and rows:
        added, updated = store_json.upsert_block_places(block_id, rows)
        print(f"Done {area['name']}: fetched={len(current_map)}, added={added}, updated={updated}, newly_closed={len(newly_closed)}")
    else:
        print(f"DRY RUN {area['name']}: fetched={len(current_map)}, would_close={len(newly_closed)}")


def main() -> int:
    dry_run = (os.environ.get("DRY_RUN") or "false").lower() == "true"
    for area in TARGET_AREAS:
        sync_area(area, dry_run=dry_run)
    if not dry_run:
        store_json.rebuild_manifest(strict=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
