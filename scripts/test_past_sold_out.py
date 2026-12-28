"""
小売店の過去の売り切れ品の取り込み(2026-12-29、ユーザー「収集できるものは収集してデータに蓄積させること」)の回帰テスト。
ネットワークには出ない。収集の本体(update_products.main)を、作り物のフィードと一時フォルダで動かして確かめる。
ルールを変えたら必ず実行すること:
    python scripts/test_past_sold_out.py
(失敗があれば終了コード1。ワークフローには組み込んでいない)
"""
import contextlib
import io
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import update_products as up  # noqa: E402

failures = []


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


# ---- どの収集元が売り切れも集めるか(update_sources.json) ----
for key in ("antenna", "southbound", "kyoto"):
    check(f"{key} collects sold-out items", up.include_sold_out(key), True)

# ---- 同じ銘柄の判定: 缶サイズ違い・再掲載は1件、中身が違えば別 ----
rec = lambda **kw: {"name": "Stone IPA", "brewery": "Stone Brewing", "abv": "6.9%", "hops": ["Magnum", "Chinook"], "style": "IPA", **kw}  # noqa: E731
check("listing_key ignores punctuation, spacing and brewery spelling",
      up.listing_key(rec(name="Stone  IPA!", brewery="Stone")) == up.listing_key(rec(brewery="Stone Brewing")),
      up.normalize_brewery("Stone") == up.normalize_brewery("Stone Brewing"))
check("listing_key separates different beers", up.listing_key(rec()) == up.listing_key(rec(name="Stone Hazy IPA")), False)
check("a brewery name left in front of the beer name is ignored",
      up.listing_key(rec(brewery="Modern Times", name="Modern Times West Coast IPA"))
      == up.listing_key(rec(brewery="Modern Times", name="West Coast IPA")), True)
check("also when the brewery field says 'Brewing' and the name does not",
      up.listing_key(rec(brewery="Green Flash Brewing", name="Green Flash West Coast IPA"))
      == up.listing_key(rec(brewery="Green Flash Brewing", name="West Coast IPA")), True)
check("same ABV and hops is the same release", up.same_release(rec(), rec()), True)
check("Cryo and plain hop count as the same release", up.same_release(rec(hops=["Citra Cryo"]), rec(hops=["Citra"])), True)
check("different ABV is another brew", up.same_release(rec(), rec(abv="7.5%")), False)
check("different hops is another brew", up.same_release(rec(), rec(hops=["Citra"])), False)
check("one side without hops is still the same release", up.same_release(rec(), rec(hops=[])), True)
check("no ABV: different style class keeps both", up.same_release(rec(abv="-", style="Hazy IPA"), rec(abv="-", style="Pilsner")), False)

# ---- 月次監査の重複候補は、取り込みと同じく中身の違う組を挙げない ----
import audit_catalog as ac  # noqa: E402

pair = lambda **kw: [dict(rec(), id="a", source="antenna"), dict(rec(**kw), id="b", source="antenna")]  # noqa: E731
check("monthly audit lists a same-release pair", len(ac.find_duplicate_candidates(pair(), {"antenna"})), 1)
check("monthly audit skips a different brew", ac.find_duplicate_candidates(pair(abv="7.5%"), {"antenna"}), [])

# ---- 名前の缶サイズ表記 ----
def antenna_name(title, maker="Stone"):
    p = {"handle": "x", "title": title, "body_html": f"<ul><li>ブリュワリー：{maker}</li></ul>", "product_type": maker,
         "vendor": "IPA", "images": []}
    return up.parse_antenna_product(p, "antenna", "https://example.com")["name"]


check("(19.2oz) is stripped from the name", antenna_name("Stone Scorpion Bowl IPA (19.2oz) / ストーン(568ml)"), "Scorpion Bowl IPA")
check("(12oz) is stripped from the name", antenna_name("Stone Scorpion Bowl IPA (12oz) / ストーン(355ml)"), "Scorpion Bowl IPA")

