import json
import sys
from collections import Counter
from html import escape as html_escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import style_class  # noqa: E402  スタイルの細分類・度数帯(画面の絞り込み用)

DATA_PATH       = Path(__file__).parent.parent / "data" / "products.json"
SOURCES_PATH    = Path(__file__).parent / "update_sources.json"
YCH_SPECS_PATH  = Path(__file__).parent.parent / "data" / "ych_specs.json"
OUTPUT_PATH     = Path(__file__).parent.parent / "docs" / "index.html"
SCRIPTS_DIR     = Path(__file__).parent
HOPS_TAB_JS     = (SCRIPTS_DIR / "hops_tab.js").read_text(encoding="utf-8")
PRODUCTS_TAB_JS = (SCRIPTS_DIR / "products_tab.js").read_text(encoding="utf-8")

# 収集先の絞り込み欄の名前。小売店(Antenna等)だけでなくブルワリー公式サイト(京都醸造等)も入るので「ショップ／ブランド」。
# 欄の見出しと先頭の選択肢(全ショップ／ブランド)の両方がここから作られる(文言の二重管理をしない)
SHOP_LABEL = "ショップ／ブランド"

CSS = """
*{box-sizing:border-box;margin:0;padding:0;}
html,body{height:100%;overflow:hidden;}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;background:#f7f6f2;color:#2c2c2a;display:flex;flex-direction:column;}
.tab-nav{display:flex;background:#2c2c2a;flex-shrink:0;z-index:200;}
.tab-nav button{flex:1;padding:13px 4px;font-size:13px;font-weight:600;border:none;background:transparent;color:#888;cursor:pointer;border-bottom:3px solid transparent;}
.tab-nav button.active{color:#fff;border-bottom-color:#639922;}
.panels{flex:1;overflow:hidden;position:relative;}
.tab-panel{position:absolute;inset:0;overflow-y:auto;display:none;padding:12px;}
.tab-panel.active{display:block;}
@media(min-width:700px){.tab-panel{max-width:720px;left:50%;transform:translateX(-50%);right:auto;width:720px;}}
h2{font-size:16px;font-weight:700;margin-bottom:8px;}
.note{font-size:11px;color:#888780;margin-top:12px;line-height:1.6;padding-bottom:20px;}

/* TAB1 RADAR */
.progress{font-size:12px;color:#5f5e5a;margin-bottom:6px;}
.pbar{height:5px;background:#e0ddd4;border-radius:3px;overflow:hidden;margin-top:3px;}
.pbar-fill{height:100%;background:#639922;}
.srch-row{display:flex;gap:6px;margin-bottom:6px;}
.srch-row input{flex:1;padding:8px 10px;font-size:14px;border:1px solid #ccc;border-radius:8px;}
.srch-row button{padding:8px 12px;font-size:13px;border:1px solid #ccc;border-radius:8px;background:#fff;cursor:pointer;white-space:nowrap;}
#alpha-tabs{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px;}
.alpha-tab{padding:5px 8px;font-size:12px;font-weight:600;border:1px solid #ddd;border-radius:6px;background:#fff;cursor:pointer;color:#555;min-width:28px;text-align:center;}
.alpha-tab.active{background:#2c2c2a;color:#fff;border-color:#2c2c2a;}
#hop-buttons{display:grid;grid-template-columns:repeat(2,1fr);gap:5px;max-height:180px;overflow-y:auto;padding:5px;border:1px solid #e0ddd4;border-radius:8px;background:#fff;margin-bottom:10px;}
@media(min-width:420px){#hop-buttons{grid-template-columns:repeat(3,1fr);}}
@media(min-width:700px){#hop-buttons{grid-template-columns:repeat(4,1fr);}}
#hop-buttons button{font-size:11px;line-height:1.3;padding:7px 4px;border:1px solid #ccc;border-radius:7px;background:#fff;cursor:pointer;text-align:center;min-height:36px;display:flex;align-items:center;justify-content:center;word-break:break-word;}
#hop-buttons button.active{font-weight:700;}
.chart-wrap{position:relative;width:100%;height:290px;background:#fff;border-radius:8px;padding:6px;}
@media(min-width:700px){.chart-wrap{height:380px;}}
#legend{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px;font-size:11px;color:#5f5e5a;}
#legend span{display:flex;align-items:center;gap:3px;}
.sw{width:9px;height:9px;border-radius:2px;display:inline-block;flex-shrink:0;}
.hop-desc-box{background:#f7f6f2;border:1px solid #e0ddd4;border-radius:8px;padding:8px;margin-top:8px;display:none;display:flex;flex-direction:column;gap:6px;}
.hop-desc-item{background:#fff;border-radius:6px;padding:8px 10px;border-left:3px solid #639922;}
.hop-desc-name{font-size:12px;font-weight:700;color:#2c2c2a;margin-bottom:2px;}
.hop-desc-text{font-size:11px;color:#5f5e5a;line-height:1.6;}
.hop-chem{margin-top:8px;padding-top:6px;border-top:1px dashed #e0ddd4;}
.hop-chem-head{font-size:10px;font-weight:700;color:#888780;margin-bottom:3px;}
.hop-chem-sum{font-size:11px;color:#2c2c2a;line-height:1.7;}
.hop-chem-sum b{color:#5f5e5a;font-weight:600;margin-right:3px;}
.hop-chem-sum small{font-size:10px;color:#888780;}
.hop-chem details{margin-top:4px;}
.hop-chem summary{font-size:11px;color:#639922;cursor:pointer;}
.oil-row{display:flex;align-items:center;gap:6px;font-size:10px;margin-top:4px;}
.oil-row .k{width:84px;flex-shrink:0;color:#5f5e5a;}
.oil-row .bar{position:relative;flex:1;height:7px;background:#eceae3;border-radius:4px;overflow:hidden;}
.oil-row .bar i{position:absolute;top:0;bottom:0;background:#639922;border-radius:4px;min-width:3px;}
.oil-row .v{width:72px;text-align:right;color:#2c2c2a;flex-shrink:0;}
.hop-chem-link{display:inline-block;margin-top:6px;font-size:11px;color:#1a4a7a;text-decoration:none;}
.hop-chem-link:hover{text-decoration:underline;}
.back-to-products-btn{width:100%;padding:9px;font-size:13px;font-weight:600;background:#f0f0ee;color:#2c2c2a;border:1px solid #ddd;border-radius:8px;cursor:pointer;margin-bottom:8px;display:flex;align-items:center;justify-content:center;gap:4px;}
.back-to-products-btn:active{background:#e5e3de;}

/* TAB2 PRODUCTS */
.t2-filters{display:flex;flex-direction:column;gap:8px;margin-bottom:8px;}
.t2-filters input[type=search]{width:100%;padding:9px 10px;font-size:14px;border:1px solid #ccc;border-radius:8px;}
.fgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px;}
.fgrid.ss{grid-template-columns:minmax(0,1fr) minmax(0,1.35fr);}  /* 並び順(短い)とショップ／ブランド(長い)を、長さに合わせて分ける */
.fsel{display:flex;flex-direction:column;gap:2px;min-width:0;}
.fsel.wide{grid-column:1/-1;}
.fsel>span,.flabel{font-size:10px;font-weight:700;color:#888780;letter-spacing:.04em;}
.fsel select{width:100%;min-width:0;padding:8px 6px;font-size:13px;border:1px solid #ccc;border-radius:8px;background:#fff;}
.flabel{margin-bottom:3px;}
.chips{display:flex;flex-wrap:wrap;gap:5px;}
.chip{font-size:11.5px;padding:4px 8px;border:1px solid #d6d3c9;border-radius:16px;background:#fff;color:#444;cursor:pointer;white-space:nowrap;}
.fmore summary{font-size:12px;color:#5f5e5a;cursor:pointer;padding:2px 0;}
.fmore select{width:100%;margin-top:6px;padding:8px 6px;font-size:13px;border:1px solid #ccc;border-radius:8px;background:#fff;}
.chip.active{background:#2c2c2a;color:#fff;border-color:#2c2c2a;}
.count-row{display:flex;justify-content:space-between;align-items:center;min-height:24px;}
#prod-count{font-size:11px;color:#888;}
#fclear{display:none;font-size:11px;padding:3px 10px;border:1px solid #ccc;border-radius:12px;background:#fff;color:#555;cursor:pointer;}
.updated-line{font-size:11px;color:#aaa;margin-bottom:6px;}
#prod-list{display:flex;flex-direction:column;gap:0;border-radius:10px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.07);}
#prod-more{display:none;width:100%;flex-shrink:0;margin-top:8px;padding:12px;font-size:13px;border:1px solid #d6d3c9;border-radius:10px;background:#fff;color:#444;cursor:pointer;}

/* 商品行 */
.prod-row{display:flex;align-items:center;gap:8px;padding:10px 12px;background:#fff;border-bottom:1px solid #f0ede6;cursor:pointer;-webkit-tap-highlight-color:transparent;}
.prod-row-img{width:52px;height:52px;border-radius:8px;object-fit:cover;flex-shrink:0;background:#f5f3ee;}
.prod-row-img-placeholder{width:52px;height:52px;border-radius:8px;background:#f0ede6;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:20px;}
.m-img{width:100%;max-width:200px;height:200px;object-fit:cover;border-radius:12px;margin:0 auto 16px;display:block;}
.m-img-wrap{text-align:center;}
.prod-row:last-child{border-bottom:none;}
.prod-row:active{background:#f0ede6;}

/* 左: 商品名・メーカー・バッジ */
.prod-row-left{flex:1;min-width:0;}
.prod-row-name{font-size:13px;font-weight:600;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.prod-row-brewery{font-size:11px;color:#639922;font-weight:500;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.prod-row-sub{font-size:10px;color:#aaa;margin-top:3px;display:flex;gap:5px;align-items:center;}
.sbadge{display:inline-block;font-size:10px;padding:1px 6px;border-radius:6px;background:#e3eef8;color:#1a4a7a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;max-width:100%;}
.new-badge{display:inline-block;font-size:10px;padding:1px 6px;border-radius:6px;background:#E24B4A;color:#fff;white-space:nowrap;}
.abv-text{color:#5f5e5a;font-weight:600;flex-shrink:0;}
.m-subcat{font-size:11px;color:#888780;margin-top:3px;}

/* 右: ホップ名 + 矢印 */
.prod-row-right{display:flex;flex-direction:column;align-items:flex-end;gap:4px;flex-shrink:0;max-width:38%;min-width:80px;}
.prod-hop-list{font-size:10px;color:#639922;font-weight:500;text-align:right;line-height:1.5;word-break:break-word;}
.prod-hop-none{font-size:11px;color:#ddd;text-align:right;}
.prod-row-arrow{color:#ddd;font-size:16px;line-height:1;align-self:center;}

/* MODAL */
.modal-overlay{display:none;position:fixed;inset:0;z-index:500;background:rgba(0,0,0,.5);align-items:flex-end;justify-content:center;}
.modal-overlay.open{display:flex;}
.modal-box{background:#fff;border-radius:20px 20px 0 0;width:100%;max-width:600px;max-height:88vh;overflow-y:auto;padding:16px 16px 40px;animation:su .2s ease;}
@keyframes su{from{transform:translateY(50px);opacity:0;}to{transform:translateY(0);opacity:1;}}
.modal-handle{width:36px;height:4px;background:#ddd;border-radius:2px;margin:0 auto 14px;}
.m-title{font-size:16px;font-weight:700;line-height:1.3;margin-bottom:3px;}
.m-brewery{font-size:13px;color:#639922;font-weight:600;margin-bottom:14px;}
.m-sec{margin-bottom:14px;}
.m-lbl{font-size:10px;font-weight:700;color:#aaa;text-transform:uppercase;letter-spacing:.07em;margin-bottom:5px;}
.m-val{font-size:14px;}
.m-hops{display:flex;flex-wrap:wrap;gap:6px;}
.m-hop{font-size:13px;padding:5px 12px;border-radius:20px;background:#e8f3d6;color:#3a6010;border:1px solid #c5dc9a;cursor:pointer;}
.m-hop:active{background:#d1eaa8;}
.m-nohop{font-size:13px;color:#bbb;}
.m-desc{font-size:13px;color:#4a4a48;line-height:1.65;}
.m-actions{display:flex;gap:8px;margin-top:18px;flex-direction:column;}
.m-btn-chart{padding:13px;font-size:14px;font-weight:700;background:#639922;color:#fff;border:none;border-radius:10px;cursor:pointer;}
.m-btn-chart:active{background:#4e7a1a;}
.m-btn-link{padding:13px;font-size:14px;font-weight:600;background:#f0f0ee;color:#2c2c2a;border:none;border-radius:10px;cursor:pointer;text-decoration:none;display:block;text-align:center;}
.m-btn-close{padding:13px;font-size:14px;background:#fff;color:#555;border:1px solid #ddd;border-radius:10px;cursor:pointer;margin-top:4px;width:100%;display:flex;align-items:center;justify-content:center;gap:6px;}
.shop-badge{display:inline-block;font-size:10px;padding:1px 6px;border-radius:6px;background:#f3e8ff;color:#6b21a8;white-space:nowrap;margin-left:4px;}
/*SHOP_CSS*/

/* PC(幅960px以上): 左右2カラム。左=選ぶ側(ホップ名・検索と絞り込み)、右=見る側(チャート・製品一覧)。
   左右は別々にスクロールする。これより狭い画面(スマホ・タブレット縦)では、ここの指定が一切効かず従来どおり縦に積む */
@media(min-width:960px){
  .tab-panel{left:0;right:0;margin:0 auto;transform:none;width:100%;max-width:1240px;}
  #t1.active,#t2.active{display:flex;flex-direction:column;overflow:hidden;}
  #t1 h2,#t2 h2,.updated-line{flex:none;}
  .t1-body,.t2-body{flex:1;min-height:0;display:grid;grid-template-columns:380px minmax(0,1fr);grid-template-rows:minmax(0,1fr);gap:16px;}
  .t1-side,.t1-main,.t2-side,.t2-main{min-width:0;min-height:0;overflow-y:auto;}
  .t1-side{display:flex;flex-direction:column;}
  #hop-buttons{flex:0 1 auto;min-height:150px;max-height:none;grid-template-columns:repeat(3,1fr);align-content:start;margin-bottom:0;}
  .chart-wrap{height:clamp(420px,64vh,680px);}
}
@media(hover:hover){.prod-row:hover{background:#f7f5ee;}.prod-row:active{background:#f0ede6;}}
"""

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ホップ アロマ比較 / 製品ホップ成分表</title>
<style>{css}</style>
</head>
<body>

