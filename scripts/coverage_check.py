"""
登録漏れ・更新漏れの総チェック (scripts/coverage_check.py)

実行: python scripts/coverage_check.py [--json 出力先.json]
何も書き換えない(読み取り専用)。各収集元のライブのサイトと data/products.json、公開ページを突き合わせて報告する。
2026-11-16、ユーザー依頼「登録漏れ、更新漏れがないか総チェック」で作成。

A. 登録漏れ
  A1 [Shopify] 収集対象(在庫あり・除外条件に当たらない)なのに未登録の商品 → 次回の週次で入る(今すぐ入れるなら update_products.py)
  A2 [Shopify] 除外条件(vendor/タグ/product_type)で外れている在庫ありの商品 → ビールを誤って除外していないかの目視確認用
  A3 [Shopify] 売り切れだが最近公開された収集対象の商品 → 週次の合間に売り切れた限定品。週次は直近update_products.RECENT_SOLDOUT_DAYS日
     (既定14日)の公開分を売り切れでも登録する。それより古く、一度も登録されなかった分がここに出る
  A4 [公式サイト系] サイトに載っているのに未登録の銘柄(Vertere=全記事、WCB=WP REST APIの全銘柄。2026-11-16に過去分を全件取り込んだので0が正常。
     奈良醸造=サイトマップの全銘柄、Blacktide=REST APIの全投稿。2026-12-21追加。ビール以外で意図して除外したものは数えない)
  A5 [Shopify、scope設定のあるソース=京都醸造] product_typeは対象(Beer)でタグ除外にも当たらないのに、題名の除外語(セット/パック/コース)だけで外れた商品。
     在庫ありか、売り切れも集めるソースのとき。本当にセットなら REVIEWED_TITLE_EXCLUDED にhandleを足し、題名の語が別の語に当たっただけなら
     update_sources.jsonの scope.exclude_title_regex を直す。2026-12-17新設: 「ウェストコースト」の「コース」に当たって、京都醸造の
     「西の酉 ウェストコーストダブルIPA編」が公開(12/8)から9日間、登録されていなかった(A1にもA2にも出ない種類の取りこぼし)
B. 更新漏れ(判定は週次と同じ update_products.refresh_changes。ここに出る=次回の週次が自動で直す、またはreviewは人の確認が要る)
  B1 [Shopify] 登録済み商品のうち、サイトの現在の記載とスタイル・度数・ホップが食い違うもの(商品名・説明文・画像の差は仕様上更新しない)
  B2 [公式サイト系] 登録後にサイト側で更新された銘柄(Vertere=WP記事のmodifiedから再取得して比較、WCB=先頭72銘柄、
     奈良醸造=サイトマップの更新日、Blacktide=REST APIのmodifiedから再取得して比較)
  B3 [Shopify] 現在のサイトに見つからない登録済み商品(ハンドル失効=廃盤または移転)。別ハンドルで再掲載されていないかも照合する
  B4 アロマチャートに無いホップ名
  B5 公開ページ(docs/index.html と GitHub Pages)が products.json と一致しているか。公開反映(Pages)が遅れているだけの可能性があるので、数分待って再確認する
  B6 登録済みなのにビール以外の飲料に見える商品(スタイル/商品名が update_products.NON_BEER_STYLE_RX に当たる)。週次の収集対象判定が
     新しい種類(Hard Tea / RTD cocktail 等)を取りこぼして混入した場合に、翌週のうちに見つける逆方向の点検(2026-12-15新設)
  B7 [参考表示のみ] 直近2週間に登録され、スタイルが「その他のビール」に落ちた商品(style_class.pyに足すか、混入なら除外ルールを足す判断材料)

2026-12-15から、週次更新(weekly-update.yml)の直後に自動で走る(ユーザー提案「取りこぼしがあるなら週1回」)。
更新の直後に走るので「公開が前回更新より後」の遅れ分は出ず、出たものは本物の確認事項になる。

2026-12-17から、更新が毎日になった(ユーザー「更新漏れがなくなるのであればどんどん改善して」)のに合わせて、点検を2種類にした。
  --light  ライブのサイトを取りに行かない軽い点検(B4・B5・B6・B7だけ。登録済みのデータと公開ページを見る)。更新のある毎日の直後に走る。
           ビール以外の混入・チャートに無いホップ名・公開ページの不一致を、翌日のうちに見つける。サイトには1回もアクセスしない
  (既定) 全項目(A1〜A4・B1〜B3も)。ライブのサイトを全件取るので、週1回(火曜の更新の直後)と手動実行だけ
"""
import argparse
import json
import re
import sys
import time
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import audit_catalog as ac  # noqa: E402
import update_products as up  # noqa: E402

