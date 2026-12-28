"""
奈良醸造(nara_list)とBlacktide Brewing(blacktide_rest)の収集(2026-12-21追加)の回帰テスト。ネットワークには一切出ない。
例は実際のページ・実際のホップ欄(scripts/fixtures/ の実物の抜粋と、2026-12-18に全銘柄を調べて出てきた行)。ルールを変えたら必ず実行すること:
    python scripts/test_nara_blacktide.py
(失敗があれば終了コード1。週次/月次のワークフローには組み込んでいない)
"""
import contextlib
import io
import json
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import audit_catalog as ac  # noqa: E402
import coverage_check as cc  # noqa: E402
import update_products as up  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
failures = []
Z = "\u200b"  # ゼロ幅スペース(奈良醸造Arrivalのホップ欄の先頭に2個入っている)


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


def fixture(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


known = up.known_hop_names()

# ---- ホップ欄の読み方(両ブルワリー共通。実際の行) ----
ROW_CASES = [
    # 奈良醸造
    ("Citra, Mosaic", [], ["Citra", "Mosaic"]),
    (Z + Z + "Citra, Mosaic", [], ["Citra", "Mosaic"]),                       # Arrival: ゼロ幅スペース
    ("Mosaic / Galaxy / Merkur", [], ["Mosaic", "Galaxy", "Merkur"]),         # Public Pressure: スラッシュ区切り
    ("N/A", [], []), ("ー", [], []), ("", [], []), ("-", [], []),              # ホップ無し(日本酒酵母ビール・ブレンド)
    ("Sapher", [], ["Saphir"]), ("Simocoe", [], ["Simcoe"]),                  # 綴りミス
    ("Hüll Melon", [], ["Huell Melon"]), ("Hallertau Hersbrucker", [], ["Hersbrucker Spat"]),
    ("Hallertau Tradition", [], ["Hallertauer Tradition"]),
    ("WILLAMETTE, MERKUR, MAGNUM", [], ["Willamette", "Merkur", "Magnum"]),   # 全部大文字
    ("Shinshu Wase", [], ["Shinshu Wase"]),                                   # 日本の品種。チャートに無いので蔵元の記載のまま(KNOWN_UNRESOLVED_HOPS)
    # Faust: ホップ欄に麦芽名、麦芽欄にLiberty(蔵元の入力ミス) -> 同じページの他の欄にあるチャート収録のホップ名を拾う
    ("Munich, Vienna, Pilsner Malt", ["Liberty", ""], ["Liberty"]),
    ("Munich, Vienna, Pilsner Malt", ["Vienna", "Pilsner"], []),              # 麦芽名しか無ければ何も拾わない
    # Blacktide: 「名前(加工品)」「名前(加工品) 名前(加工品)」「閉じ括弧なし」「全角括弧」「名前の無い括弧」
    ("Mosaic(Spectrum), Citra, Citra(Cryo), Chinook, Columbus, Simcoe",
     [], ["Mosaic Spectrum", "Citra", "Citra Cryo", "Chinook", "Columbus", "Simcoe"]),
    ("Motueka(CGX) Galaxy(Terpenes)", [], ["Motueka CGX", "Galaxy Terpene"]),  # カンマ抜け
    ("El Dorado(Incognito", [], ["El Dorado Incognito"]),
    ("Loral\uff08Cryo\uff09, Citra", [], ["Loral Cryo", "Citra"]),
    ("Strata, (Crgx)", [], ["Strata"]), ("(Crgx), Strata", [], ["Strata"]),
    ("Citra(Lupomaax), Galaxy(Luplin)", [], ["Citra Lupomax", "Galaxy"]),     # 蔵元の綴りミス(Lupulinは同じ品種の粉末なので品種名だけ)
    ("Simcoe(Crgx)", [], ["Simcoe CGX"]),
    ("Cryopop(Cryo)", [], ["Cryo Pop"]),
    ("Pink(ID-158)", [], ["ID158"]),                                          # ONE MORE MOMENT。WCBの記載と同じ試験コード
    ("Mt. Hood", [], ["Mt. Hood"]), ("Mt. Hood, Cascade", [], ["Mt. Hood", "Cascade"]),  # 「Mt.」で文を割らない
    ("ADHA218, ADHA1631", [], ["ADHA 218", "ADHA 1631"]),
    ("Bru-1, BRU-1(Lupomax)", [], ["Bru-1", "Bru-1 Lupomax"]),
    # 行替え: 蔵元は長い行を、カンマ無しの行替えで折り返す。前後をつないだ語がチャートの品種名なら名前の折り返し、そうでなければカンマ抜けの別のホップ
    # (2026-12-21、Blacktide 330件の実物。割ると「Kohia」「Sauvin CGX」「Pacific」に化けた)
    ("Mosaic(Cryo), Mosaic(Incognito), Kohia\nNelson, Nelson Sauvin", [], ["Mosaic Cryo", "Mosaic Incognito", "Kohia Nelson", "Nelson Sauvin"]),
    ("Kohia Nelson, Nelson Sauvin, Nelson\nSauvin(CGX), Zumo", [], ["Kohia Nelson", "Nelson Sauvin", "Nelson Sauvin CGX", "Zumo"]),
    ("Amarillo, Amarillo(CGX), Pacific\nSunrise(CGX), Simcoe", [], ["Amarillo", "Amarillo CGX", "Pacific Sunrise CGX", "Simcoe"]),
    ("Citra, Nelson(CGX), Motueka(CGX)\nGalaxy(Terpenes)", [], ["Citra", "Nelson Sauvin CGX", "Motueka CGX", "Galaxy Terpene"]),  # カンマ抜け=別のホップ
    ("Centennial(CGX), Centennial\nAmarillo", [], ["Centennial CGX", "Centennial", "Amarillo"]),
    ("Mosaic(Incognito), Mosaic\nKohia Nelson, Nelson Sauvin", [], ["Mosaic Incognito", "Mosaic", "Kohia Nelson", "Nelson Sauvin"]),  # Mosaic+Kohia Nelsonは1語にしない
    ("Strata, Strata(CGX), Mosaic,\nSabro(Incognito)", [], ["Strata", "Strata CGX", "Mosaic", "Sabro Incognito"]),  # 行末のカンマ=区切り
    ("El dorado, Citra, Citra(Incognito), Mosaic, \nCryopop(Cryo) ", [], ["El Dorado", "Citra", "Citra Incognito", "Mosaic", "Cryo Pop"]),
    ("Mosaic\nKohia Nelson", [], ["Mosaic", "Kohia Nelson"]), ("Citra\nMosaic", [], ["Citra", "Mosaic"]),
    ("Cascade (US), Chinook", [], ["Cascade", "Chinook"]),                    # 加工品でない括弧の注記は捨てる
    # 品種ではない製品名・副原料
    ("Citra, Hopflow", [], ["Citra", "Hopflow"]), ("Hopflow", [], ["Hopflow"]),
    ("Rice", [], []), ("Rice, Sake Kasu, Komekoji, Cedar", [], []), ("Hyuganatsu, Juniper Berries", [], []),
    # gift-2: ホップ欄がRice、SPECIAL段落にホップ(蔵元の入力ミス)
    ("Rice", ["Centennial, Rakau, Kohia Nelson", ""], ["Centennial", "Rakau", "Kohia Nelson"]),
    ("Rice Powder", ["", "Pacifica"], ["Pacifica (NZ Hops)"]),                # albus: MALT段落にPacifica
]
for raw, rescue, want in ROW_CASES:
    check(f"hop row {raw!r} rescue={rescue}", up.hop_row_names(raw, rescue), want)

# 既存のWCBの読み方が、今回の共通化(括弧・副原料の語・Mt.)で変わっていないこと(WCB 38件の本体は test_wcb.py)
for raw, want in (("Cascade, Simcoe & Simcoe CRYO", ["Cascade", "Simcoe", "Simcoe Cryo"]),
                  ("Mosaic, Rakau, Pacifica & Quantum(El Dorado)", ["Mosaic", "Rakau", "Pacifica (NZ Hops)", "El Dorado Quantum"]),
                  ("Pink Boots Blend(HBC638, El Dorado, Ahtanum & Idaho7), ID158 & Mosaic", ["Pink Boots Blend", "ID158", "Mosaic"])):
    check(f"wcb_hops unchanged {raw!r}", up.wcb_hops(raw), want)

# ---- 奈良醸造のスタイル欄 ----
for raw, want in (
        ("BELGIAN WIT", "Belgian Wit"), (Z + Z + "Belgian Wit", "Belgian Wit"),
        ("UNDER REVIEW", ""), ("Under Review", ""),                           # Quo Vadisのワイン酵母ビール: スタイル未定は空
        ("HAZY IPA", "Hazy IPA"), ("MICRO RYE IPA", "Micro Rye IPA"), ("KÖLSCH", "Kölsch"),
        ("AMERICAN-BELGO-STYLE ALE", "American-Belgo-Style Ale"),
        ("SMOKED GRAFF \uff57/ CINNAMON", "Smoked Graff w/ Cinnamon"),        # 全角のw
        ("AMBER LAGER W/HIMALAYAN PEPPER", "Amber Lager w/ Himalayan Pepper"),
        ("BELGIAN WIT w/TACHIBANA", "Belgian Wit w/ Tachibana"),
        ("Belgian Wit w/TACHIBANA", "Belgian Wit w/ Tachibana"),             # 混在の行でも副原料だけ全部大文字なら頭だけ大文字(綴りの割れを避ける)
        ("Belgian Wit w/ Tachibana", "Belgian Wit w/ Tachibana"),
        ("SMaSH IPA", "SMaSH IPA"), ("Sweet porter", "Sweet porter"),         # 混在の行は蔵元の記載のまま
        ("Belgian Tripel with Coffee Beans", "Belgian Tripel with Coffee Beans"),
        ("", ""),
):
    check(f"nara_style {raw!r}", up.nara_style(raw), want)

# ---- 奈良醸造の個別ページ(実物の抜粋) ----
NARA = next(s for s in up.load_sources() if s["source_key"] == "nara")  # 実際の登録(update_sources.json)そのものを使う
check("registry: nara entry", (NARA["type"], NARA["base_url"], NARA["sitemap_path"], NARA["beer_path"], NARA["brewery"]),
      ("nara_list", "https://narabrewing.com", "/wp-sitemap-posts-beer-1.xml", "/beer/", "Nara Brewing"))


def nara(slug_file: str, slug: str):
    return up.parse_nara_page(fixture(f"nara_page_{slug_file}.html"), f"https://narabrewing.com/beer/{slug}", "nara", "Nara Brewing")


r = nara("faust", "faust")
check("faust id/name", (r["id"], r["name"]), ("nara-faust", "FAUST"))
check("faust style/abv", (r["style"], r["abv"]), ("German Ale", "5.5%"))
check("faust hops (HOPS row holds malts; Liberty is in MALTS)", r["hops"], ["Liberty"])
check("faust image = og:image", r["image"], "https://narabrewing.com/wp/wp-content/uploads/2020/02/faustInstagram_th.png")
check("faust published (JSON-LD)", up.parse_wcb_published(fixture("nara_page_faust.html")), "2020-02-27")
check("faust description = tagline + Japanese text", r["description"].startswith("ふくよかな麦芽の風味を楽しめるビール。 本来ドイツでは"), True)
check("faust description drops the English translation", "Märzen is one of" in r["description"], False)
check("faust source/brewery/url", (r["source"], r["brewery"], r["url"]), ("nara", "Nara Brewing", "https://narabrewing.com/beer/faust"))

r = nara("arrival", "arrival")
check("arrival hops (zero-width spaces)", r["hops"], ["Citra", "Mosaic"])
check("arrival style", r["style"], "American IPA")
r = nara("underwater", "underwater")
check("underwater: sake yeast beer, no hops (N/A)", (r["style"], r["abv"], r["hops"]), ("Sake Yeast Beer", "11.5%", []))
r = nara("quo_vadis", "quo-vadis")
check("quo-vadis: UNDER REVIEW -> empty style, hops kept", (r["style"], r["hops"]), ("", ["Hallertau Blanc", "Nelson Sauvin"]))
r = nara("1_2_3", "1-2-3")
check("1-2-3", (r["name"], r["style"], r["abv"], r["hops"]), ("1-2-3", "Czech Dark Lager", "4.5%", ["Saaz", "Merkur"]))
r = nara("public_pressure", "public-pressure")
check("public-pressure hops", r["hops"], ["Mosaic", "Galaxy", "Merkur"])
r = nara("watermelon_head", "watermelon-head")
check("watermelon-head: no og:image -> no image (the twitter:image GIF is 2.7 MB, not used)", r["image"], "")
check("a page that is not a beer page", up.parse_nara_page("<html><body>404</body></html>", "https://narabrewing.com/beer/x", "nara", "Nara Brewing"), None)

# ---- サイトマップ / 収集 / 更新点検 / 総チェック(通信は差し替え) ----
today = date.today()
# 「最近更新された」銘柄の更新日: 直近14日以内(更新点検の対象)で、かつ取り込み日より後(総チェックB2の対象)。いつ実行しても両方を満たす
NEW_MOD = max(today - timedelta(days=3), date.fromisoformat(cc.NARA_IMPORT_DATE) + timedelta(days=1))
SITEMAP = ("<?xml version='1.0'?><urlset>"
           "<url><loc>https://narabrewing.com/beer/faust</loc><lastmod>2020-03-01T00:00:00+00:00</lastmod></url>"
           f"<url><loc>https://narabrewing.com/beer/1-2-3</loc><lastmod>{NEW_MOD}T01:02:03+00:00</lastmod></url>"
           f"<url><loc>https://narabrewing.com/beer/arrival</loc><lastmod>{today - timedelta(days=40)}T01:02:03+00:00</lastmod></url>"
           "<url><loc>https://narabrewing.com/beer/watermelon-head</loc><lastmod>2026-08-01T00:00:00+00:00</lastmod></url>"
           "<url><loc>https://narabrewing.com/beer/hard-seltzer-x</loc><lastmod>2026-08-02T00:00:00+00:00</lastmod></url>"
           "</urlset>")
PAGES = {f"https://narabrewing.com/beer/{slug}": fixture(f"nara_page_{f}.html")
         for slug, f in (("faust", "faust"), ("1-2-3", "1_2_3"), ("arrival", "arrival"), ("watermelon-head", "watermelon_head"))}
# ビール以外(ハードセルツァー)のページ: 実物のページのスタイル欄だけ差し替える
PAGES["https://narabrewing.com/beer/hard-seltzer-x"] = fixture("nara_page_faust.html").replace(
    '<div class="beerstyle">German Ale</div>', '<div class="beerstyle">HARD SELTZER</div>').replace("FAUST", "SELTZER X")
fetched = []


def fake_fetch(url, *a, **k):
    fetched.append(url)
    if url.endswith("/wp-sitemap-posts-beer-1.xml"):
        return SITEMAP
    return PAGES.get(url, "")


_saved = (up.fetch_url, up.fetch_url_retry, up.time.sleep, up.thumbnail_if_exists)
thumb_calls = []
up.fetch_url, up.fetch_url_retry, up.time.sleep = fake_fetch, fake_fetch, lambda s: None
up.thumbnail_if_exists = lambda u, sizes=("150x150",): (thumb_calls.append((u, tuple(sizes))), u + "#thumb")[1]
try:
    entries = up.nara_slug_entries(NARA)
    check("sitemap entries (slug -> lastmod date)", entries["faust"], "2020-03-01")
    check("sitemap lists every beer", sorted(entries), ["1-2-3", "arrival", "faust", "hard-seltzer-x", "watermelon-head"])

    # 通常実行: 未登録だけ読み、addedは今日。ビール以外は登録しない
    fetched.clear()
    recs = up.collect_nara_list(NARA, {"nara-faust"}, backfill=False)
    check("collect: new beers only (known + non-beer skipped)", sorted(r["id"] for r in recs), ["nara-1-2-3", "nara-arrival", "nara-watermelon-head"])
    check("collect: added = today when not backfilling", {r["added"] for r in recs}, {str(today)})
    check("collect: the known beer's page was not read", "https://narabrewing.com/beer/faust" in fetched, False)
    # 画像は縮小版(Naraは300x300を優先し、無ければ150x150)に差し替える。og:imageの無いページは空文字をそのまま渡す(下の thumbnail: empty url で、
    # 実物の関数は空のURLに何もしない(通信しない)ことを確かめている)
    by_id = {r["id"]: r for r in recs}
    check("collect: images go through the thumbnail check (300x300 first, then 150x150)",
          {sz for u, sz in thumb_calls}, {("300x300", "150x150")})
    check("collect: a page with an image gets the thumbnail URL", by_id["nara-1-2-3"]["image"].endswith("#thumb"), True)
    check("collect: a page without og:image is passed on as an empty url", ("", ("300x300", "150x150")) in thumb_calls, True)

    # 初回の一括取り込み: addedは公開日
    recs = up.collect_nara_list(NARA, set(), backfill=True)
    check("backfill: added = publication date", {r["id"]: r["added"] for r in recs}["nara-faust"], "2020-02-27")
    check("backfill: oldest first", [r["added"] for r in recs] == sorted(r["added"] for r in recs), True)
    check("backfill: non-beer still skipped", "nara-hard-seltzer-x" in {r["id"] for r in recs}, False)

    # BACKFILL_ONLY(取りこぼしの補充)はslugで絞れる
    os.environ["BACKFILL_ONLY"] = "arrival"
    try:
        recs = up.collect_nara_list(NARA, set(), backfill=True)
    finally:
        del os.environ["BACKFILL_ONLY"]
    check("BACKFILL_ONLY=<slug>", [r["id"] for r in recs], ["nara-arrival"])

    # 更新点検: サイトマップの更新日が直近14日以内の登録済み銘柄だけ読み直す
    stored = [{"id": "nara-faust"}, {"id": "nara-1-2-3"}, {"id": "nara-arrival"}]
    fetched.clear()
    live = up.refresh_nara_list(NARA, stored)
    check("refresh: only the recently modified registered beer is re-read", [x["id"] for x in live], ["nara-1-2-3"])
    check("refresh: page reads (sitemap + 1 page)", len(fetched), 2)
    check("refresh: live values", (live[0]["style"], live[0]["abv"], live[0]["hops"]), ("Czech Dark Lager", "4.5%", ["Saaz", "Merkur"]))

    # 月次監査/総チェックのA4: 未登録のうち、ビール以外で除外した銘柄は数えない
    missing, note = ac.unregistered_nara_items(NARA, {"nara-faust", "nara-1-2-3"})
    check("A4: unregistered beers (the excluded non-beer is not counted)", sorted(m["id"] for m in missing), ["arrival", "watermelon-head"])
    check("A4 note", "5 beers" in note, True)

    # 総チェックの本体(A4・B2): 登録(または取り込み日)より後にサイトマップの更新日が動いた銘柄を読み直して比べる
    products = [
        {"id": "nara-faust", "source": "nara", "name": "FAUST", "added": "2020-02-27", "style": "German Ale", "abv": "5.5%", "hops": ["Liberty"], "description": "x"},
        {"id": "nara-1-2-3", "source": "nara", "name": "1-2-3", "added": "2026-12-09", "style": "Czech Dark Lager", "abv": "4.5%", "hops": ["Saaz"], "description": "x"},
    ]
    rep = {}
    cc.check_nara(NARA, products, rep, known)
    r2 = rep["nara"]
    check("check_nara: A4", sorted(x["id"] for x in r2["A4"]), ["nara-arrival", "nara-watermelon-head"])
    check("check_nara: only 1-2-3 was modified after the import date", r2["refetched"], 1)
    check("check_nara: B2 finds the hop the site added (Merkur)", [(x["id"], x["changes"].get("hops")) for x in r2["B2"]],
          [("nara-1-2-3", [["Saaz"], ["Saaz", "Merkur"]])])
    attn = cc.attention_items(rep, date(2026, 12, 1))
    check("check_nara: strict check asks for a look at A4", any("A4" in line for line in attn), True)
finally:
    up.fetch_url, up.fetch_url_retry, up.time.sleep, up.thumbnail_if_exists = _saved

# ---- 縮小画像(thumbnail_if_exists): 通信はurlopenの差し替え。HEADだけで確かめ、大きさは指定の順に試し、どれも無ければ原本 ----
from urllib.error import HTTPError  # noqa: E402


class _Resp:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def thumb_with(existing, url, sizes):
    asked = []

    def fake_urlopen(req, timeout=0):
        asked.append((req.get_method(), req.full_url))
        if any(req.full_url.endswith(e) for e in existing):
            return _Resp(200)
        raise HTTPError(req.full_url, 404, "Not Found", None, None)

    saved = (up.urlopen, up.time.sleep)
    up.urlopen, up.time.sleep = fake_urlopen, lambda s: None
    try:
        got = up.thumbnail_if_exists(url, sizes) if sizes else up.thumbnail_if_exists(url)
    finally:
        up.urlopen, up.time.sleep = saved
    return got, asked


U = "https://narabrewing.com/wp/wp-content/uploads/2024/04/deepbreathInstagram_th.png"
got, asked = thumb_with(["deepbreathInstagram_th-150x150.png"], U, None)
check("thumbnail: default is 150x150 when it exists", got, U[:-4] + "-150x150.png")
check("thumbnail: only a HEAD request is made", [m for m, u in asked], ["HEAD"])
got, asked = thumb_with(["-300x300.png", "-150x150.png"], U, ("300x300", "150x150"))
check("thumbnail: the first size that exists wins (one request)", (got, len(asked)), (U[:-4] + "-300x300.png", 1))
got, asked = thumb_with(["-150x150.png"], U, ("300x300", "150x150"))
check("thumbnail: falls back to the next size (two requests, in order)", (got, [u[-12:] for m, u in asked]),
      (U[:-4] + "-150x150.png", ["-300x300.png", "-150x150.png"]))
got, asked = thumb_with([], U, ("300x300", "150x150"))
check("thumbnail: nothing exists -> the original", (got, len(asked)), (U, 2))
got, asked = thumb_with([], "https://narabrewing.com/wp/wp-content/uploads/x.gif", None)
check("thumbnail: not png/jpg/webp (gif) -> untouched, no request", (got, asked), ("https://narabrewing.com/wp/wp-content/uploads/x.gif", []))
got, asked = thumb_with([], "", None)
check("thumbnail: empty url -> untouched, no request", (got, asked), ("", []))
JP = "https://blacktidebrewing.com/wp-content/uploads/2023/11/Web掲載用FT画像.png"
got, asked = thumb_with(["-150x150.png"], JP, None)
check("thumbnail: a Japanese file name is asked percent-encoded, and the stored URL stays readable",
      (got, "%E6%8E%B2" in asked[0][1]), (JP[:-4] + "-150x150.png", True))
S = "https://blacktidebrewing.com/wp-content/uploads/2024/09/DSC_3327-scaled.jpg"  # 2560px超の写真。縮小版は-scaledの付かない名前
got, asked = thumb_with(["DSC_3327-150x150.jpg"], S, None)
check("thumbnail: a -scaled original -> the variant under the name without -scaled, one request",
      (got, len(asked)), (S.replace("-scaled.jpg", "-150x150.jpg"), 1))
got, asked = thumb_with(["DSC_3327-scaled-150x150.jpg"], S, None)
check("thumbnail: ... and the -scaled name is still tried as a fallback", (got, len(asked)), (S.replace(".jpg", "-150x150.jpg"), 2))
got, asked = thumb_with([], S, None)
check("thumbnail: a -scaled original with no variant keeps the original", (got, len(asked)), (S, 2))
check("image_sizes: nara 300x300 then 150x150, blacktide 150x150 only, default 150x150",
      (up.source_image_sizes(NARA), up.source_image_sizes(next(s for s in up.load_sources() if s["source_key"] == "blacktide")),
       up.source_image_sizes({})), (("300x300", "150x150"), ("150x150",), ("150x150",)))

# ---- Blacktide Brewing ----
BT = next(s for s in up.load_sources() if s["source_key"] == "blacktide")
sample = json.loads(fixture("blacktide_rest_sample.json"))
bt_terms = {int(k): v for k, v in sample["terms"].items()}
bt_posts = {p["slug"]: p for p in sample["posts"]}


def bt_page(slug: str) -> str:
    return fixture("blacktide_page_" + slug.replace("-", "_") + ".html")


def bt_record(slug: str):
    return up.blacktide_record(BT, bt_posts[slug], bt_terms, bt_page(slug))


# 範囲(ビール以外): 分類語がHard Tea/Hard Seltzer/Micheladaなら対象外。ただしホップ品種を実際に書いている投稿は札の付け間違い
check("scope: an ordinary style", up.blacktide_scope("Hazy IPA", ["Citra"]), (True, "Hazy IPA"))
check("scope: no style term (14 old posts) is kept, style stays empty", up.blacktide_scope("", ["Cascade"]), (True, ""))
check("scope: Hard Tea without hop varieties (TEA TIME) is out", up.blacktide_scope("Hard Tea", []), (False, "Hard Tea"))
check("scope: Hard Tea with only Hopflow is out", up.blacktide_scope("Hard Tea", ["Hopflow"]), (False, "Hard Tea"))
check("scope: Hard Seltzer is out", up.blacktide_scope("Hard Seltzer", []), (False, "Hard Seltzer"))
check("scope: Michelada (tomato/lime cocktail) is out", up.blacktide_scope("Michelada", ["Hopflow"]), (False, "Michelada"))
check("scope: Hard Tea label but real hops listed = mislabelled beer, kept with an empty style",
      up.blacktide_scope("Hard Tea", ["Mosaic Spectrum", "Citra"]), (True, ""))

r, why = bt_record("miyate-spirit-2")
check("miyate-spirit-2 (name wrapped across a line break)", (r["id"], r["name"], r["style"], r["abv"], r["hops"]),
      ("blacktide-1609", "MIYATE SPIRIT", "IPA", "6.5%", ["Amarillo", "Amarillo CGX", "Pacific Sunrise CGX", "Simcoe"]))
check("miyate-spirit-2 url/image/source", (r["url"], r["image"], r["source"], r["brewery"]),
      ("https://blacktidebrewing.com/beers/miyate-spirit-2/", "https://blacktidebrewing.com/wp-content/uploads/2025/08/Miyate-Spirit_Label.png",
       "blacktide", "Blacktide Brewing"))
check("description = tagline + text, with the line breaks joined", r["description"].startswith("〜 宮手県魂、泡立つ喜び、響く乾杯 〜 一関地ビールフェスティバルのために"), True)
r, why = bt_record("gift-2")
check("gift-2: HOP row is Rice, the hops are in SPECIAL", r["hops"], ["Centennial", "Rakau", "Kohia Nelson"])
r, why = bt_record("albus")
check("albus: HOP row is Rice Powder, the hop is in the MALT row", r["hops"], ["Pacifica (NZ Hops)"])
r, why = bt_record("kuroshio")
check("kuroshio: adjuncts in the HOP row, the hop is in the MALT row", r["hops"], ["Nelson Sauvin CGX"])
r, why = bt_record("kamoshika-cape")
check("kamoshika-cape: hops from SPECIAL; Crystal in the MALT row is a malt, not the hop", r["hops"], ["Chinook", "Citra"])
r, why = bt_record("kesennuma-pride-spectrum")
check("kesennuma-pride-spectrum: Hard Tea label but a beer -> registered with an empty style",
      (r["style"], r["hops"][:2]), ("", ["Mosaic Spectrum", "Citra"]))
r, why = bt_record("tea-time")
check("tea-time: Hard Tea with no hop varieties is not registered", (r, why), (None, "non-beer: Hard Tea"))
r, why = bt_record("little-lychee")
check("little-lychee: Gose whose HOP row is the product name Hopflow", (r["style"], r["hops"]), ("Gose", ["Hopflow"]))
r, why = bt_record("gift-6")
check("gift-6: a line break without a comma between two hops (Mosaic / Kohia Nelson)",
      r["hops"], ["Mosaic Cryo", "Mosaic Incognito", "Mosaic", "Kohia Nelson", "Nelson Sauvin"])
check("gift-6 style/abv", (r["style"], r["abv"]), ("Hazy IPA", "10.5%"))
r, why = bt_record("birthdayweizen")
check("birthdayweizen: no style term -> empty style; Mt. Hood is one name", (r["style"], r["hops"]), ("", ["Mt. Hood"]))
r, why = bt_record("kesennuma-hitotoki")
check("kesennuma-hitotoki", (r["style"], r["hops"]), ("Stout", ["Mt. Hood"]))
check("a page whose layout changed (no content block) is a parse failure, not a registration", up.blacktide_record(BT, bt_posts["gift-2"], bt_terms, "<html>x</html>"), (None, "parse"))
check("a lower-case term (kolsch) is title-cased", up.blacktide_record(BT, {**bt_posts["gift-2"], "style_ids": [999]}, {999: "kolsch"}, bt_page("gift-2"))[0]["style"], "Kolsch")

# ---- REST APIの読み取り・収集・更新点検・総チェック(通信は差し替え) ----
REST_TERMS = json.dumps([{"id": k, "name": v} for k, v in bt_terms.items()])


def rest_json(slugs, orderby="date"):
    rows = [{"id": bt_posts[s]["id"], "slug": s, "link": bt_posts[s]["link"], "title": {"rendered": bt_posts[s]["title"]},
             "date": bt_posts[s]["date"] + "T10:00:00", "modified": bt_posts[s]["modified"] + "T10:00:00", "style": bt_posts[s]["style_ids"]}
            for s in slugs]
    return json.dumps(rows)


def fake_rest(url, *a, **k):
    if "/wp-json/wp/v2/style" in url:
        return REST_TERMS
    if "/wp-json/wp/v2/beers" in url:
        return rest_json(sorted(bt_posts, key=lambda s: bt_posts[s]["date"], reverse=True))
    return ""


def fake_with_headers(url, *a, **k):
    return fake_rest(url), {"X-WP-TotalPages": "1"}


def fake_page(url, *a, **k):
    for s, p in bt_posts.items():
        if p["link"] == url:
            return bt_page(s)
    return ""


_saved = (up.fetch_url, up.fetch_url_retry, up.fetch_url_with_headers, up.thumbnail_if_exists, up.time.sleep)
up.fetch_url, up.fetch_url_retry, up.fetch_url_with_headers = fake_rest, fake_page, fake_with_headers
up.thumbnail_if_exists, up.time.sleep = (lambda u, sizes=("150x150",): u + "#thumb"), (lambda s: None)
try:
    posts = up.blacktide_rest_posts(BT, full=True)
    check("REST list: every post, newest first", [p["slug"] for p in posts] == sorted(bt_posts, key=lambda s: bt_posts[s]["date"], reverse=True), True)
    check("REST list: fields", {k: posts[0][k] for k in ("id", "slug", "link", "title")} | {"style_ids": posts[0]["style_ids"]},
          {"id": bt_posts[posts[0]["slug"]]["id"], "slug": posts[0]["slug"], "link": bt_posts[posts[0]["slug"]]["link"],
           "title": bt_posts[posts[0]["slug"]]["title"], "style_ids": bt_posts[posts[0]["slug"]]["style_ids"]})

    # 収集: 未登録の投稿だけ。ビール以外は登録しない。画像は縮小版に差し替わる。addedは通常=今日、初回の一括取り込み=REST公開日
    recs = up.collect_blacktide_rest(BT, {"blacktide-990"}, backfill=False)
    check("collect: unregistered beers only (gift-2 known, tea-time is not a beer)",
          sorted(r["id"] for r in recs), sorted(f"blacktide-{bt_posts[s]['id']}" for s in bt_posts if s not in ("gift-2", "tea-time")))
    check("collect: added = today when not backfilling", {r["added"] for r in recs}, {str(today)})
    check("collect: images go through the thumbnail check", all(r["image"].endswith("#thumb") for r in recs), True)
    recs = up.collect_blacktide_rest(BT, set(), backfill=True)
    check("backfill: added = the post's REST date", {r["id"]: r["added"] for r in recs}["blacktide-990"], bt_posts["gift-2"]["date"])
    check("backfill: oldest first", [r["added"] for r in recs] == sorted(r["added"] for r in recs), True)
    os.environ["BACKFILL_ONLY"] = "gift-2,1641"  # slugでも投稿IDでも絞れる
    try:
        recs = up.collect_blacktide_rest(BT, set(), backfill=True)
    finally:
        del os.environ["BACKFILL_ONLY"]
    check("BACKFILL_ONLY=<slug,id>", sorted(r["id"] for r in recs), ["blacktide-1641", "blacktide-990"])

    # 更新点検: REST APIのmodifiedが直近14日以内の登録済み投稿だけ読み直す
    recent = {**bt_posts["gift-6"], "modified": str(today)}
    old = {**bt_posts["gift-2"], "modified": "2023-12-20"}

    def fake_rest_mod(url, *a, **k):
        if "/wp-json/wp/v2/style" in url:
            return REST_TERMS
        rows = [{"id": p["id"], "slug": p["slug"], "link": p["link"], "title": {"rendered": p["title"]}, "date": p["date"] + "T10:00:00",
                 "modified": p["modified"] + "T10:00:00", "style": p["style_ids"]} for p in (recent, old)]
        return json.dumps(rows)

    up.fetch_url = fake_rest_mod
    up.fetch_url_with_headers = lambda url, *a, **k: (fake_rest_mod(url), {"X-WP-TotalPages": "1"})
    live = up.refresh_blacktide_rest(BT, [{"id": "blacktide-2096"}, {"id": "blacktide-990"}])
    check("refresh: only the recently modified registered post is re-read", [x["id"] for x in live], ["blacktide-2096"])
    check("refresh: live values", (live[0]["style"], live[0]["abv"], live[0]["hops"][-2:]), ("Hazy IPA", "10.5%", ["Kohia Nelson", "Nelson Sauvin"]))
    up.fetch_url, up.fetch_url_with_headers = fake_rest, fake_with_headers

    # 月次監査/総チェックのA4: 未登録のうち、ビール以外で除外した投稿は数えない
    known_bt = {f"blacktide-{bt_posts[s]['id']}" for s in ("gift-2", "albus")}
    missing, note = ac.unregistered_blacktide_posts(BT, known_bt)
    check("A4: unregistered posts (the Hard Tea post is not counted)",
          sorted(m["id"] for m in missing), sorted(bt_posts[s]["id"] for s in bt_posts if s not in ("gift-2", "albus", "tea-time")))
    check("A4 note", f"{len(bt_posts)} posts" in note, True)

    # 総チェックの本体(A4・B2)
    bt_products = [
        {"id": f"blacktide-{bt_posts['gift-6']['id']}", "source": "blacktide", "name": "HOYA BOYA INFINITY", "added": "2026-12-15", "style": "Hazy IPA",
         "abv": "10.5%", "hops": ["Mosaic Cryo"], "description": "x"},
        {"id": f"blacktide-{bt_posts['gift-2']['id']}", "source": "blacktide", "name": "GIFT", "added": "2023-12-14", "style": "IPA",
         "abv": "6.5%", "hops": ["Centennial", "Rakau", "Kohia Nelson"], "description": "x"},
    ]
    gift6_modified = str(max(today - timedelta(days=3), date.fromisoformat(cc.BLACKTIDE_IMPORT_DATE) + timedelta(days=1)))  # 取り込み日より後
    posts_after = [{**p, "modified": gift6_modified if p["slug"] == "gift-6" else "2023-12-20"} for p in up.blacktide_rest_posts(BT, full=True)]
    up.fetch_url_with_headers = lambda url, *a, **k: (json.dumps(
        [{"id": p["id"], "slug": p["slug"], "link": p["link"], "title": {"rendered": p["title"]}, "date": p["date"] + "T10:00:00",
          "modified": p["modified"] + "T10:00:00", "style": p["style_ids"]} for p in posts_after]), {"X-WP-TotalPages": "1"})
    rep = {}
    cc.check_blacktide(BT, bt_products, rep, known)
    r2 = rep["blacktide"]
    check("check_blacktide: A4", sorted(x["id"] for x in r2["A4"]),
          sorted(f"blacktide-{bt_posts[s]['id']}" for s in bt_posts if s not in ("gift-2", "gift-6", "tea-time")))
    check("check_blacktide: only gift-6 was modified after the import date", r2["refetched"], 1)
    check("check_blacktide: B2 finds the hops the site now lists", [(x["id"], sorted(x["changes"])) for x in r2["B2"]],
          [(f"blacktide-{bt_posts['gift-6']['id']}", ["hops"])])
    attn = cc.attention_items(rep, date(2026, 12, 1))
    check("check_blacktide: strict check asks for a look at A4", any("A4" in line for line in attn), True)
finally:
    up.fetch_url, up.fetch_url_retry, up.fetch_url_with_headers, up.thumbnail_if_exists, up.time.sleep = _saved

check("blacktide registered with a collector, a refresher and a completeness check",
      BT["type"] in up.COLLECTORS and BT["type"] in up.REFRESHERS and BT["type"] in ac.UNREGISTERED_CHECKS, True)

# ---- 行末がCRLFのページ: 本番の fetch_url は行末をそのまま返す(実物のページは奈良222件が全部、Blacktide330件のうち185件がCRLF)。
# このテストの実物の抜粋はgitの設定で行末が変わりうるので、LFにそろえた版とCRLFにした版の結果が同じになることを確かめる。
# (全ページの実解析をテキストモードで読んでいたため、CRLFを試していなかった。2026-12-21に実物のバイト列で全552ページを比べ、差0を確認した)
def lf(s: str) -> str:
    return s.replace("\r\n", "\n")


def crlf(s: str) -> str:
    return lf(s).replace("\n", "\r\n")


for f in sorted(FIX.glob("nara_page_*.html")):
    a = up.parse_nara_page(lf(fixture(f.name)), "https://narabrewing.com/beer/x", "nara", "Nara Brewing")
    b = up.parse_nara_page(crlf(fixture(f.name)), "https://narabrewing.com/beer/x", "nara", "Nara Brewing")
    check(f"CRLF parses like LF: {f.name}", (a is not None, a == b), (True, True))
for slug in sorted(bt_posts):
    a = up.blacktide_record(BT, bt_posts[slug], bt_terms, lf(bt_page(slug)))
    b = up.blacktide_record(BT, bt_posts[slug], bt_terms, crlf(bt_page(slug)))
    check(f"CRLF parses like LF: blacktide {slug}", a == b, True)
check("CRLF: the hard-wrapped hop row still joins (gift-6)", up.blacktide_record(BT, bt_posts["gift-6"], bt_terms, crlf(bt_page("gift-6")))[0]["hops"],
      ["Mosaic Cryo", "Mosaic Incognito", "Mosaic", "Kohia Nelson", "Nelson Sauvin"])
check("CRLF: hop rows", [up.normalize_hop_row("Mosaic(Cryo), Mosaic\r\nKohia Nelson, Nelson\r\nSauvin"),
                         up.hop_row_names("Mosaic(Incognito), Mosaic\r\nKohia Nelson, Nelson Sauvin")],
      [up.normalize_hop_row("Mosaic(Cryo), Mosaic\nKohia Nelson, Nelson\nSauvin"), ["Mosaic Incognito", "Mosaic", "Kohia Nelson", "Nelson Sauvin"]])

# ---- 初回の自動一括取り込み: 登録商品が1件も無い収集先は、通常実行でも過去分の取り込み(backfill=True)として扱う ----
# (update_sources.jsonに足した直後の初回が、最近30件をaddedに今日の日付で入れてNEWバッジを付けるのを防ぐ。main()ごと、データには触れずに検証する)

def run_main_with(existing_products: list, env: dict | None = None) -> list:
    calls = []

    def stub_collector(source, known_ids, backfill):
        calls.append((source["source_key"], backfill))
        return []

    saved = (up.load_sources, up.load_existing_data, up.save_data, up.ROOT, up.COLLECTORS.get("stub_list"))
    with tempfile.TemporaryDirectory() as tmp:  # last_run_summary.json はここに書かれる(実データの要約は上書きしない)
        (Path(tmp) / "data").mkdir()
        up.load_sources = lambda: [{"name": "Stub", "type": "stub_list", "base_url": "https://example.test",
                                    "source_key": "stubsrc", "brewery": "Stub"}]
        up.load_existing_data = lambda: {"last_updated": "2026-12-01", "products": [dict(p) for p in existing_products]}
        up.save_data = lambda data: None
        up.ROOT = Path(tmp)
        up.COLLECTORS["stub_list"] = stub_collector
        os.environ.update(env or {})
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                up.main()
        finally:
            for k in (env or {}):
                os.environ.pop(k, None)
            up.load_sources, up.load_existing_data, up.save_data, up.ROOT = saved[:4]
            if saved[4] is None:
                up.COLLECTORS.pop("stub_list", None)
            else:
                up.COLLECTORS["stub_list"] = saved[4]
    return calls


_other = {"id": "other-1", "source": "other", "name": "x", "hops": [], "url": "https://example.test/x"}
_mine = {"id": "stubsrc-1", "source": "stubsrc", "name": "y", "hops": [], "url": "https://example.test/y"}
check("first run of a new source (no registered products) = full import", run_main_with([_other]), [("stubsrc", True)])
check("a source that already has products runs normally", run_main_with([_other, _mine]), [("stubsrc", False)])
check("BACKFILL_SOURCES still forces a full import", run_main_with([_mine], {"BACKFILL_SOURCES": "stubsrc"}), [("stubsrc", True)])

# ---- 収集先の登録 ----
sources = {s["source_key"]: s for s in up.load_sources()}
check("nara registered with a collector", sources["nara"]["type"] in up.COLLECTORS and sources["nara"]["type"] in up.REFRESHERS, True)
check("nara has a completeness check", sources["nara"]["type"] in ac.UNREGISTERED_CHECKS, True)
check("nara ui", {k: bool(sources["nara"]["ui"].get(k)) for k in ("filter", "badge", "badge_bg", "badge_fg", "link")}, dict.fromkeys(("filter", "badge", "badge_bg", "badge_fg", "link"), True))

if failures:
    print(f"FAILED {len(failures)}")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print("OK: all Nara Brewing / Blacktide Brewing cases passed")
