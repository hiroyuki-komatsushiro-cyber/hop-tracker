"""
登録済み商品の更新(update_products.refresh_changes / refresh_hops)と、売り切れ新商品の登録判定の回帰テスト。
実際に起きた/起きかけた例を使っている。ルールを変えたら必ず実行すること:
    python scripts/test_refresh.py
(失敗があれば終了コード1。週次/月次のワークフローには組み込んでいない)
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import update_products as up  # noqa: E402

KNOWN = up.known_hop_names()
failures = []


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


def hops(stored, spec, desc, expect, expect_review=False, desc_known=True):
    new, why = up.refresh_hops(stored, spec, desc if desc_known else None, KNOWN)
    if new == stored:  # 保存値と同じ案は「変更なし」(refresh_changesもそう扱う)
        new = None
    check(f"hops stored={stored} spec={spec} desc={desc}", new, expect)
    check(f"  review flag stored={stored} spec={spec}", bool(why), expect_review)


# ---- ホップ: スペック欄が根拠 ----
# Sierra Nevada Rad Little Thing: サイトのスペック欄と説明文が一致して一新されている -> 置き換え
hops(["Citra", "Mosaic", "Galaxy"], ["Bravo", "Chinook", "Citra", "Crystal", "Magnum"],
     ["Bravo", "Chinook", "Citra", "Crystal", "Magnum"], ["Bravo", "Chinook", "Citra", "Crystal", "Magnum"])
# Revision DIPA: 保存値のCitraがスペック欄にも説明文にも無い -> 置き換え
hops(["Citra", "Simcoe", "Mosaic"], ["Simcoe", "Mosaic"], ["Simcoe", "Mosaic"], ["Simcoe", "Mosaic"])
# Faction Pale: スペック欄に無いApolloが説明文に書かれている(ユーザー指示で補った品種) -> 触らない
hops(["Mosaic", "Columbus", "Apollo"], ["Mosaic", "Columbus"], ["Mosaic", "Apollo", "Columbus"], None)
# スペック欄が保存値の一部だけで、残りの保存値がサイトのどこにも無い -> サイトの記載に置き換える(Revision DIPAと同じ型)
hops(["Citra", "Mosaic", "Simcoe"], ["Citra", "Mosaic"], [], ["Citra", "Mosaic"])
# 同じ型でも、残りの保存値を説明文が裏付けているなら残す(WCB Campfire Storiesのような、欄と本文で品種が違うもの)
hops(["Cascade", "Centennial", "Chinook"], ["Cascade", "Centennial"], ["Cascade", "Chinook"], None)
# サイトのスペック欄に品種が増えただけ -> 追記
hops(["Cashmere", "Amarillo"], ["Callista", "Bravo", "Amarillo", "Cashmere"], [],
     ["Cashmere", "Amarillo", "Callista", "Bravo"])
# 保存値が空 -> サイトの記載で埋める
hops([], ["Citra", "Mosaic"], [], ["Citra", "Mosaic"])
# サイトの欄が空 -> 保存値を消さない
hops(["Citra", "Mosaic"], [], [], None)
# 加工品の違い(Citra CryoとCitra)は同じ品種として扱う -> 触らない
hops(["Citra"], ["Citra Cryo"], [], None)
# サイトの欄に未知の名前(チャートに無い) -> 適用せず確認へ
hops(["Mosaic", "Simcoe"], ["Mosaic", "Simcoe", "Zzyzx Hop"], [], None, expect_review=True)
# 説明文が取れない収集元(WCBの一覧): 置き換えはせず追記のみ
hops(["Cascade", "Chinook"], ["Cascade", "Centennial"], None, ["Cascade", "Chinook", "Centennial"], desc_known=False)

# ---- ホップ: 説明文が根拠(スペック欄が空) ----
# Cosmic Little Thing: スペック欄は「-」、説明文はComet/Strata/Helios。保存値(古い記載)と共通の品種が無い -> 置き換え
hops(["Citra", "Mosaic", "Simcoe", "Galaxy"], [], ["Comet", "Strata", "Helios"], ["Comet", "Strata", "Helios"])
# 共通の品種がある(説明文が一部だけ書いている)ときは消さず追記のみ
hops(["Citra", "Mosaic", "Simcoe"], [], ["Citra", "Comet"], ["Citra", "Mosaic", "Simcoe", "Comet"])
# 説明文由来で既に入っている -> 触らない
hops(["Comet", "Strata", "Helios"], [], ["Comet", "Strata", "Helios"], None)

# ---- スペック欄の記載ゆれが正規化後に一致する(表記ゆれだけで更新しない) ----
check("normalize German Tettnang", up.split_hops("German Tettnang, German Mittelfruh"), ["Tettnanger", "Hallertauer Mittelfruher"])
check("normalize Varying dropped", up.split_hops("Mosaic, Simcoe, Saaz, Cascade & Varying"), ["Mosaic", "Simcoe", "Saaz", "Cascade"])
check("normalize Citrulicious dropped", up.split_hops("Citra, Nelson Sauvin,Citrulicious Hop Oil"), ["Citra", "Nelson Sauvin"])
check("normalize Hersbrucker", up.split_hops("Cascade, Hersbrucker"), ["Cascade", "Hersbrucker Spat"])
check("expand Nelson Simcoe", up.split_hops("Citra, Nelson Simcoe"), ["Citra", "Nelson Sauvin", "Simcoe"])
check("normalize Alora known", "Alora" in KNOWN and "HBC 522" in KNOWN, True)


# ---- refresh_changes 全体 ----
def rc(stored, live, desc=None):
    return up.refresh_changes(stored, live, desc, KNOWN)


base = {"name": "Hop Reach IPA", "style": "IPA", "abv": "6.2%", "hops": ["Cascade"]}
# ABV: 数値が変わった -> 更新。同じ数値・サイトが空 -> 触らない
ch, _ = rc(base, {**base, "abv": "6.8%"})
check("abv changed", ch.get("abv"), ("6.2%", "6.8%"))
ch, _ = rc(base, {**base, "abv": "6.2%"})
check("abv same", "abv" in ch, False)
ch, _ = rc(base, {**base, "abv": "-"})
check("abv blank on site keeps stored", "abv" in ch, False)
ch, _ = rc({**base, "abv": "-"}, {**base, "abv": "5.5%"})
check("abv fill from blank", ch.get("abv"), ("-", "5.5%"))

# スタイル: 細分類が変わる -> 更新 / 言い換えだけ -> 触らない / 販売注記・文章 -> 採らない / 分類できない -> 採らない
ch, _ = rc({**base, "style": "IPA"}, {**base, "style": "West Coast IPA"})
check("style IPA->WC IPA", ch.get("style"), ("IPA", "West Coast IPA"))
ch, _ = rc({**base, "style": "Hazy DIPA"}, {**base, "style": "Double IPA"})
check("style paraphrase (same class) untouched", "style" in ch, False)
ch, _ = rc({**base, "style": "Hazy IPA"}, {**base, "style": "Northeast-Style IPA"})
check("style NE paraphrase untouched", "style" in ch, False)
ch, _ = rc({**base, "style": "Saison"}, {**base, "style": "Southbound限定の商品！お一人様1本まで。Only available at Southbound! Limit one bottle per person."})
check("style sales note rejected", "style" in ch, False)
ch, _ = rc({**base, "style": "IPA"}, {**base, "style": "Limit one bottle per person"})
check("style unclassifiable rejected", "style" in ch, False)
ch, _ = rc({**base, "style": "Sour"}, {**base, "style": "Belgian Witbier (Oak-Barrel-Aged)"})
check("style Sour->Witbier", ch.get("style"), ("Sour", "Belgian Witbier (Oak-Barrel-Aged)"))
ch, _ = rc({**base, "style": "DIPA"}, {**base, "style": "DDH QIPA"})
check("QIPA stays double-class (no change)", "style" in ch, False)

# 名前: 通常は触らない(ブリュワリー名の有無)。再発売(細分類と度数が同時に変わる)だけ追従
ch, _ = rc({**base, "name": "Coronado Weekend Vibes IPA"}, {**base, "name": "Weekend Vibes IPA"})
check("name decoration untouched", "name" in ch, False)
soccer = {"name": "Ambitious Ales Soccer Pants WC IPA", "style": "West Coast IPA", "abv": "6.5%", "hops": []}
ch, _ = rc(soccer, {"name": "Soccer Pants DDH Hazy DIPA", "style": "DDH Hazy DIPA", "abv": "8%", "hops": []})
check("relaunch updates style+abv+name", sorted(ch), ["abv", "name", "style"])
check("relaunch name", ch["name"], ("Ambitious Ales Soccer Pants WC IPA", "Soccer Pants DDH Hazy DIPA"))

# 説明文・画像は更新対象外
ch, _ = rc({**base, "description": "旧", "image": "a.jpg"}, {**base, "description": "新", "image": "b.jpg"})
check("description/image untouched", ch, {})

# ---- 売り切れ新商品の登録判定 ----
today = date.today()
iso = lambda d: d.isoformat() + "T12:00:00+09:00"  # noqa: E731
check("published 3 days ago", up.recently_published({"published_at": iso(today - timedelta(days=3))}, 14), True)
check("published 20 days ago", up.recently_published({"published_at": iso(today - timedelta(days=20))}, 14), False)
check("published_at missing", up.recently_published({}, 14), False)
check("window 0 disables", up.recently_published({"published_at": iso(today)}, 0), False)

# ---- 収集対象の判定(Mixパックの扱い) ----
check("Mix pack now in scope", up.shopify_scope({"vendor": "Mix", "tags": ["Beer"], "product_type": "49th State Brewing"}, "antenna")[0], True)
check("Merchandise out of scope", up.shopify_scope({"vendor": "Merchandise", "tags": [], "product_type": "x"}, "antenna")[0], False)
check("Southbound Set out of scope", up.shopify_scope({"product_type": "Set"}, "southbound")[0], False)


def in_scope(style, vendor="Other", tags=("Beer", "BTOB"), product_type="X Brewing"):
    """Antennaの商品(スペック欄のスタイルだけ指定)が収集対象か。実データと同じ <li>スタイル：…</li> の形"""
    body = "<ul><li>スタイル：%s</li></ul>" % style if style else ""
    return up.shopify_scope({"vendor": vendor, "tags": list(tags), "product_type": product_type, "body_html": body}, "antenna")[0]


# ---- ビール以外の飲料の混入(2026-12-01 Hard Tea 4件、12-08 Kure's Craft BeverageのRTD cocktail 4件+NA Ginger Beer 1件) ----
# スペック欄のスタイルが新しい名前でも、文字列で捕まえる(vendor/タグには出ない: vendor="Other"、タグはBeer/BTOB)
check("RTD cocktail (Kure's Colorado Mule) out of scope", in_scope("RTD cocktail", product_type="Kure's Craft Beverage"), False)
check("NA Ginger Beer (Kure's) out of scope", in_scope("NA Ginger Beer", product_type="Kure's Craft Beverage"), False)
check("Hard Tea out of scope (vendor)", in_scope("Hard Tea", vendor="Hard Tea", product_type="Night Shift"), False)
check("Hard Tea out of scope (style only, other vendor)", in_scope("Hard Tea"), False)
check("Hard Kombucha out of scope", in_scope("Hard Kombucha", vendor="Kombucha"), False)
check("Hard Kombucha Cocktail out of scope", in_scope("Hard Kombucha Cocktail"), False)
check("Kombucha vendor without a spec style out of scope", in_scope("", vendor="Kombucha"), False)
check("Hard Sparkling Lemonade out of scope", in_scope("Hard Sparkling Lemonade", product_type="Green Cheek"), False)
# 巻き込まないもの(ビール・サイダー・シャンディ。Vodka樽熟成のビールは「vodka」単独では除外しない)
check("Pina Colada Sour stays", in_scope("Pina Colada Sour", vendor="Sour", product_type="Toppling Goliath"), True)
check("Strawberry Lemonade Shandy stays", in_scope("Strawberry Lemonade Shandy", product_type="UFO Beer Company"), True)
check("Ginger Hard Cider stays", in_scope("Ginger Hard Cider", vendor="Cider", product_type="Stowe Cider"), True)
check("Whisky Highball Hard Cider stays", in_scope("Whisky-flavored Highball Hard Cider", vendor="Cider", product_type="Shacksbury"), True)
check("Vodka barrel-aged stout stays", in_scope("Vodka Barrel-Aged Imperial Stout", vendor="Stout"), True)
check("Hazy IPA stays", in_scope("Hazy IPA", vendor="Hazy IPA"), True)
check("Tart Ale stays", in_scope("Tart Ale", vendor="Sour"), True)

# ---- 商品名: 先頭の販促タグを除く(英字の銘柄名が続くときだけ) ----
def antenna_name(title, product_type=""):
    p = {"handle": "x", "title": title, "body_html": "<ul><li>ブリュワリー：%s</li></ul>" % product_type, "product_type": product_type,
         "vendor": "IPA", "images": []}
    return up.parse_antenna_product(p, "antenna", "https://example.com")["name"]


check("promo tag stripped", antenna_name("【再入荷】Pizza Port Swami's IPA (355ml) / スワミズIPA", "Pizza Port"), "Swami's IPA")
check("multi tag stripped", antenna_name("【ACBE2026でも大注目！】Embolden Beer Co Shogun - The Warrior Rice Lager (473ml) / x", "Embolden Beer Co"),
      "Shogun - The Warrior Rice Lager")
check("japanese set name keeps tag", antenna_name("【Pilsロゴグラス付き】Sierra Nevada 飲み比べ11本セット", ""), "【Pilsロゴグラス付き】Sierra Nevada 飲み比べ11本セット")
check("banner stripped from a single beer", antenna_name("＼新宿店オープン記念1本購入でラベル1枚プレゼント／Monkish Shinjuku DDH Hazy IPA (473ml) / 新宿", "Monkish"), "Shinjuku DDH Hazy IPA")
check("banner kept on a Japanese set name", antenna_name("＼新宿西口店オープン記念ビール入り／Monkish 満喫8本セット【11/26出荷】", "Monkish"), "＼新宿西口店オープン記念ビール入り／Monkish 満喫8本セット【11/26出荷】")
check("normalize German Hallertau Mittelfruh", up.split_hops("German Hallertau Mittelfruh"), ["Hallertauer Mittelfruher"])
check("normalize Nectaron2026 (harvest year glued on)", up.split_hops("Citra, Nectaron2026"), ["Citra", "Nectaron"])
# 2026-12-15: 総チェックで出た未知名の解決(実データの例)
check("Samba is the old name of Zamba", up.split_hops("Samba"), ["Zamba"])
check("Wet Centennial is Centennial", up.split_hops("Wet Centennial"), ["Centennial"])
# 2026-12-25: WCB TDHSSR 2027 の「w/」行 / Vertere Miniata のホップ欄
check("EG written after the variety (WCB TDHSSR 2027)", up.wcb_hops("w/Comet EG CGX, El Dorado CGX, Mosaic, Nelson Sauvin, El Dorado & Strata"),
      ["Comet CGX", "El Dorado CGX", "Mosaic", "Nelson Sauvin", "El Dorado", "Strata"])
check("Experimental Manilita is Manilita (Vertere Miniata)", up.split_hops("Riwaka, Moutere, Experimental Manilita"), ["Riwaka", "Moutere", "Manilita"])
# 2026-12-21 Antenna Pizza Port Mountain Guide IPA: "Simcoe Hyperboost" = YCH HyperBoost extract of Simcoe (chart spelling HyperBoost)
check("Simcoe Hyperboost takes the chart spelling", up.split_hops("Simcoe, Simcoe Hyperboost"), ["Simcoe", "Simcoe HyperBoost"])
check("bare LUPOMAX fills the Citra slot (WCB Starwatcher Xmas)", up.split_hops("LUPOMAX, Mosaic, Simcoe"), ["Citra Lupomax", "Mosaic", "Simcoe"])
# 2026-12-22: Societe The Debutante のスペック欄 / WCB Slow Motion の「w/」行(区切りが"#")
check("Styrian Golding Hops is Savinjski Golding", up.split_hops("Saaz, Styrian Golding Hops"), ["Saaz", "Savinjski Golding"])
check("'#' typed as a separator (WCB Slow Motion)", up.split_hops("Idaho7, El Dorado # El Dorado CGX"), ["Idaho 7", "El Dorado", "El Dorado CGX"])
check("pumpkin is an adjunct, not a hop (WCB Spiced Solstice)", up.split_hops("Pumpkin"), [])
check("Riwaka Amplifire Fresh Hop Oil", up.split_hops("Citra, Riwaka Amplifire Fresh Hop Oil"), ["Citra", "Riwaka Amplifire"])
check("Tropical Fusion SubZero Kief shares the WCB spelling", up.split_hops("Tropical Fusion SubZero Kief"), ["Tropical Fusion Kief"])
# 2026-12-17: Equinoxは Ekuanot の旧称(2016年に改称)。スペック欄に旧称で書かれても同じ品種として数える
check("Idaho is Idaho 7 (Blacktide MONSTER GOLD names it in its own description)", up.split_hops("Strata, Idaho, Loral, Idaho Gem"), ["Strata", "Idaho 7", "Loral", "Idaho Gem"])
check("Equinox is the old name of Ekuanot", up.split_hops("Equinox, Citra"), ["Ekuanot", "Citra"])
check("Amplifire counts as a concentrate of the base variety", up.hop_core("Riwaka Amplifire"), "Riwaka")
KNOWN_NOW = up.known_hop_names()
for _name in ("Zamba", "Centennial", "Citra Lupomax", "Riwaka Amplifire", "Limequat", "Galaxy Abstrax", "Simcoe Abstrax", "Nelson Sauvin Cryo",
              "Eclipse", "Citra Abstrax"):
    check(f"chart has {_name}", _name in KNOWN_NOW, True)

if failures:
    print(f"FAILED {len(failures)}")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print("OK: all refresh / registration-rule cases passed")