ROOT = Path(__file__).parent.parent
DATA_PATH = ROOT / "data" / "products.json"
DOCS_PATH = ROOT / "docs" / "index.html"
LIVE_SITE = "https://hiroyuki-komatsushiro-cyber.github.io/hop-tracker/"
RECENT_DAYS = 45                  # A3: 「最近公開された」とみなす日数
VERTERE_IMPORT_DATE = "2026-10-16"  # Vertereの全件取り込み日。これ以降にサイト側で更新された記事を「登録後の更新」とみなす
NARA_IMPORT_DATE = "2026-12-21"     # 奈良醸造の全件取り込み日(同上。サイトマップの更新日がこれより後の銘柄を読み直す)。取り込み日がずれたら直す
BLACKTIDE_IMPORT_DATE = "2026-12-21"  # Blacktide Brewingの全件取り込み日(同上。REST APIのmodifiedがこれより後の投稿を読み直す)
DETAIL_LIMIT = 12                 # 各項目の詳細表示の上限
# B3で「別ハンドルで再掲載(二重登録の疑い)」と出たが、目で確かめて別の銘柄だったもの(偽陽性)。毎回の失敗通知を避けるため除外する。
# Wormtown Be Juicy Hazy IPAは、候補のBe Wild/Be Smoothが別のビール(2026-11-26確認)。確認したら理由つきで足す
NOT_RELOCATED = {
    "b131-c12003",
    # Firestone Walker「Mind Haze」本体(355ml 6.7%)。同じ語を含むのは別の派生ビール(Brain Melter 8.5%・Cosmic Crusher 9.5%、568ml)と
    # 6本セットだけで、本体の再掲載ではない(2026-12-29にカタログの度数と題名で確認)
    "b047-c12060",
}
# A5で「対象の型なのに題名だけで除外された」と出たが、目で確かめて本当にセット/パックだったもの(商品のhandleで足す。理由をコメントに)。
# 題名の語が別の語に当たっただけなら、ここでなく update_sources.json の scope.exclude_title_regex を直す
REVIEWED_TITLE_EXCLUDED = {
    # 京都醸造の限定ミックス(Bottle 330ml 6 Pack、複数銘柄の詰め合わせ。product_typeはBeerでタグ無し)。商品本文とバリエーションで確認(2026-12-17)
    "gentei-mix-25-bottle",  # 福始セット(クラフトビールオンラインフェス限定)
    "gentei-mix-19-bottle",  # 壱・弐セット(同じビールのドライホップ量違い2種x3本)
    "gentei-mix-18-bottle",  # 古今往来セット(ドイツスタイル2種x3本)
    "gentei-mix-15-bottle",  # 夏休みセット(3種の詰め合わせ)
}
# B6で「ビール以外の飲料に見える」と出たが、目で確かめてビール(またはサイダー/ミード)だったもの(偽陽性)。確認したら理由つきで足す
REVIEWED_NOT_NONBEER = set()
# B7(参考表示)に出たが、目で見て「その他のビール」のままにすると決めたもの。毎日の確認で同じ商品を何度も判断し直さないための印
# (id -> 理由)。新しいスタイル表記は style_class.py に足すのが先で、ここは「合う細分類が無い」と判断したものだけ
REVIEWED_OTHER_BEER = {
    "b060-c16104": "Smog City Winter Ale(8%、季節のスパイス系)。季節の限定ビールは強さも作りも幅広く、合う細分類が無い(2026-12-17判断)",
    # Firestone Walkerの周年ブレンド(説明文: ワインメーカーと複数の銘柄を毎年ブレンドした限定品。style="Barrel-aged Ale")。
    # 単一のスタイルではないので合う細分類が無い(2026-12-21判断)
    "b047-b12126": "Firestone Walker Anniversary Ale XXVIII(12.7%、樽熟成ビールの周年ブレンド)",
    "b047-b12111": "Firestone Walker Anniversary Ale XXVII(12.5%、樽熟成ビールの周年ブレンド)",
    "b047-b12107": "Firestone Walker Anniversary Ale XXVI(11%、樽熟成ビールの周年ブレンド)",
    "set-50-dec-02": "Firestone Walker 26th/27th/28th Anniversary 2024 Trio Pack(上の3本のセット。style欄はブルワリー名。2026-12-22判断)",
}
PAGES_RETRIES = 8                # B5: 公開ページ(GitHub Pages)が更新直後で古いままのとき、再確認する回数
PAGES_WAIT_SECONDS = 30           #     と、その間隔(最大 約4分。週次の直後に走るので、Pagesのデプロイ完了を待つ)
RECENT_ADDED_DAYS = 14            # B7: 「直近に登録された」とみなす日数


def parse_date(s: str):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except (ValueError, AttributeError):
        return None