<div class="tab-nav">
  <button class="active" onclick="switchTab('t1',this)">&#x1F37A; ホップ アロマ比較</button>
  <button onclick="switchTab('t2',this)">&#x1F4CB; 製品ホップ成分表</button>
</div>

<div class="panels">

<div id="t1" class="tab-panel active">
  <h2>ホップ アロマ特性 比較チャート（全<span id="hop-total-count">-</span>品種）</h2>
  <div class="t1-body">
    <div class="t1-side">
      <div class="progress">収録品種: <span id="hop-progress-count">-</span>/<span id="hop-total-count2">-</span> <div class="pbar"><div class="pbar-fill" style="width:100%"></div></div></div>
      <div class="srch-row">
        <input type="text" id="srch" placeholder="品種名で検索...">
        <button id="clrBtn" type="button">クリア</button>
      </div>
      <div id="alpha-tabs"></div>
      <div id="hop-buttons"></div>
    </div>
    <div class="t1-main">
      <div class="chart-wrap"><canvas id="hopChart"></canvas></div>
      <div id="legend"></div>
      <div class="hop-desc-box" id="hop-desc-box" style="display:none;"></div>
      <p class="note">※ 頭文字タブで絞り込み、★は選択中の品種一覧。複数選択でレーダーチャートに重ねて比較できます。各アロマ軸は0〜5の強度の目安(BeerMaverick等のテイスティングノートに基づく)。<br>※ 「成分」欄のα酸・β酸・総オイル・精油組成は、Yakima Chief Hops社が公開している典型値（複数年の収穫データに基づく範囲）です。実際のロット・収穫年によって変動します。リンク先に同社の官能評価（13分類のレーダーチャート）があります。成分データのない品種は、同社が扱っていない品種や他社製の加工品です。</p>
    </div>
  </div>