# ---- グッズ(蔵元欄がショップ自身の「Antenna America」)は対象外 ----
check("shop merchandise is out of scope",
      up.shopify_scope({"vendor": "Antenna America", "tags": [], "product_type": "Antenna America", "handle": "m001"}, "antenna")[0], False)

# ---- 別名でまとめた結果の重複と、区切り間違い ----
check("aliases that meet are listed once", up.split_hops("Azzaca, Azacca, HBC-586, Krush"), ["Azacca", "Krush"])
check("'Simcoe,Cryo' is Simcoe Cryo", up.split_hops("Simcoe,Cryo, Cascade"), ["Simcoe Cryo", "Cascade"])
check("an ordinary 'Cryo Pop' is untouched", up.split_hops("Mosaic, Cryo Pop"), ["Mosaic", "Cryo Pop"])


# ---- 収集の本体: いまの商品を先に登録し、過去の売り切れ品は公開日で足す ----
today = date.today()


def stamp(days_ago):
    return (today - timedelta(days=days_ago)).isoformat() + "T10:00:00+09:00"


def product(handle, beer, days_ago, available, abv="6.0%", spec="Citra"):
    body = (f"<ul><li>ブリュワリー：Test Brewing</li><li>スタイル：Hazy IPA</li><li>ABV：{abv}</li>"
            + (f"<li>ホップ：{spec}</li>" if spec else "") + "</ul>")
    return {"handle": handle, "title": f"Test Brewing {beer} (473ml) / テスト", "body_html": body, "product_type": "Test Brewing",
            "vendor": "IPA", "tags": ["Beer"], "images": [{"src": "https://example.com/a.jpg"}],
            "variants": [{"available": available, "price": "1000"}], "published_at": stamp(days_ago)}


catalog = [
    product("b900-c00001", "Now On Sale", 40, True),
    product("b900-c00002", "Now On Sale", 400, False),               # 同じ銘柄の昔の掲載 -> 足さない
    product("b900-c00003", "Now On Sale", 500, False, abv="8.0%"),   # 名前は同じでも度数が違う -> 足す
    product("b900-c00004", "Old Only", 300, False, spec=""),         # 過去の売り切れ品 -> 足す
    product("b900-c00005", "Old Only", 200, False, spec="Mosaic"),   # 同じ銘柄の掲載が2つ -> ホップのある方を1件
    product("b900-c00006", "Sold Out Yesterday", 1, False),          # 公開直後の売り切れ -> 今までどおり今日の日付
]

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / "data").mkdir()
    (work / "data" / "products.json").write_text(json.dumps({"last_updated": str(today), "products": []}), encoding="utf-8")
    up.DATA_PATH = work / "data" / "products.json"
    up.ROOT = work
    shop = next(s for s in up.load_sources() if s["source_key"] == "antenna")
    up.load_sources = lambda: [shop]
    up.fetch_catalog = lambda base_url: catalog
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        up.main()
    data = json.loads((work / "data" / "products.json").read_text(encoding="utf-8"))["products"]
    summary = json.loads((work / "data" / "last_run_summary.json").read_text(encoding="utf-8"))

ids = {p["id"]: p for p in data}
check("registered handles", sorted(ids), ["b900-c00001", "b900-c00003", "b900-c00005", "b900-c00006"])
check("the on-sale item is dated today", ids.get("b900-c00001", {}).get("added"), str(today))
check("a fresh sold-out item is dated today", ids.get("b900-c00006", {}).get("added"), str(today))
check("a past sold-out item is dated by its publish date", ids.get("b900-c00003", {}).get("added"), stamp(500)[:10])
check("the duplicate listing keeps the entry with hops", ids.get("b900-c00005", {}).get("hops"), ["Mosaic"])
check("summary counts past items", summary.get("past_sold_out_added"), 2)
check("summary counts skipped listings", summary.get("past_listings_skipped"), 2)

if failures:
    print(f"FAILED {len(failures)}")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print("OK: past sold-out collection cases passed")