def pending(stored: dict, live: dict, live_desc_hops, known: set):
    """週次の更新点検(update_products.refresh_changes)が、この登録済み商品に対して行うことを返す。変更も確認事項も無ければNone。
    判定を週次と同じ関数に任せるので、ここと週次で食い違わない(判定を2か所に書かない)"""
    changes, review = up.refresh_changes(stored, live, live_desc_hops, known)
    if not changes and not review:
        return None
    return {"id": stored["id"], "name": stored["name"][:50],
            "changes": {k: [o, n] for k, (o, n) in changes.items()}, "review": review}


def check_shopify(source: dict, products: list, report: dict, last_updated: date, known: set):
    key, base_url = source["source_key"], source["base_url"]
    catalog = up.fetch_catalog(base_url)
    if not catalog:
        # 2026-11-25: この端末のIPがCloudflareのボット確認(HTTP 403 challenge / 429)で止まり、Antenna/Southboundが取れなかった。
        # 突破しない(UA偽装・ブラウザ自動化・Cookie流用はしない)。GitHub Actionsの週次実行(data/last_run_summary.json)で代替する
        raise RuntimeError(f"{key}: live catalog is empty (HTTP 403/429 = bot protection, or the site is down). "
                           f"Do not bypass it; use the scheduled CI run's data/last_run_summary.json (gh run list) instead")
    stored = [p for p in products if p["source"] == key]
    by_handle = {}
    for rec in stored:
        for k in {up.handle_from_url(rec.get("url", "")) or rec["id"], rec["id"]}:
            by_handle.setdefault(k, []).append(rec)
    live_handles = {p["handle"] for p in catalog}

    by_listing: dict = {}
    for rec in stored:
        by_listing.setdefault(up.listing_key(rec), []).append(rec)
    r = {"live_total": len(catalog), "registered": len(stored), "A1": [], "A2": Counter(), "A2_titles": {}, "A3": [],
         "A5": [], "B1": [], "B3": [], "parse_errors": [], "duplicate_listings": 0}
    # フィードの中身(登録対象かを問わない全体): 売り切れ商品がどれだけ長くフィードに残っているか。
    # 「在庫が無くなるとWEB表示が消える」商品でも、フィード(裏)には残っているかの確認用(2026-11-26、ユーザーの指摘)
    today = date.today()
    sold = [p for p in catalog if not up.in_stock(p)]
    ages = Counter()
    for p in sold:
        d = parse_date(p.get("published_at", ""))
        n = (today - d).days if d else 99999
        ages["30日以内" if n <= 30 else "31〜90日" if n <= 90 else "91〜365日" if n <= 365 else "1年超"] += 1
    r["feed"] = {"in_stock": len(catalog) - len(sold), "sold_out": len(sold), "sold_out_by_age": dict(ages)}
    cutoff = date.today() - timedelta(days=RECENT_DAYS)
    for p in catalog:
        handle = p["handle"]
        instock = up.in_stock(p)
        ok, reason = up.shopify_scope(p, key)
        if not ok:
            if instock:
                r["A2"][reason] += 1
                r["A2_titles"].setdefault(reason, []).append(p["title"][:60])
            if reason == up.TITLE_EXCLUDE_REASON and (instock or up.include_sold_out(key)) and handle not in REVIEWED_TITLE_EXCLUDED:
                # 対象の型(Beer等)で、除外タグも無いのに、題名の除外語だけで外れた商品(在庫あり、または売り切れも集めるソース)。
                # 本当にセットか、題名の語が別の語に当たっただけ(例: 「ウェストコースト」の「コース」。2026-12-17、京都醸造の
                # 西の酉が12/8から未登録だった)かを見る
                r["A5"].append({"handle": handle, "title": p["title"][:70], "type": p.get("product_type"),
                                "published": (p.get("published_at") or "")[:10], "in_stock": instock})
            continue
        try:
            rec = up.parse_shopify_product(p, source)
        except Exception as e:  # 解析できない商品があると、週次はそのソース全体が失敗する。ここで見つけておく
            r["parse_errors"].append({"handle": handle, "error": f"{type(e).__name__}: {e}"})
            continue
        matches = [x for x in by_handle.get(handle, []) if up.same_product(x, rec)]
        pub = parse_date(p.get("published_at", ""))
        if not matches:
            item = {"handle": handle, "title": p["title"][:70], "published": str(pub) if pub else None,
                    "vendor": p.get("vendor"), "type": p.get("product_type"), "in_stock": instock}
            if instock or up.include_sold_out(key):  # 売り切れも登録対象の収集元(小売店・京都醸造)
                if (not instock and source.get("kind") == "retailer" and not up.recently_published(p)
                        and any(up.same_release(rec, x) for x in by_listing.get(up.listing_key(rec), []))):
                    r["duplicate_listings"] += 1  # 同じ銘柄の缶サイズ違い・再掲載(取り込みでも1件にまとめる)
                    continue
                item["after_last_run"] = bool(pub and pub >= last_updated)  # 同じ日の公開は、週次の後か前か分からないので「次の週次が入れる」側に倒す
                r["A1"].append(item)
            elif pub and pub >= cutoff:
                r["A3"].append(item)
        else:
            row = pending(matches[0], rec, up.hops_from_description(up.body_full_text(p.get("body_html", "")), known), known)
            if row:
                r["B1"].append(row)
    registered_handles = {up.handle_from_url(x.get("url", "")) or x["id"] for x in stored} | {x["id"] for x in stored}
    known_ids = {x["id"] for x in products}
    for rec in stored:
        h = up.handle_from_url(rec.get("url", "")) or rec["id"]
        if h not in live_handles and rec["id"] not in live_handles:
            # 別ハンドルで同じ銘柄が再掲載されていれば、廃盤ではなく移転(週次が新商品として二重登録する一歩手前)
            moved = [x for x in ac.find_relocation_candidates(rec, catalog, known_ids) if x["handle"] not in registered_handles]
            if rec["id"] in NOT_RELOCATED:
                moved = []
            r["B3"].append({"id": rec["id"], "name": rec["name"][:50], "relocated_to": [x["handle"] for x in moved[:3]]})
            if moved:
                r.setdefault("_catalog_hits", {})[rec["id"]] = moved[:3]  # 表示用(新しいハンドルのタイトル)
    report[key] = r