</div>

<div id="t2" class="tab-panel">
  <h2>製品別ホップ成分表 — {shop_names}</h2>
  <div class="updated-line">最終更新: {last_updated}</div>
  <div class="t2-body">
    <div class="t2-side">
      <div class="t2-filters">
        <input type="search" id="psrch" placeholder="製品名・ブリュワリー・ホップ・スタイルで検索...">
        <div class="fgrid">
          <label class="fsel wide"><span>スタイル</span>
            <select id="sfil"><option value="">全スタイル</option></select>
          </label>
        </div>
        <div class="abv-row">
          <div class="flabel">アルコール度数（タップで絞り込み、もう一度タップで解除）</div>
          <div class="chips" id="abv-chips"></div>
        </div>
        <div class="fgrid ss">
          <label class="fsel"><span>並び順</span>
            <select id="sortsel">
              <option value="std">標準（登録順）</option>
              <option value="new">新着順</option>
              <option value="abv_desc">度数が高い順</option>
              <option value="abv_asc">度数が低い順</option>
              <option value="name">名前順（A→Z）</option>
            </select>
          </label>
          <label class="fsel"><span>{shop_label}</span>
            <select id="shopfil">
              <option value="">全{shop_label}</option>
{shop_options}
            </select>
          </label>
        </div>
        <details class="fmore" id="fmore">
          <summary id="fmore-sum">ブルワリーで絞り込む</summary>
          <select id="bfil"><option value="">全ブルワリー</option></select>
        </details>
        <div class="count-row"><div id="prod-count"></div><button type="button" id="fclear">条件をクリア</button></div>
      </div>
    </div>
    <div class="t2-main">
      <div id="prod-list"></div>
      <button type="button" id="prod-more"></button>
      <p class="note">※ 商品をタップすると成分表が表示されます。スタイルは各社の表記ゆれを36種類に分類し直したもので、選択肢の数字は「ほかの条件を満たす商品数」です。一度登録した商品はサイトから消えても削除しません。直近7日以内の新商品にはNEWバッジが付きます。{shop_note}</p>
    </div>
  </div>