def check_vertere(source: dict, products: list, report: dict, known: set):
    key, base = source["source_key"], source["base_url"]
    stored = {p["id"]: p for p in products if p["source"] == key}
    posts, page = [], 1
    while True:
        url = (f"{base}/wp-json/wp/v2/{source['post_type']}?per_page=100&page={page}"
               f"&_fields=id,link,title,date,modified")
        raw, headers = up.fetch_url_with_headers(url)
        time.sleep(up.REQUEST_DELAY)
        if not raw:
            break
        batch = json.loads(raw)
        posts.extend(batch)
        total_pages = int(headers.get("X-WP-TotalPages", "1") or 1) if headers else 1
        if page >= total_pages or not batch:
            break
        page += 1
    if not posts:
        raise RuntimeError(f"{key}: REST list returned no posts")
    r = {"live_total": len(posts), "registered": len(stored), "A4": [], "B2": [], "refetched": 0}
    for post in posts:
        pid = f"{key}-{post['id']}"
        rec = stored.get(pid)
        if rec is None:
            r["A4"].append({"id": pid, "title": post["title"]["rendered"][:60], "date": post["date"][:10]})
            continue
        registered_at = max(rec.get("added", ""), VERTERE_IMPORT_DATE)
        if post["modified"][:10] > registered_at:
            r["refetched"] += 1
            page_html = up.fetch_url(post["link"])
            time.sleep(up.REQUEST_DELAY)
            live = up.parse_vertere_page(page_html, {"id": post["id"], "link": post["link"]}, key, source["brewery"]) if page_html else None
            if live is None:
                r["B2"].append({"id": pid, "name": rec["name"][:40], "changes": {}, "review": ["could not parse the live page"],
                                "modified": post["modified"][:10]})
                continue
            row = pending(rec, live, up.hops_from_description(live.get("description", ""), known), known)
            if row:
                row["modified"] = post["modified"][:10]
                r["B2"].append(row)
    report[key] = r


def check_wcb(source: dict, products: list, report: dict, known: set):
    key = source["source_key"]
    stored = {p["id"]: p for p in products if p["source"] == key}
    # A4(登録漏れ)は、全銘柄(WP REST API=6リクエスト。GitHubのIPからは403なのでアーカイブのHTML全ページで代替)と照合する
    dates = up.wcb_all_slugs(source)
    if not dates:
        raise RuntimeError(f"{key}: no beers listed by the REST API or the archive pages")
    items = up.wcb_list_items(source, archive=True, max_archive_pages=ac.WCB_AUDIT_ARCHIVE_PAGES)
    if not items:
        raise RuntimeError(f"{key}: list/archive returned no beers")
    r = {"live_total": len(dates), "live_window": len(items), "registered": len(stored), "A4": [], "B2": []}
    for slug, published in sorted(dates.items(), key=lambda kv: kv[1], reverse=True):
        if f"{key}-{slug}" not in stored:
            r["A4"].append({"id": f"{key}-{slug}", "title": f"{slug} ({published})" if published else slug, "date": published})
    for it in items:  # B2(更新漏れ)は先頭の窓(約半年分)の値を比べる
        rec = stored.get(f"{key}-{it['slug']}")
        if rec is None:
            continue
        live = {"abv": it["abv"], "style": it["style"], "name": it["name"], "hops": up.wcb_hops(it["hops_raw"])}
        row = pending(rec, live, None, known)  # 一覧には説明文が無いので、ホップは追記だけが対象(週次のrefresh_wcb_listと同じ)
        if row:
            r["B2"].append(row)
    report[key] = r


def check_nara(source: dict, products: list, report: dict, known: set):
    """奈良醸造。A4=サイトマップの全銘柄と照合(ビール以外で除外した銘柄は外す。nara_unregistered)。
    B2=サイトマップの更新日が登録(または取り込み日)より後の銘柄の個別ページを読み直して比べる(Vertereと同じ考え方)"""
    key = source["source_key"]
    stored = {p["id"]: p for p in products if p["source"] == key}
    entries, missing = up.nara_unregistered(source, set(stored))
    r = {"live_total": len(entries), "registered": len(stored), "A4": [], "B2": [], "refetched": 0}
    for m in missing:
        r["A4"].append({"id": f"{key}-{m['slug']}", "title": m["slug"], "date": m["modified"]})
    for slug, modified in sorted(entries.items(), key=lambda kv: kv[1], reverse=True):
        rec = stored.get(f"{key}-{slug}")
        if rec is None or not modified or modified <= max(rec.get("added", ""), NARA_IMPORT_DATE):
            continue
        r["refetched"] += 1
        url = up.nara_page_url(source, slug)
        page = up.fetch_url_retry(url)
        time.sleep(up.REQUEST_DELAY)
        live = up.parse_nara_page(page, url, key, source["brewery"]) if page else None
        if live is None:
            r["B2"].append({"id": rec["id"], "name": rec["name"][:40], "changes": {}, "review": ["could not parse the live page"],
                            "modified": modified})
            continue
        row = pending(rec, live, up.hops_from_description(live.get("description", ""), known), known)
        if row:
            row["modified"] = modified
            r["B2"].append(row)
    report[key] = r


def check_blacktide(source: dict, products: list, report: dict, known: set):
    """Blacktide Brewing。A4=REST APIの全投稿と照合(ビール以外で除外した投稿は外す。blacktide_unregistered)。
    B2=REST APIのmodifiedが登録(または取り込み日)より後の投稿の個別ページを読み直して比べる"""
    key = source["source_key"]
    stored = {p["id"]: p for p in products if p["source"] == key}
    posts = up.blacktide_rest_posts(source, full=True)
    posts, missing = up.blacktide_unregistered(source, set(stored), posts)
    r = {"live_total": len(posts), "registered": len(stored), "A4": [], "B2": [], "refetched": 0}
    for m in missing:
        r["A4"].append({"id": f"{key}-{m['id']}", "title": f"{m['slug']} ({m['date']})", "date": m["date"]})
    terms = None
    for post in sorted(posts, key=lambda p: p["modified"], reverse=True):
        rec = stored.get(f"{key}-{post['id']}")
        if rec is None or not post["modified"] or post["modified"] <= max(rec.get("added", ""), BLACKTIDE_IMPORT_DATE):
            continue
        r["refetched"] += 1
        terms = terms or up.blacktide_style_terms(source)
        page = up.fetch_url_retry(post["link"])
        time.sleep(up.REQUEST_DELAY)
        live, why = up.blacktide_record(source, post, terms, page) if page else (None, "page not readable")
        if live is None:
            r["B2"].append({"id": rec["id"], "name": rec["name"][:40], "changes": {},
                            "review": [f"could not read the live page ({why})"], "modified": post["modified"]})
            continue
        row = pending(rec, live, up.hops_from_description(live.get("description", ""), known), known)
        if row:
            row["modified"] = post["modified"]
            r["B2"].append(row)
    report[key] = r


def check_chart(products: list, report: dict):
    known = up.known_hop_names()
    unk = {}
    for p in products:
        for h in p.get("hops", []):
            if h not in known and h not in ac.KNOWN_UNRESOLVED_HOPS:
                unk.setdefault(h, []).append(p["id"])
    report["B4"] = {h: ids[:5] for h, ids in sorted(unk.items())}


def check_contamination(products: list, report: dict):
    """B6: 登録済みなのにビール以外の飲料に見える商品。判定の語は週次の収集対象判定と同じ update_products.NON_BEER_STYLE_RX
    (2か所に同じ判定を書かない)。登録時には通ったものが、後から除外ルールが増えて対象外になった場合もここで拾う"""
    hits = []
    for p in products:
        if p["id"] in REVIEWED_NOT_NONBEER:
            continue
        text = " | ".join(x for x in (p.get("style"), p.get("name")) if x)
        m = up.NON_BEER_STYLE_RX.search(text)
        if m:
            hits.append({"id": p["id"], "name": p["name"][:50], "brewery": p.get("brewery"), "style": p.get("style"),
                         "matched": m.group(0), "added": p.get("added")})
    report["B6"] = hits