</div>

</div>

<div class="modal-overlay" id="modal" onclick="closeModal(event)">
  <div class="modal-box" id="mbox">
    <div class="modal-handle"></div>
    <div class="m-img-wrap" id="m-img-wrap"></div>
    <div class="m-title" id="m-title"></div>
    <div class="m-brewery" id="m-brewery"></div>
    <div class="m-sec"><div class="m-lbl">スタイル</div><div class="m-val" id="m-style"></div></div>
    <div class="m-sec"><div class="m-lbl">アルコール度数</div><div class="m-val" id="m-abv"></div></div>
    <div class="m-sec" id="m-desc-sec"><div class="m-lbl">商品説明</div><div class="m-desc" id="m-desc"></div></div>
    <div class="m-sec"><div class="m-lbl">使用ホップ</div><div id="m-hops"></div></div>
    <div class="m-actions" id="m-actions"></div>
    <button class="m-btn-close" onclick="document.getElementById('modal').classList.remove('open')">&#8592; 商品一覧に戻る</button>
  </div>
</div>

<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js"></script>
<script>
function switchTab(id,btn){{
  document.querySelectorAll('.tab-panel').forEach(function(p){{p.classList.remove('active');}});
  document.querySelectorAll('.tab-nav button').forEach(function(b){{b.classList.remove('active');}});
  document.getElementById(id).classList.add('active');
  btn.classList.add('active');
  if(id==='t1' && typeof chart !== 'undefined') chart.resize();
}}
</script>
<script>var hopYCH = {hop_ych_json};</script>
<script>var SHOPS = {shops_json};</script>
<script>var TREE = {tree_json};</script>
<script>{hops_tab_js}</script>
<script>var products = {products_json};</script>
<script>{products_tab_js}</script>
</body>
</html>
"""

def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 成分データ(Yakima Chief公開の典型値)。無ければ空オブジェクト(成分欄は非表示になるだけ)
    hop_ych = {}
    if YCH_SPECS_PATH.exists():
        hop_ych = json.loads(YCH_SPECS_PATH.read_text(encoding="utf-8")).get("specs", {})

    # 収集先(update_sources.json)から、絞り込み・バッジ・リンク文言・見出し・注記を自動生成する。
    # 収集先を足すとき、この画面のコードを触る必要は無い
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))["sources"]
    shops = {s["source_key"]: {k: v for k, v in s.get("ui", {}).items() if k in ("badge", "link")} for s in sources}
    shop_options = "\n".join(
        f'      <option value="{s["source_key"]}">{html_escape(s.get("ui", {}).get("filter", s["name"]))}</option>'
        for s in sources)
    shop_css = "\n".join(
        f".shop-badge.{s['source_key']}{{background:{s['ui']['badge_bg']};color:{s['ui']['badge_fg']};}}"
        for s in sources if s.get("ui", {}).get("badge") and s["ui"].get("badge_bg"))
    retailers = "・".join(s["name"] for s in sources if s.get("kind", "retailer") == "retailer")
    breweries = "・".join(s["name"] for s in sources if s.get("kind") == "brewery")
    shop_note = (f"{retailers}は取扱いのあった商品（売り切れ・終売を含みます）、" if retailers else "") + \
                (f"{breweries}はブルワリー公式サイトに掲載された銘柄（過去の醸造分を含む場合があります）で、" if breweries else "") + \
                "いま買えるかどうかは反映していません。"

    # 画面の絞り込み用に、スタイルの細分類(ss/sg)・度数(av)・度数帯(ab)をビルド時に付ける。
    # products.json には書かない(ルールを直せば全商品に反映されるように、派生値は毎回作り直す)
    products = [{**p, **style_class.derive(p)} for p in data["products"]]
    unclassified = Counter(p["style"] for p in products if p["ss"] == style_class.FALLBACK)
    if unclassified:
        print(f"[note] {sum(unclassified.values())} product(s) fell back to 'その他のビール' "
              f"(add rules to scripts/style_class.py if these are a recognisable style): "
              f"{dict(unclassified.most_common(10))}")

    html = HTML_TEMPLATE.format(
        css             = CSS.replace("/*SHOP_CSS*/", shop_css),
        shop_names      = " / ".join(s["name"] for s in sources),
        shop_options    = shop_options,
        shop_label      = SHOP_LABEL,
        shop_note       = shop_note,
        shops_json      = json.dumps(shops, ensure_ascii=False, separators=(",", ":")),
        tree_json       = json.dumps(style_class.tree_for_js(), ensure_ascii=False, separators=(",", ":")),
        last_updated    = data.get("last_updated", "-"),
        hop_ych_json    = json.dumps(hop_ych, ensure_ascii=False, separators=(",", ":")),
        hops_tab_js     = HOPS_TAB_JS,
        products_json   = json.dumps(products, ensure_ascii=False),
        products_tab_js = PRODUCTS_TAB_JS,
    )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Built {OUTPUT_PATH} with {len(data['products'])} products.")

if __name__ == "__main__":
    main()