def check_recent_unclassified(products: list, report: dict):
    """B7(参考表示のみ): 直近RECENT_ADDED_DAYS日に登録され、スタイルが「その他のビール」に落ちた商品。
    style_class.py の RULES に足せる認識できるスタイルか、混入(ビール以外)かを見る材料。失敗にはしない"""
    import style_class as sc
    since = str(date.today() - timedelta(days=RECENT_ADDED_DAYS))
    report["B7"] = [{"id": p["id"], "name": p["name"][:50], "style": p.get("style"), "added": p.get("added")}
                    for p in products
                    if (p.get("added") or "") >= since and p["id"] not in REVIEWED_OTHER_BEER
                    and sc.classify_style(p.get("style", ""), p.get("name", ""))[1] == sc.FALLBACK]


def embedded_products(html: str):
    m = re.search(r"var products = (\[.*?\]);</script>", html, re.S)
    return json.loads(m.group(1)) if m else None


def page_matches(data: dict, loader) -> dict:
    """公開ページ(のHTML)に埋め込まれた商品一覧が products.json と一致するか"""
    try:
        html = loader()
        emb = embedded_products(html)
        if emb is None:
            return {"error": "could not find the embedded product data"}
        ids_data = [p["id"] for p in data["products"]]
        ids_emb = [p["id"] for p in emb]
        hops_diff = sum(1 for a, b in zip(data["products"], emb) if a["id"] == b["id"] and a.get("hops") != b.get("hops"))
        m = re.search(r"最終更新:\s*([\d-]+)", html)
        return {"count": len(emb), "ids_equal": ids_emb == ids_data, "hops_differ": hops_diff,
                "last_updated_text": m.group(1) if m else None}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def page_ok(b: dict) -> bool:
    return "error" not in b and bool(b.get("ids_equal")) and not b.get("hops_differ")


def check_pages(data: dict, report: dict):
    r = {"data_last_updated": data.get("last_updated"), "data_count": len(data["products"])}
    r["docs_file"] = page_matches(data, lambda: DOCS_PATH.read_text(encoding="utf-8"))

    def fetch_live():
        req = urllib.request.Request(LIVE_SITE, headers={"User-Agent": "Mozilla/5.0 (coverage check)"})
        return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

    r["github_pages"] = page_matches(data, fetch_live)
    # 週次の更新(コミット)の直後はGitHub Pagesのデプロイが終わるまで古いページが返る。リポジトリ側のdocs/index.htmlが
    # products.jsonと一致しているときだけ(=待てば揃うはず)、数分待って再確認する。リポジトリ側が食い違うなら待たずに失敗として出す
    for attempt in range(PAGES_RETRIES):
        if page_ok(r["github_pages"]) or not page_ok(r["docs_file"]):
            break
        print(f"[B5] GitHub Pages is not yet in sync with the repository (attempt {attempt + 1}/{PAGES_RETRIES}); "
              f"waiting {PAGES_WAIT_SECONDS}s for the deployment", flush=True)
        time.sleep(PAGES_WAIT_SECONDS)
        r["github_pages"] = page_matches(data, fetch_live)
    report["B5"] = r


def fmt_pending(x: dict) -> str:
    parts = [f"{k}: {o} -> {n}" for k, (o, n) in x["changes"].items()] + [f"要確認: {why}" for why in x["review"]]
    return f"{x['id']} {x['name']}: " + " / ".join(parts)


def show(title: str, rows: list, fmt):
    print(f"\n{title}: {len(rows)}")
    for row in rows[:DETAIL_LIMIT]:
        print("   " + fmt(row))
    if len(rows) > DETAIL_LIMIT:
        print(f"   ... and {len(rows) - DETAIL_LIMIT} more")


def attention_items(report: dict, last_updated: date) -> list[str]:
    """人が見るべきもの(--strict のとき、1つでもあれば終了コード1=GitHubの失敗通知メール)。
    直前の週次より後に公開された未登録(A1・A4)は、次の週次が入れるだけなので数えない(週次の直後に走らせれば普通は0)。"""
    out = []
    last = str(last_updated)
    for key, r in report.items():
        if not isinstance(r, dict):
            continue
        if "A1" in r:  # Shopify系
            real = [x for x in r["A1"] if not x.get("after_last_run")]
            if real:
                out.append(f"{key}: A1 登録漏れ(公開が前回更新より前) {len(real)}件 例: {real[0]['title'][:40]}")
            if r["A3"]:
                out.append(f"{key}: A3 売り切れで最近公開された未登録 {len(r['A3'])}件")
            if r.get("A5"):
                out.append(f"{key}: A5 対象の型で在庫ありなのに題名の除外語だけで外れた商品(セットでなければ誤除外) {len(r['A5'])}件 例: {r['A5'][0]['title'][:40]}")
            if r["B1"]:
                out.append(f"{key}: B1 サイトの記載と食い違う登録済み {len(r['B1'])}件 例: {r['B1'][0]['id']}")
            moved = [x for x in r["B3"] if x["relocated_to"]]
            if moved:
                out.append(f"{key}: B3 別ハンドルで再掲載(二重登録の疑い) {len(moved)}件 例: {moved[0]['id']}")
            if r["parse_errors"]:
                out.append(f"{key}: 解析できない商品 {len(r['parse_errors'])}件")
        elif "A4" in r:  # 公式サイト系
            real = [x for x in r["A4"] if not (x.get("date") and x["date"] >= last)]
            if real:
                out.append(f"{key}: A4 サイトにあるのに未登録 {len(real)}件 例: {real[0]['id']}")
            # 記事の修正日が前回の週次更新以降のものは、次の週次(Vertereは直近14日に修正された記事を読み直す)が自分で直す。
            # 2026-12-09の実例: Ambraxが週次の4時間後に修正されて、翌日の総チェックに出た(遅れ分であって取りこぼしではない)
            real = [x for x in r["B2"] if not ((x.get("modified") or "") >= last)]
            if real:
                out.append(f"{key}: B2 登録後にサイトで変わった銘柄(修正が前回更新より前) {len(real)}件 例: {real[0]['id']}")
    if report.get("B4"):
        out.append(f"B4 アロマチャートに無いホップ名 {sorted(report['B4'])[:5]}")
    if report.get("B6"):
        b6 = report["B6"]
        out.append(f"B6 ビール以外の飲料に見える登録済み商品(混入の疑い) {len(b6)}件 例: {b6[0]['id']} {b6[0]['name'][:30]} ({b6[0]['style']})")
    for label, b in (report.get("B5") or {}).items():
        if isinstance(b, dict) and label in ("docs_file", "github_pages"):
            if "error" in b or not b.get("ids_equal") or b.get("hops_differ"):
                out.append(f"B5 公開ページ({label})がproducts.jsonと一致しない: {b}")
    for key, why in (report.get("errors") or {}).items():
        out.append(f"点検できなかった収集元 {key}: {why[:120]}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="結果をJSONで書き出す先")
    ap.add_argument("--strict", action="store_true", help="人が見るべきものが1つでもあれば終了コード1(GitHub上の定期実行用)")
    ap.add_argument("--light", action="store_true",
                    help="ライブのサイトを取りに行かない軽い点検(B4・B5・B6・B7だけ)。毎日の更新の直後用。サイトへのアクセスは公開ページ1件だけ")
    args = ap.parse_args()
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    products = data["products"]
    last_updated = parse_date(data.get("last_updated", "")) or date.today()
    report = {"date": str(date.today()), "last_updated": str(last_updated), "mode": "light" if args.light else "full"}
    errors = {}
    known = up.known_hop_names()
    for source in ([] if args.light else up.load_sources()):  # 軽い点検は収集元のサイトを取りに行かない
        key, stype = source["source_key"], source.get("type", "shopify")
        print(f"[{key}] checking ({stype}) ...")
        try:
            if stype == "shopify":
                check_shopify(source, products, report, last_updated, known)
            elif stype == "wp_brewlog":
                check_vertere(source, products, report, known)
            elif stype == "wcb_list":
                check_wcb(source, products, report, known)
            elif stype == "nara_list":
                check_nara(source, products, report, known)
            elif stype == "blacktide_rest":
                check_blacktide(source, products, report, known)
            else:
                errors[key] = f"no coverage check for type {stype!r}"
        except Exception as e:
            errors[key] = f"{type(e).__name__}: {e}"
    check_chart(products, report)
    check_contamination(products, report)
    check_recent_unclassified(products, report)
    check_pages(data, report)
    report["errors"] = errors

    print("\n" + "=" * 70 + f"\n登録漏れ・更新漏れの総チェック{'(軽い点検: ライブのサイトとの突き合わせはしない)' if args.light else ''} "
          f"{date.today()}  (products.json最終更新: {last_updated}, {len(products)}件)")
    for key, r in report.items():
        if not isinstance(r, dict) or "live_total" not in r and "live_window" not in r:
            continue
        if "A1" in r:  # Shopify
            feed = r["feed"]
            print(f"\n----- {key}: ライブ{r['live_total']}件 / 登録{r['registered']}件 -----")
            print(f"   フィードの中身: 在庫あり{feed['in_stock']}件 / 売り切れ{feed['sold_out']}件(公開からの日数別 {feed['sold_out_by_age']})"
                  f" … 売り切れ商品もフィード(裏)には残っている")
            show("A1 収集対象なのに未登録", r["A1"],
                 lambda x: f"{'[公開が前回更新の後]' if x['after_last_run'] else '[前回更新より前に公開]'} {x['published']} {x['title']} ({x['vendor']})")
            if r.get("duplicate_listings"):
                print(f"   (同じ銘柄の缶サイズ違い・再掲載として登録しない売り切れ品: {r['duplicate_listings']}件)")
            print(f"\nA2 除外条件で外れている在庫あり商品: {sum(r['A2'].values())}件  内訳: {dict(r['A2'])}")
            for reason, titles in r["A2_titles"].items():
                print(f"   [{reason}] " + " / ".join(titles[:4]) + (" ..." if len(titles) > 4 else ""))
            show(f"A3 売り切れだが最近{RECENT_DAYS}日に公開された未登録商品", r["A3"],
                 lambda x: f"{x['published']} {x['title']} ({x['vendor']})")
            show("A5 対象の型で在庫ありなのに題名の除外語だけで外れた商品(本当にセットなら REVIEWED_TITLE_EXCLUDED に足す。題名の語の誤反応なら scope.exclude_title_regex を直す)",
                 r["A5"], lambda x: f"{x['published']} {x['title']} (type={x['type']}, handle={x['handle']})")
            show("B1 サイトの現在の記載と食い違う登録済み商品(次回の週次が直す/要確認)", r["B1"], fmt_pending)
            moved = [x for x in r["B3"] if x["relocated_to"]]
            show("B3 現在のサイトに見つからない登録済み商品(ハンドル失効=廃盤または移転)", r["B3"],
                 lambda x: f"{x['id']} {x['name']}" + (f"  -> 別ハンドルで再掲載? {x['relocated_to']}" if x["relocated_to"] else ""))
            print(f"   (うち別ハンドルで再掲載されている=二重登録の疑い: {len(moved)}件)")
            for x in moved:  # 一覧(先頭12件)に入らなくても、二重登録の疑いは必ず全件出す
                live_titles = {c["handle"]: c.get("title", "") for c in r.get("_catalog_hits", {}).get(x["id"], [])}
                print(f"   !! 二重登録の疑い: {x['id']} {x['name']} -> {[(h, live_titles.get(h, '')[:50]) for h in x['relocated_to']]}")
            if r["parse_errors"]:
                show("!! 解析できなかった商品(週次の失敗原因になる)", r["parse_errors"], lambda x: f"{x['handle']}: {x['error']}")
        else:  # 公式サイト系
            total = r.get("live_total") or r.get("live_window")
            window = f"(うち値の比較は先頭{r['live_window']}件の窓)" if "live_total" in r and "live_window" in r else \
                ("(先頭の窓)" if "live_window" in r else "")
            print(f"\n----- {key}: サイト{total}件{window} / 登録{r['registered']}件 -----")
            show("A4 サイトにあるのに未登録", r["A4"], lambda x: f"{x['id']} {x['title']}")
            show("B2 登録後にサイト側で変わった銘柄(次回の週次が直す/要確認)", r["B2"],
                 lambda x: ("[修正が前回更新の後=次の週次が直す] " if (x.get("modified") or "") >= str(last_updated) else "") + fmt_pending(x))
            if "refetched" in r:
                print(f"   (サイト側で更新された記事を再取得して比較: {r['refetched']}件)")
    print(f"\nB4 アロマチャートに無いホップ名: {len(report['B4'])}  {report['B4']}")
    show("B6 ビール以外の飲料に見える登録済み商品(混入の疑い。ビールだと確認できたら REVIEWED_NOT_NONBEER に足す)", report["B6"],
         lambda x: f"{x['id']} {x['brewery']} {x['name']} (style={x['style']}, matched={x['matched']!r}, added={x['added']})")
    show(f"B7 [参考] 直近{RECENT_ADDED_DAYS}日に登録され、スタイルが『その他のビール』に落ちた商品", report["B7"],
         lambda x: f"{x['id']} {x['name']} (style={x['style']!r}, added={x['added']})")
    print(f"B5 公開ページ: {json.dumps(report['B5'], ensure_ascii=False)}")
    if errors:
        print(f"\n!! 点検できなかった収集元: {errors}")
    problems = attention_items(report, last_updated)
    report["attention"] = problems  # 手元で続きの作業をする側(--jsonを読む)が、何が要確認だったかをそのまま使えるように
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"\n(詳細JSON: {args.json})")
    print("\nRESULT: " + ("OK(人が見るべきものは無し)" if not problems else f"ATTENTION {len(problems)}件"))
    for line in problems:
        print("  - " + line)
    if args.strict and problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
