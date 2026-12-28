# ホップ アロマ比較 / 製品ホップ成分表 - 移行ガイド

## 含まれるファイル一覧

```
hop-automation/
├── data/
│   └── products.json          # 全商品データ（1746件、2026-12-17時点。画像・説明文・ホップ・ABV）
├── docs/
│   └── index.html             # 公開用Webページ（GitHub Pages用）
├── scripts/
│   ├── build_html.py          # products.json → index.html を生成するビルドスクリプト（収集元の表示はupdate_sources.jsonから生成）
│   ├── hops_tab.js            # ホップアロマチャート（245品種・説明文付き）
│   ├── products_tab.js        # 製品成分表タブ（スタイル/度数/並び順の絞り込み・モーダル・戻る機能）
│   ├── style_class.py         # スタイルの細分類(36種)と度数帯。画面の絞り込み用（test_style_class.pyでテスト）
│   ├── hop_text.py            # 説明文からのホップ抽出（test_hop_text.pyでテスト）
│   ├── update_products.py     # 全収集元の自動巡回スクリプト（新商品の追加+登録済み商品の更新。収集先ごとの収集関数はCOLLECTORS/REFRESHERS。test_refresh.pyでテスト）
│   ├── coverage_check.py      # 登録漏れ・更新漏れの総チェック（読み取り専用。GitHub上のcoverage-check.ymlで実行する。--lightは収集元のサイトに触れない軽い点検）
│   ├── recent_additions.py    # 直近N日に登録された商品を、gitの履歴から旗つきで一覧する（読み取り専用。手元の確認タスク用。test_recent_additions.pyでテスト）
│   ├── test_coverage_light.py # 軽い点検のテスト（収集元を取りに行く関数が呼ばれたら失敗にする。ネットワークに出ない）
│   ├── test_past_sold_out.py  # 過去の売り切れ品の取り込み(同じ銘柄のまとめ方・公開日での登録・グッズ除外)のテスト（ネットワークに出ない）
│   ├── probe_shopify.py       # 新しいShopify系の収集先の下見（GitHub上のprobe-shopify.ymlで実行。products.jsonを1回だけ取って構造を要約）
│   ├── test_wcb.py            # West Coast Brewingの「w/」行(ホップ欄)の解析のテスト（wcb_hops）
│   ├── test_kyoto.py          # 京都醸造の解析のテスト（scripts/fixtures/の実物の抜粋を使う）
│   ├── test_nara_blacktide.py # 奈良醸造・Blacktide Brewingの解析・収集・点検のテスト（実物の抜粋はscripts/fixtures/。ネットワークに出ない）
│   ├── probe_urls.py          # Shopify以外の新しい収集先の下見（GitHub上のprobe-urls.ymlで実行。指定URLを1.5秒間隔で取り、本文を成果物に保存）
│   ├── update_sources.json    # 巡回対象サイトの一覧（ここに1件足すと毎日自動巡回される）
│   └── hops_aroma_data.js     # ホップアロマデータ（旧バージョン・参考用）
├── .github/workflows/
│   ├── weekly-update.yml      # 毎日12:43(JST)自動実行ワークフロー+直後の総チェック(2026-12-17から毎日。ファイル名は参照が多いのでweeklyのまま)
│   ├── monthly-audit.yml      # 毎月1日の監査
│   ├── coverage-check.yml     # 総チェック(更新の直後に呼ばれる: 火曜=full、他の日=light。手動も可。人が見るべきものがあると失敗=通知メール)
│   ├── probe-shopify.yml      # 新しいShopify系の収集先の下見(手動)
│   └── probe-urls.yml         # Shopify以外の新しい収集先の下見(手動。指定URLをGitHubのIPから取る)
├── requirements.txt           # Python依存パッケージ
└── README.md                  # 元のセットアップガイド

```

## GitHub Pagesでの公開手順

1. GitHubで新しいリポジトリを作成（例: `hop-tracker`）
2. このフォルダの中身を全てアップロード
3. Settings → Pages → Branch: main / Folder: /docs → Save
4. 数分後に `https://<ユーザー名>.github.io/hop-tracker/` で公開される

## 自動更新のセットアップ

1. （任意）https://console.anthropic.com でAPIキーを発行し、GitHubリポジトリの Settings → Secrets → Actions に `ANTHROPIC_API_KEY` を登録。未設定でも収集本体は問題なく動作する(説明文からの追加ホップ抽出機能のみ使われない)
2. Actions タブ → `Hop Product Update (daily, all sources)`（毎日12:43 JST。実際の開始はGitHub混雑で数時間遅れることがある）/ `Monthly Full Catalog Audit`（毎月1日12:23 JST）→ Run workflow で動作確認

## 手動でHTMLを再ビルドする方法

```bash
pip install anthropic --break-system-packages
cd hop-automation
python3 scripts/build_html.py
# docs/index.html が更新される
```

## 巡回対象サイト

**巡回対象は `scripts/update_sources.json` の `sources` に載っている全サイト**で、更新ワークフロー(`weekly-update.yml`。毎日)が
全てを順に巡回する。収集先を足すときはこのファイルに1件足すだけで、毎日の定期巡回・月次監査・画面の絞り込み/バッジ/注記に
自動で反映される(手順は下の「新しい収集先の追加チェックリスト」)。1つの収集先が失敗しても他の収集先の更新は止まらず、
失敗は `data/last_run_summary.json` の `source_errors` に記録され、ワークフローは最後に失敗扱いになる(GitHubの通知メールで気づける)。
`last_run_summary.json` の `sources` に、収集元ごとの結果(ok/error・追加件数)が毎回残る。

Shopify系(Antenna America / Southbound)は、各サイトが公開しているShopify標準の `products.json` フィード
(`{base_url}/products.json?limit=250&page=N`)を全ページ巡回する(2026-09〜。コレクションページのHTMLスクレイピングは
誤検出が多く廃止済み)。ブルワリー公式サイト系(Vertere / West Coast Brewing)は `type` ごとの収集関数(`COLLECTORS`)で取る。

- **Antenna America**: https://www.antenna-america.com
- **Southbound**: https://southbound.jp
- **Vertere（バテレ、奥多摩のブルワリー公式サイト）**: https://verterebrew.com/brewery-beer/ （2026-10-16追加）。
  WordPressの「brewlog」記事が1銘柄=1記事(約300件)で、個別ページにStyle / Alc / Malt / **Hop** / Yeastが載る
  (ブルワリー自身の公開情報なのでホップが高い確率で取れる)。一覧はWP REST API(`/wp-json/wp/v2/brewlog`)、
  詳細は個別ページのHTMLを解析する(`update_products.py`の`collect_wp_brewlog`/`parse_vertere_page`)。
  通常の週次実行は最新30件を見て、**未登録の記事の個別ページだけ**取得する(小規模な醸造所のサイトなので負荷を最小に)。
  初回の全件取り込みは環境変数 `BACKFILL_SOURCES=vertere`(旧名 `VERTERE_BACKFILL=1` も有効。このとき`added`は記事の公開日にして、
  取り込み直後に全件へNEWバッジが付くのを避ける)。
  idは `vertere-<記事ID>`、`source`は `vertere`。**在庫の概念が無い**ため、サイトに載っている銘柄は過去の醸造分も含めて全て対象
  (他の2サイトのように「販売中のみ」ではない)。月次監査(`audit_catalog.py`)はShopify由来のレコードだけをライブ照合し、
  Vertereは「サイトにあって未登録の記事」を全記事のID一覧と照合する
- **West Coast Brewing（静岡のブルワリー公式サイト）**: https://www.westcoastbrewing.jp/ourbeers/ （2026-10-16追加）。
  `/ourbeers/` の一覧(新しい順に最新12銘柄。`/beer/` アーカイブの1ページ目と同じ内容)から、名前・「スタイル / ABV」・画像・
  **「w/ …」の行(=ホップ。ユーザー指定)** を取り、未登録の銘柄だけ個別ページ(`/beer/<slug>/`)の日本語説明文を取得する
  (`collect_wcb_list`/`parse_wcb_list`)。idは `westcoast-<slug>`、`source`は `westcoast`。
  **「w/」の行の解析は `wcb_hops`(`test_wcb.py`でテスト)**。過去分の行には、副原料(果実・香辛料・乳糖・ナッツ・コーヒー等)、
  「Dry Hopped with …」の文(それより前は副原料の列挙)、供給元・ロットの修飾(Freestyle/EG/Crosby/YCH、PM19・YM23・KM09・25QL・X51X、
  Pikimai=NZの農場名、Diesel、Bliss、Lupulin)、加工品の表記ゆれ(CRYO/Hyper Boost/語順違いのQuantum)、全角記号(＆・ｗ/・「・」)が混ざる。
  ホップ名の判定は**アロマチャートの名前が先**で、チャートに無く副原料の語(`WCB_ADJUNCT_RE`)に当たるものだけを捨てる(Lemon Drop等の実在ホップを捨てないため)。
  どちらでもない名前はそのまま残り、週次の`hops_needing_aroma_review`に出る(新しい副原料が出たら`HOP_NAME_FIXES`の空文字か`WCB_ADJUNCT_RE`に足す)。
  「w/」行が空の銘柄(Seabreeze等)は、説明文に品種名があれば補い(「説明文からのホップ抽出」)、無ければホップ空のまま(推測で埋めない)。
  **WCB固有の落とし穴(2026-11-16に調べて確定)**: ①`Kohia Nelson`はFreestyle Hops社の「ボタニカル・ブレンド」(ホップ+乾燥パッションフルーツ、配合は年で変わる)で、
  Nelson Sauvinとは別物なのでチャートに別項目で追加した。②`Anchovy`は副原料ではなく実在のホップ(Segal Ranch育成の実験品種24B-05)。
  ③`Clean Fusion`はホップではなく製法(発酵後に酵母を除いてドライホップ)。④`Denali`は現在のSultana(Hopsteiner 06277の旧商品名)、`TRI2304CR`はCryo Pop(Yakima Chiefの試験ブレンド名)。
  ⑤`Nelson Sauvin Bliss`はFreestyleが早摘み・遅摘みのNelson Sauvinを組み合わせた製品、`Pikimai`は農場名なので、いずれも元の品種に寄せる。
  出典が見つからず、書かれたとおりに保存している名前(The Bruce / Tropical Fusion / Maui Nelson Kief / NZ04 / HBC 1019 / ADHA 1631 / Jackson Pink / Special X / Super Sauvin / ID158 / 7270 / USDA074 / Mi Copper)は
  `audit_catalog.KNOWN_UNRESOLVED_HOPS`に入れて月次監査に毎回出ないようにしてある(出典が見つかったら外してチャートへ)。
  **一覧の「w/」行と個別ページ本文で食い違う例**: Campfire Storiesは「w/」行がCascade/Centennial/Columbusだが、
  本文(10バッチ目)はChinookを挙げている。ユーザー指定どおり「w/」行を採用している。
  **範囲は全銘柄**: 週次は`/ourbeers/`(最新12銘柄)から新作を取り込み続ける。**過去分(アーカイブ45ページ・540銘柄)は2026-11-16に全件取り込み済み**
  (`BACKFILL_SOURCES=westcoast`。個別ページを1.2秒間隔で約500回取得するので約15分。`added`はWP REST API(`/wp-json/wp/v2/beer`)のCMS公開日にしてNEWバッジの洪水を避けた。
  CMSの日付なので、投稿を使い回した銘柄は実際の醸造より古い日付のことがある。日付が取れない銘柄があれば取得を始める前に失敗する)。
  `robots.txt`は`/wp/wp-admin/`以外を許可。小規模サイトなので1ページ/1.2秒以上の間隔を守る(`REQUEST_DELAY`)。
  月次監査・総チェックは、WP REST APIの全銘柄(6リクエスト)と照合するので、未登録は全て取りこぼしとして出る。
  **GitHubのIPからはREST APIだけが403で止められる**(2026-11-25に総チェックのCI実行で確認。手元のPCからは読める。HTMLのページは両方から読める)ので、
  読めなければアーカイブのHTML全ページ(45リクエスト)で代替する(`wcb_all_slugs`。REST頼みにすると月次監査がGitHub上で止まる)。
  過去分の取り込みの`added`も、RESTが読めなければ個別ページのJSON-LD(`datePublished`)を使う(`parse_wcb_published`)
- **Kyoto Brewing（京都醸造、Shopify製のブルワリー自身のオンラインショップ）**: https://kyotobrewing.com/ （2026-11-26追加、ユーザー依頼「次回から京都醸造もお願い」）。
  `products.json`(179件)のうち、`product_type`が`Beer`の単品131件を登録(セット・グッズ・定期便・ギフト・手数料は対象外=`scope`)。**ブルワリーのラインナップが目的なので売り切れも対象**
  (`scope.include_sold_out`)で、`added`は商品の公開日(`added_from: published_at`。初回の一括登録でNEWバッジが全件に付かない)。
  **ホップ・度数・スタイルの所在**(2026-11-26に全139件のBeerを調べた): 新しい商品72件はfeedの本文に一行の紹介文(`<h4>`)しか無く、商品ページ(HTML)の
  「スペック」タブ(`panel-specs`の「ホップ:/スタイル:/度数:/IBU:」の行。metafields由来)にだけある。そこで**未登録の商品の商品ページを1ページずつ読む**
  (`parse_kyoto_page`、1.2秒間隔。読めなければ登録を見送り次回に再試行=`page_fetch_failed`)。古い商品の本文のスペックは書き方が4通り
  (`kyoto_body_spec`: dt/dd・属性つきdt・1行ごとのdiv・全連結)で、いずれも読める(ホップの行があるものはホップも取れる)。
  登録済みで度数・スタイル・ホップのどれかが空の商品は、商品ページを読み直して埋める(1回40件まで=`PAGE_REFRESH_MAX`)。
  日本語のスタイル名は`kyoto_style_en`で英語にする(辞書に無い日本語は原文のまま)。度数は「6.5%」「6.5％」(全角)「9.0」(記号なし)のどれも読む(`kyoto_abv`)。
  ホップ欄は「T-45」(ペレットの種類)・「ビタリング - Merkur」(苦味づけ)・「Dynaboost simcoe」(語順違い)・綴りミス(Poralis等)を`wcb_hops`と共通の整形で直す。
  **Flexは品種ではなくホップエキス(クリーンな苦味づけ)**なので除外、Lubelski/Merkur/McKenzie/Aurumは実在の品種なのでチャートに追加した。
  **日本語のハンドルを持つ商品がある**ので、`fetch_url_with_headers`は非ASCIIをパーセントエンコードする(しないと`UnicodeEncodeError`で収集が途中で止まる)。
  結果: 131件(度数不明1・スタイル空1・ホップ空7=サワー等でホップの記載なし)。**GitHubのIPからは読めるが、手元のPCからはShopifyのレート制限(HTTP 429)で止められる**
  ので、調べ物はGitHub上(`probe-shopify.yml`)で1回だけ取って手元で解析する。テストは`scripts/test_kyoto.py`(実物の抜粋は`scripts/fixtures/`)
- **Nara Brewing（奈良醸造、WordPress製の公式サイト）**: https://narabrewing.com/beer （2026-12-21追加、ユーザー依頼）。`nara_list`。
  **全銘柄が対象**(2026-12-18時点で222銘柄=販売中38+出荷終了184。出荷終了の銘柄もサイトに残る=ブルワリーのラインナップが目的)。
  サイトマップ(`/wp-sitemap-posts-beer-1.xml`)が全銘柄のURLと更新日を1リクエストで返すので、これで列挙し、**未登録の銘柄の個別ページ(`/beer/<slug>`)だけ**1.2秒間隔で読む。
  ページのクラス(`beername`/`beerstyle`/`beer-stat-label`+`beer-stat-value`/`beercopyjp`)から名前・スタイル・度数(ABV)・ホップ(HOPS)・日本語の説明を取る
  (`parse_nara_page`)。公開日はJSON-LDの`datePublished`で、初回の一括取り込みの`added`にする(NEWバッジの洪水を避ける)。**GitHubのIPからも手元のPCからも読める**
  (2026-12-18にGitHub上で222ページ全部が200で返ることを確認。ボット確認なし)。`robots.txt`は`wp-admin`以外を許可。
  **ホップ欄の整え方は`normalize_hop_row`/`hop_row_names`(Blacktideと共通)**: 括弧つきの加工品(`Citra(Cryo)`→Citra Cryo)・全角空白・ゼロ幅文字・`N/A`/`ー`(=ホップの記載なし→空)を整える。
  **HOPS欄に麦芽名しか無いページは、同じページの他の欄(MALTS/OTHERS)にあるアロマチャート収録のホップ名を拾う**(Faust: HOPS欄に麦芽名、MALTS欄にLiberty。蔵元の入力ミスと思われる。Crystalは麦芽なので拾わない)。
  **スタイルは推測しない**: 「UNDER REVIEW」(Quo Vadisのワイン酵母ビール5件)は空のまま登録する。全部大文字の行だけ単語の頭を大文字にそろえる(`nara_style`。「w/ 副原料」は蔵元の記載のまま)。
  **画像**はog:image(Instagram用の正方形PNG。原本は14〜440KB)で、サイトが作っている300x300(55〜123KB)に差し替える(無ければ150x150、それも無ければ原本。`thumbnail_if_exists`・`image_sizes`)。
  og:imageが無いスイカ系3件は画像なし(twitter:imageは2.7〜5.1MBのGIFなので使わない。画面側は画像なしを枠で表示する)。
  更新点検は、サイトマップの更新日が直近14日以内の登録済み銘柄だけ読み直す(1回20件まで)。総チェックは`check_nara`(A4=未登録、B2=取り込み日`NARA_IMPORT_DATE`より後に更新日が動いた銘柄を読み直して比べる)。
  **2026-12-21に全222ページを実解析した結果**: 失敗0・全件に度数と日本語説明と公開日。スタイル空5件(UNDER REVIEW)、ホップ空8件(UNDERWATER 7件=初代はHOPS欄そのものが無く、残り6件は`N/A`。FROM DUSKは`ー`。
  蔵元がホップを書いておらず、説明文にも品種名が無いので補えない)、画像なし3件。アロマチャートに無いホップ名は`Shinshu Wase`(信州早生。eighty-eight)だけで、`KNOWN_UNRESOLVED_HOPS`に入れた(蔵元の記載どおり保存)
- **Blacktide Brewing（公式サイト、WordPress製）**: https://blacktidebrewing.com/beers/ （2026-12-21追加、ユーザー依頼）。`blacktide_rest`。
  **全銘柄が対象**(2026-12-18時点で330件)。投稿タイプ`beers`をWP REST API(`/wp-json/wp/v2/beers`。100件/ページ)で列挙する。id・slug・公開日・更新日・スタイルの分類語(`style`)が全件取れる。
  **一覧ページ(`/beers/page/N/`)は並びが日付順でなく、`/beers/feed/`は更新が止まっているので、列挙には使わない**。**スタイルの情報源はREST APIの分類語だけ**(個別ページ本文に記載が無い。
  分類語は24種類。`/wp-json/wp/v2/style`)。REST本文(`content.rendered`)は空なので、未登録の投稿の個別ページ(`/beers/<slug>/`)を1.2秒間隔で読む(`parse_blacktide_page`):
  `<div class="content">`の見出し+説明文、`ABV :`の行、`《MALT》`/`《HOP》`/`《SPECIAL》`の段落、swiperの先頭画像(ラベル)。`added`は初回の一括取り込みではREST APIの公開日。
  **GitHubのIPからも手元のPCからも読める**(2026-12-21に、GitHub上で個別ページ330ページ全部が200で返ることを確認。ボット確認なし)。`robots.txt`は`wp-admin`以外を許可。
  **ホップ欄の癖(330件全部を実物で調べた)**: ①カンマと行替えが混在する。**蔵元は長い行をカンマ無しで折り返す**ので、名前の途中で折れる場合(`Kohia⏎Nelson`、`Pacific⏎Sunrise(CGX)`、`Nelson⏎Sauvin(CGX)`)と、
  カンマが抜けて別のホップが続く場合(`Motueka(CGX)⏎Galaxy(Terpenes)`、`Centennial⏎Amarillo`、`Mosaic⏎Kohia Nelson`)の両方がある。**行末がカンマなら区切り。そうでなければ、前の行の最後の語と次の行の最初の語をつないだ名前が
  チャートの品種名のときだけ1語にする**(`_join_hop_row_lines`。「行替え=区切り」にすると`Kohia`・`Sauvin CGX`に割れて新しい名前に化けた実害が出たため)。②`Nelson(CGX)`→Nelson Sauvin CGX、`Pink(ID-158)`→ID158など、
  括弧つきの加工品や略記は`normalize_hop_row`で直す(Blacktide以外の収集先と共通)。③**HOP欄が副原料で、本物のホップが他の欄にある誤記**が4ページ(KUROSHIO=MALT欄、ALBUS=MALT欄、KAMOSHIKA CAPE・GIFT=SPECIAL欄)あり、
  他の欄にあるチャート収録のホップ名を拾う(奈良と同じ規則。Crystal麦芽は拾わない)。④**`Hopflow`(品種ではなく製品名)だけがホップ欄に書かれた6銘柄**(ゴーゼ・スタウトの副原料の多い銘柄)は、蔵元の記載どおり`Hopflow`で保存する(`KNOWN_UNRESOLVED_HOPS`)。
  **ビール以外は登録しない**: 分類語が`Hard Tea`/`Hard Seltzer`/`Michelada`の7件(TEA TIME×4・CORAL SPARK・CERVEZA AMIGO・DONCHELA)。**ただしホップ品種を実際に書いている投稿は札の付け間違いとして登録し、スタイルは空にする**
  (KESENNUMA PRIDE SPECTRUM=Hard Tea札だがMosaic Spectrum・Citra等。`blacktide_scope`)。分類語の無い古い14投稿(KAMOSHIKA HIGHWAY・BIRTHDAY WEIZEN・THREE等)はスタイル空のまま登録する
  (説明文から推測で埋めない)。**画像**は原本が20KB〜13MBのPNG/JPG(330件のうち1.9MB・13MBのものがある)なので、WPが作る150x150の縮小版(2〜52KB)があればそれを使う
  (300x300はラベルが縦長で作られていない。`image_sizes`)。2560pxを超える写真は原本が`名前-scaled.jpg`になるが、縮小版は`-scaled`を外した名前で作られる
  (2026-12-29に気づいて、取り込み済みの写真8件も縮小版に直した)。更新点検は、REST APIの更新日が直近14日以内の登録済み投稿だけ読み直す(1回20件まで)。総チェックは`check_blacktide`(A4・B2。取り込み日`BLACKTIDE_IMPORT_DATE`)。
  **2026-12-21に全330ページを実解析した結果**: 323件を登録・7件を非ビールとして除外・失敗0。全件に度数・ホップ・画像・説明文。スタイル空15件(分類語なし14+KESENNUMA PRIDE SPECTRUM)。
  アロマチャートに無いホップ名は、加工品の表記(`Loral Cryo`・`Sabro Incognito`・`Pacific Sunrise CGX`・`Centennial CGX`等)と、品種として出典を確認できていない名前(`Bru-1`・`Ibuki`・`Zumo`・`Trident`等)と`Hopflow`で、
  `KNOWN_UNRESOLVED_HOPS`に理由つきで入れた(蔵元の記載どおり保存。他の品種の値を流用せず、出典が見つかったらチャートへ)。
  **新しく登録する銘柄ごとに、縮小画像の確認(HEAD)が1〜2リクエスト追加で入る**(初回の一括取り込みの所要時間は、奈良≒222ページ×1.2秒+HEAD、Blacktide≒330ページ×1.2秒+HEAD)

**新しい収集先の公式サイトを調べるときの共通の注意(2026-12-21、この2つで確立)**: ①最初に`probe-urls.yml`で一覧・サイトマップ/REST・個別ページ数件を取り、構造を見る →
②構造が分かったら**個別ページ全件を1回だけGitHub上で取り**(`gh run download`で手元へ)、手元ではその保存ページだけを解析して**全件に当てて**失敗・空欄・新しいホップ名を数える(サイトに繰り返し触らない)→
③テストの実物の抜粋(`scripts/fixtures/`)は、全件解析で見つけた癖のあるページから作る。**「数件で動いた」で止めない**: Blacktideのホップ欄の折り返し(`Kohia⏎Nelson`)は、数件の下見では見つからず、全330件の解析で初めて出た。

## 新しい収集先の追加チェックリスト

「今後追加する収集先も同様に定期巡回する」ための手順。**登録した時点で毎日の自動巡回の対象になる**(別途ワークフローを足す必要は無い。
総チェックも、Shopify系なら`coverage_check.check_shopify`が自動で対象にする。公式サイト系は`check_xxx`が要る)。
ユーザーが追加するブルワリーは今後も増える見込み(2026-12-17)。名前とURLを聞いたら、まず`gh workflow run probe-shopify.yml -f base_url=...`で構造を下見する

1. **利用可否の確認**: `robots.txt`と利用規約を読み、巡回が禁止されていないことを確認する(WAFの429等を回避するなりすましはしない)。
   小規模サイトは1ページ/1.2秒以上の間隔(`REQUEST_DELAY`)を守り、一覧+新規の個別ページだけに絞る
2. **データの所在を確認**: Shopifyなら `{base_url}/products.json` があるか。無ければ、一覧/個別ページのHTMLかWP REST API(`/wp-json/wp/v2/...`)のどれで
   名前・スタイル・ABV・ホップ・画像・説明が取れるかを実ページで確かめる。**ホップを書いている場所はサイトごとに違う**
   (例: WCBは「w/」の行、Vertereは個別ページのHop欄、Antennaはスペック欄)ので、ユーザーに場所を確認する。
   **Shopify以外は、GitHub上の`probe-urls.yml`で一覧・サイトマップ/REST・個別ページを取る**(`gh workflow run probe-urls.yml -f urls="URL URL ..."`、1.5秒間隔・上限400件。
   `gh run download <id> -n probe-urls -D <出力先>`で本文を手元に取り、手元ではサイトに触れずに解析する。GitHubのIPから読めるかも、ここで分かる)。奈良醸造・Blacktideはこの方法で全ページを調べた
3. **`scripts/update_sources.json` に1件足す**: `name` / `base_url` / `source_key`(idの接頭辞、重複不可) / `kind`(`retailer`=販売中の商品 /
   `brewery`=公式サイト掲載銘柄、見出しと注記の文言が変わる) / `ui`(`filter`=絞り込み名、`badge`/`badge_bg`/`badge_fg`=バッジ、`link`=詳細リンクの文言) / `notes`。
   Shopifyなら`type`省略。解析器は`parser`(`antenna`/`kyoto`、無ければsource_key。それ以外はSouthbound形式)、収集対象は`scope`
   (`include_types`/`exclude_tags`/`exclude_title_regex`/`include_sold_out`。`scope`が無いAntenna/Southboundは`update_products.shopify_scope`の固定ルール。
   **`exclude_title_regex`は、下見で取った生のカタログ全件に当てて、単品ビールが外れないか確かめてから足す**(「コース」が「ウェストコースト」に当たって新作を9日間取りこぼした。総チェックのA5が出す)、
   商品ページを読む収集先は`page_parser`、公開日で登録するなら`added_from: published_at`(京都醸造の設定が見本)。
   **まず`gh workflow run probe-shopify.yml -f base_url=...`で構造を下見する**(`gh run download`で生データを手元に取り、オフラインで解析できる)。
   それ以外は`type`を決めて次へ。公式サイト系は`brewery`も必須
4. **構造が新しいサイトだけ**: `update_products.py` に収集関数 `collect_xxx(source, known_ids, backfill) -> list[dict]` を書き、`COLLECTORS` に登録する
   (レコードは `id`=`<source_key>-…` / `name` / `brewery` / `style` / `abv` / `hops` / `url` / `image` / `description` / `source` / `added`)。
   **0件は「新着なし」でなく障害**なので例外を投げる(1ソースの失敗は他へ波及せず `source_errors` に記録される)。
   typeが未登録のままだとその回は失敗として報告される(黙って飛ばされない)。
   登録済み銘柄の更新点検をしたい収集先は、`refresh_xxx(source, stored) -> [ライブのレコード]` を書いて `REFRESHERS` にも登録する(任意。無ければ更新点検を飛ばすだけ)
5. **月次監査の対応**: `audit_catalog.py` の `UNREGISTERED_CHECKS` に「サイトにあって未登録の銘柄」の検査関数を足す
   (足し忘れても、月次の`audit_review.json`に`sources_without_completeness_check`として出るので見逃さない)。Shopify系は自動で全件ライブ照合される
6. **ホップ名の整備**: ドライランで出る「[review needed] hop varieties not yet in the aroma chart」を処理する。表記ゆれ・副原料・商標は
   `HOP_NAME_FIXES`、本物の新品種・加工品(Cryo/Kief等)は`hops_tab.js`のチャートへ(根拠のある情報源があるものだけ。捏造しない)。
   チャートの構造確認(`hops`と`hopDesc`の整列・アルファベット順・ベクトル6要素)を忘れずに。
   スペック欄が空の商品は説明文から自動で補われる(新しい収集先の日本語表記が辞書に無ければ`hop_text.py`に足し、`test_hop_text.py`にも例を追加)
7. **初回取り込み**: 通常実行は「一覧に載っている最新分」だけ。過去分を入れるかはユーザーに確認し、入れるなら `BACKFILL_SOURCES=<source_key>`
   (公式サイトの全件取り込み時は`added`を公開日にしてNEWバッジの洪水を避ける)。手動実行は
   `gh workflow run weekly-update.yml -f check_mode=full -f backfill_sources=<source_key>`(複数はカンマ区切り。`backfill_only=<idかslug,...>`で絞る補充も可)。
   **登録商品が1件も無い収集先は、通常実行でも自動で初回の一括取り込みとして扱う**(2026-12-21、`main()`。コードを先にpushして定期実行が先に新しい収集先へ着いても、
   NEWバッジが全件に付かないための保険。ログに`no registered products yet - treating this run as the initial full import`と出る)
8. **画面と本番の確認**: `python scripts/build_html.py` → 絞り込み・バッジ・リンク・見出し/注記・モーダルをブラウザで確認 → コミット/push →
   Actionsの`Hop Product Update (daily, all sources)`を手動実行(`gh workflow run weekly-update.yml`)し、`data/last_run_summary.json`の`sources`に新しい収集先が`ok`で載ることを確認。
   続けて総チェックのfullの結果(成果物`coverage-report`の`attention`)も読み、`python scripts/recent_additions.py --days 3`で取り込まれた商品の旗(ホップ空・チャートに無いホップ・非ビール等)を見る
9. **記録**: このREADMEの「巡回対象サイト」に1項目足し、運用メモリ/月次タスクの説明にも追記する

## データの仕様（products.json）

| フィールド | 内容 |
|---|---|
| id | 商品固有ID（削除禁止・追記専用） |
| name | 商品名 |
| brewery | ブリュワリー名 |
| style | ビアスタイル |
| abv | アルコール度数 |
| hops | 使用ホップ一覧（アロマチャートと連動） |
| url | 商品ページURL |
| image | 缶画像URL（Shopifyは?width=400付き。奈良・BlacktideはWPの縮小版の`-300x300`/`-150x150`。無い商品は空で、画面は枠を出す） |
| description | 日本語説明文 |
| source | 収集元(`update_sources.json`の`source_key`): antenna / southbound / vertere / westcoast / kyoto / nara / blacktide |
| added | 追加日（YYYY-MM-DD） |

## 更新ルール（Claude引き継ぎ用）

- 既存商品（同一id）は絶対に削除しない
- 新商品は必ず image / description（日本語）/ hops / abv を揃えてから追記。ページ自体がホップ品種を開示していない商品（スタウト・サワー・ラガー・サイダー等に多い）は空配列のままでよい——推測で埋めない。**ただし構造化欄(スペックのホップ欄)が空でも、説明文に品種名が書かれていれば hops に追記する**(2026-10-28のユーザー指示。下の「説明文からのホップ抽出」)。「ホップ」とだけ書かれていて品種名が無い場合は空のまま
- 画像URLはproducts.jsonフィードの`images[0].src`から取得（?width=400を付与）
- ホップはアロマチャートに未収録のものがあれば hops_tab.js の hops配列と hopDesc オブジェクトにも追加。ただしアロマの0〜5スコアは感覚評価が必要なため自動生成せず、実在確認(BeerMaverick/Hopsteiner/Yakima Chief等の一次情報源)を取った上で追加すること。`data/audit_review.json`の`needs_review.unknown_hop_names`に溜まったものがレビュー対象
- ブルワリー名・ホップ名の表記ゆれは`update_products.py`の`BREWERY_ALIASES`/`HOP_NAME_FIXES`に追記していく方式。新しいゆれを見つけたら必ずそこに追記する(2箇所以上に同じ正規化ロジックを書き写さない)
- 週次の新商品検出は「ハンドルが既知か」ではなく「ハンドルが既知 **かつ** 同一商品か(`same_product`、ブリュワリー・商品名の一致)」で判定する。Shopifyは廃盤商品のハンドル(連番URL)を別商品へ再利用するため、ハンドルだけで判定すると再利用ハンドル上の新商品を永久に取りこぼす(2026-10-06にAmbitious AlesのPorch Rack Mexican Lagerで実害を確認)。再利用ハンドル上の新商品は `<handle>-recycledN` というidで追加され(旧レコードには触らない)、urlが本来のハンドルを保持する。idがハンドルと一致しない商品が存在するのは正常
- Antenna Americaの非ビール商品(ハードセルツァー等)は`ANTENNA_EXCLUDE_VENDORS`/`ANTENNA_EXCLUDE_TAGS`で除外する。vendor欄がスタイル名(ビール)またはカテゴリ名(それ以外)になっているため、新しい非ビールカテゴリが混入したらここに追記する(2026-10-06にHard Seltzer 4件が混入して発覚)。
  **完全一致の除外は新しい名前に弱い**(12/1 Hard Tea、12/8 RTD cocktail/NA Ginger Beerが、その都度別の名前で混入した)ので、スペック欄のスタイル(無ければvendor)の文字列も`NON_BEER_STYLE_RX`
  (rtd・kombucha・seltzer・ginger beer・hard tea/soda/sparkling/lemonade/iced tea/cocktail/coffee)で判定する(2026-12-15)。**「cocktail」「vodka」単独は使わない**(ビールの副原料・Vodka樽熟成に当たる)。
  サイダー・ミード・シャンディは収集対象のまま。実データの回帰テストは`test_refresh.py`。登録済みの全商品への同じ判定が総チェックのB6。逆に、除外ルールがビールを落としていないかは総チェックのA2(`coverage_check.py`)で目視する(2026-11-16に`Mix`=ミックスパックの誤除外を発見)
- 出力ファイル名は `docs/index.html` 固定（GitHub Pages公開用）

## 製品別ホップ成分表の絞り込み（スタイル36分類・度数帯、2026-11-10導入）

商品が950件を超え、旧版の7分類(IPA/DIPA/Pale Ale/Sour/Stout/Lager/その他)では粗すぎたため、スタイルを細分化し、度数別の絞り込みを足した。

- **スタイルの細分類**: `scripts/style_class.py`。収集元ごとの自由記述`style`(384種類の表記ゆれ)を、7つの大分類・36の細分類に振り分ける
  (例: IPA系=ヘイジー/ウエストコースト/ダブル・トリプル/セッション/コールド・ブリュット/ブラック・レッド・ベルジャン/サワー/特殊/指定なし、
  ラガー系=ピルスナー/メキシカン/ダーク・アンバー/ホッピーラガー・IPL/スモーク・ライス・和風/ヘレス等、サワー・ワイルド系、スタウト・ポーター・ストロング系、
  小麦・ベルギー・セゾン系、サイダー・ミード・セット・その他)。1商品=1つの細分類(排他)で、`RULES`の上から最初に一致したものを採用する(順序が意味を持つ。
  例: "Sour IPA"をサワー系に取られないよう`ipa_sour`をサワー汎用より先に置く)。セット商品はstyle欄が中の1本の値になっているので商品名で見分ける。
  どれにも当てはまらないものは「その他のビール」に落ちる(2026-11-10時点で4件=0.4%)
- **度数帯**: 〜4.9% / 5.0〜5.9% / 6.0〜6.9% / 7.0〜7.9% / 8.0〜9.9% / 10%〜 / 度数不明(「-」)。`abv`欄の数値から作る
- **作り方**: `build_html.py`がビルド時に各商品へ派生値(大分類`sg`/細分類`ss`/度数`av`/度数帯`ab`)を付けて画面に埋め込む。
  `products.json`には書かない(ルールを直せば全商品に反映される。分類ルールは`style_class.py`の1か所だけ)
- **画面**(`products_tab.js`): 検索(製品名・ブリュワリー・ホップ名・スタイル)/スタイル(大分類ごとの選択肢+「〜すべて」)/度数のチップ/並び順
  (標準・新着・度数の高い順/低い順・名前順。度数不明は常に最後)/ショップ／ブランド/ブルワリー(折りたたみ)/条件をクリア。
  選択肢の数字は「ほかの条件を満たす商品数」(例: ヘイジーIPAを選ぶと、度数チップの数字がヘイジーIPAの中での件数になる)。
  モーダルのホップ名をタップすると、そのホップの商品だけを表示する
- **ルールの足し方**: 新しいスタイル表記が「その他のビール」に落ちたら(ビルド時のログ`[note] ... fell back to 'その他のビール'`、
  月次監査の`needs_review.recent_products_unclassified_style`)、`style_class.py`の`RULES`に足し、`test_style_class.py`に例を追加して
  `python scripts/test_style_class.py`を通す。新しい細分類を作るときは`GROUPS`にも足す(足さないと画面に出ない)

## 画面のレイアウト（PCは左右2カラム、2026-12-01導入）

ユーザー依頼: 「ホップアロマ分析はチャートが見にくいので、PCではホップ名とチャートを左右に分ける」「製品ホップ成分表は、PCでは検索を左・製品一覧を右にする」「絞り込みの『全ショップ』を『全ショップ／ブランド』に」。

- **切り替え幅は960px**(`build_html.py`のCSS末尾の`@media(min-width:960px)`)。それ未満(スマホ・タブレット縦)は従来どおり縦に積み、幅720pxで中央寄せ。**この`@media`の外は触っていない**ので、スマホの見た目は変わらない
  (変更前後で375px・800pxの各部品の位置を測って突き合わせ、違いは「並び順」と「ショップ／ブランド」の2つの選択欄の幅配分だけだった)
- **ホップアロマ分析(`#t1`)**: 左=`.t1-side`(収録数・検索・A〜Zタブ・ホップ名の一覧。一覧は3列で、残りの高さいっぱいに伸びて中でスクロール)、
  右=`.t1-main`(チャート・凡例・説明と成分・注記)。チャートの高さは画面の高さに追従(`clamp(420px,64vh,680px)`、従来は380px固定)で、
  軸ラベルは13px・周囲に余白10px(`hops_tab.js`の`fitChartFont`。960px未満は従来の11px・余白0に戻る)
- **製品ホップ成分表(`#t2`)**: 左=`.t2-side`(検索・スタイル・度数・並び順・ショップ／ブランド・ブルワリー・件数と「条件をクリア」)、右=`.t2-main`(製品一覧・注記)。
  左右は**別々にスクロール**するので、1,600件超の一覧を下まで読んでも、件数と絞り込みは左に出たまま。左の幅は380px、全体は最大1240pxで中央寄せ
- **DOMの約束**: `.t1-body`/`.t2-body`が2カラムの親、中身は`.t?-side`と`.t?-main`。**チャートは`#t1`の直下ではなく`.t1-main`の中**にあるため、
  チャートの前に何かを差し込むコードは`chartWrap.parentNode.insertBefore(...)`で書く(`products_tab.js`の`showBackToProducts`。`#t1.insertBefore`と書くと例外になる)
- **「ショップ／ブランド」の文言**は`build_html.py`の定数`SHOP_LABEL`1か所。欄の見出しと先頭の選択肢(全ショップ／ブランド)の両方がここから作られる。
  選択肢の件数表示は`updateFacets`が`data-base`(HTMLの文字)に件数を足して作るので、JS側に文言は無い。小売店(Antenna等)とブルワリー公式サイト(京都醸造)が同じ欄に並ぶため「ブランド」を足した
- **確認時の落とし穴**: ブラウザペインが非表示の間は`requestAnimationFrame`が止まり、Chart.jsのアニメーションが終わらずリサイズが保留される(チャートが古い大きさのまま見える)。
  画面の不具合ではなく確認環境の都合。確認するときは`Chart.animator.stop(chart); chart.resize();`で保留を外す

## 説明文からのホップ抽出（scripts/hop_text.py、2026-10-28導入）

スペックのホップ欄が空でも、説明文に品種名が書かれていることがある(例: 「シトラとアマリロホップを使用した、力強いNew England IPA」)。
ユーザー指示「ホップ成分に記載がなくても、説明に記載があれば成分として追記する」に従い、これを `hops` に反映する。

- **使う場所**: 週次(`update_products.py`)は、新商品のスペック欄が空なら説明文から補う(Shopifyは`body_html`の全文、
  Vertere/WCBは説明文)。補った商品は `data/last_run_summary.json` の `hops_from_description`、
  何も無かった新商品は `new_products_without_hops` に残る。月次(`audit_catalog.py`)は既存商品のうちホップが空のものを同じ方法で補う
- **なぜ`body_html`の全文か**: 保存用の`description`は、Antennaは最初の`<ul>`(スペック欄)より前、Southboundは日本語の段落だけに絞っている。
  セット商品の個別説明や英語の説明文(例: Jester Kingの"dry hop of El Dorado, Motueka…")はそこに入らない
- **辞書ベース・誤抽出ゼロ優先**: 品種名はアロマチャートの名前と、日本語(カタカナ)表記の辞書(`JP_DISTINCT`/`JP_CONTEXT`)だけ。
  - カタカナ名は前後にカタカナが続く場合は除外(シトラス=citrus、フローラル=floral、シエラネバダ、クリスタルモルトの誤検出防止)
  - 一般名詞・地名・人名と同形の名前(Cascade/Summit/Target/Summer/クラッシュ/コロンバス等)は、「ホップ」「hops」「dry hop」等が
    同じ文にあるときだけ採用。英語表記はさらに大文字小文字の一致と「hopに隣接/確実な名前が同じ文にある/名前が2つ以上並ぶ」を要求
  - ブルワリー名(Cascade Brewing)・地名(カスケード山脈)・他銘柄との比較文(「…とは対照的に」)・「ホッピー」(風味)・
    「クライオ系のホップ」(品種名なし)は拾わない。加工品は「シトラ・クライオ」→`Citra Cryo`(チャートに在る組み合わせだけ)
  - セット商品は、含まれる銘柄の説明に出てくるホップの和集合(例: Belching Beaverの飲み比べセット)
- **検証(2026-10-28、商品896件)**: ホップ空だった323件を人手で全て読んだ正解と比べ、品種名ありの37件は全て拾え(取りこぼしは
  加工品の細かい形2語のみ)、品種名なしの286件は誤抽出ゼロ。スペック欄のある573件に対しても、抽出器が出した「欄に無い名前」25件は
  全て説明文/ライブページ側の正しい記載だった(比較文の誤抽出は比較語ルールで除外)。回帰テスト: `python scripts/test_hop_text.py`
- **カタカナ表記への対応**: 辞書(`JP_DISTINCT`/`JP_CONTEXT`/`JP_NEEDS_SUFFIX`)に載っている表記は拾える
  (例: Citra←シトラ、Mosaic←モザイク、Simcoe←シムコー、Nelson Sauvin←ネルソン/ネルソンソーヴィン、Moutere←モウテレ)。
  2026-10-28時点でチャートの基本品種162のうち142に日本語表記があり、残り20は英字の名前(HBC 630、CTZ等)やブレンド名。
  「シトラス」「フローラル」のようにカタカナが続く語は品種として拾わず、「オーロラ」「リバティ」等の日常語と同形の名前は
  「…ホップ」と直後に書かれているときだけ採用する(`JP_NEEDS_SUFFIX`。「オーロラのようにホップアロマが輝く」を品種と誤認した実例がある)
- **辞書にない新しい日本語表記は拾えない**(取りこぼし=ホップ空のまま)。月次監査が`recent_products_hop_words_without_names`に
  「ホップの語が列挙の形である最近の商品」を出すので、月次のClaudeタスクが読み、新しい表記を `hop_text.py` に足してテストを追加する
- **注意**: 「スペック欄の記載」と「説明文の記載」が食い違う商品がある(例: WCB Campfire Storiesは「w/」行がCentennial、本文はChinook)。
  欄に記載がある商品の、説明文にだけある品種は、欄を書き換えず食い違いを報告に残す。
  例外として、ページ側が**追加で**品種を挙げていて保存済みの品種と矛盾しない場合は追記する(2026-10-28に8商品。例: Deschutes Fresh Haze IPAに
  Callista/Bravoを追記)。**ページ側でホップが一新された商品**(Sierra Nevada Rad/Peachy/Cosmic Little Thing、Atomic Torpedo、Rye Torpedo IPA、
  Revision DIPA/IPA。新しいバッチ/ヴィンテージ)は、2026-11-16から週次の更新点検が自動で追従する(次章「登録済み商品の更新」)
- **セット商品のスペック**: Antennaのセット商品は「ホップ：」の行が銘柄ごとに並ぶ。`antenna_spec_fields`は以前は最後の行で上書きしていた
  (Allagash 4本セットでLagerのホップしか入らなかった)ので、全行の和集合にした(2026-10-28)
- **誤記の解消(2026-10-28)**: Southboundの日本語訳が「ブレマ」「X ７」と起こしていたため、Jester King Enigmatic Taxaのホップ欄が
  "Brema / X7" になっていたが、同商品の英語原文は"Belma / X17"。Brema→Belma(`HOP_NAME_FIXES`、チャートに在る)、X7→X17(出典が乏しくチャート化しない)に直した

## 登録漏れ・更新漏れの対策と総チェック（2026-11-16導入）

ユーザー依頼「登録漏れ、更新漏れがないか総チェック」で、4収集元の全件をライブのサイトと突き合わせた(`scripts/coverage_check.py`)。
見つかった構造的な穴を週次の本体(`update_products.py`)で塞いだ。

- **売り切れでも直近に公開された商品は登録する**(`RECENT_SOLDOUT_DAYS`、既定14日)。週次は火曜朝に在庫を1回見るだけなので、
  公開後その週のうちに売り切れた限定品・予約枠は「在庫あり」の判定だけだと永久に見えない(Topa Topa/The Bruery等の予約枠8件が公開4日で完売、
  Heavy Riffの1件は登録されないまま26日経っていた)。公開から古い売り切れ品は、**2026-12-29からは小売店でも登録する**(下の「過去の売り切れ品の蓄積」)。
  該当したidは `last_run_summary.json` の `new_products_sold_out`。取りこぼしを一括補充するときは `HOP_RECENT_SOLDOUT_DAYS=45` のように広げて1回だけ実行する
- **過去の売り切れ品の蓄積(2026-12-29、ユーザー「収集できるものは収集してデータに蓄積させること」)**: Antenna・Southboundも`include_sold_out`
  (`update_sources.json`)で、Shopifyのフィードに売り切れ後も残る商品を全て登録する。初回でAntennaから**2,158件**を追加(2332→4490件。Southboundは売り切れ品を
  ストアから消すので追加なし)。ルール: ①いまの商品を登録してから、残った過去の掲載を足す ②**同じ蔵元・同じ名前で、度数・ホップも食い違わない掲載(缶サイズ違い・再掲載)は
  1件にまとめる**(169件を省略。度数かホップが違えば別の仕込みとして残す。名前の先頭に蔵元名が残る表記も同じ名前とみなす。`listing_key`/`same_release`。
  月次監査の重複候補も同じ判定で、中身の違う組は挙げない) ③`added`は商品の公開日(NEWバッジや「新着順」が乱れない)
  ④`(19.2oz)`のような容量表記は名前から外す ⑤グッズ(蔵元欄が`Antenna America`)は対象外。ビール以外の除外は今までと同じ。
  取り込みで出た表記ゆれは`HOP_NAME_FIXES`、出典の無い名前は`KNOWN_UNRESOLVED_HOPS`。**数値の根拠が無い加工品(〜 Cryo/Lupulin/Oil等)は品種そのものに寄せない**。
  回帰テストは`test_past_sold_out.py`。件数が多いので`recent_additions.py`は登録日が古い商品を件数だけ出す(`--all`で全件)。
  画面は一覧を100件ずつ描く(`products_tab.js`の`PAGE_SIZE`。全件を一度に描くとPCでも1.5秒以上かかった)
- **vendor="Mix"の除外を外した**。実体はビールのミックスパックで、大文字の`MIX`(14件)や`set-`のセットは元から収集対象だったのに、
  綴りが違うだけの`Mix`だけ除外されていた(49th State Brewing Mix Packが在庫ありで未登録)。Southboundの`Set`型(Eclipse瓶セット・Tシャツ付きセット)は
  中身が個別に登録済みの銘柄かグッズなので、従来どおり収集しない
- **登録済み商品の更新**(`refresh_changes`)。以前の週次は追加だけで、登録後にサイト側で変わった事実は二度と読み直されなかった。
  次の項目だけを、サイト自身の記載を根拠に自動で直す(ルールは`update_products.py`の該当コメントが正):
  - **abv**: サイトに%の数値があり保存値と違う。サイトが空なら保存値を消さない
  - **style**: サイトのスタイル欄が短い名詞句(70字未満・「。」「！」なし・英字あり)で、`style_class`の細分類が保存値と変わるとき。
    言い換えだけ(同じ細分類)・分類できない欄・販売注記が入った欄(「Southbound限定の商品！…」)は採らない
  - **hops**(`refresh_hops`): サイトの記載=スペック欄、無ければ説明文から読めた品種。保存値が空なら埋める。保存値にサイトの記載に無い品種があるときは、
    スペック欄が根拠なら「スペック欄にも説明文にも無い保存値」がある場合だけ、説明文が根拠なら保存値と完全に食い違う場合だけ置き換え、それ以外は追記のみ
    (説明文には書かれているがスペック欄から漏れている品種=ユーザー指示で補ったものは消さない)。追加する名前がアロマチャートに無ければ適用せず確認へ
  - **name**: 触らない(ブリュワリー名の有無・【再入荷】等の飾りはノイズ)。例外は再発売(細分類と度数が同時に変わる=別レシピ。Ambitious Ales Soccer Pants)
  - 説明文・画像は触らない(言い換え・写真の差し替えは事実の更新ではない。2026-11-16時点でAntennaの95件・Southboundの18件が言い換えで違う)
  - **歯止め**: 1回で更新するのは最大`MAX_REFRESH_PER_RUN`(60)件。超えるのは「サイト構造が変わって解析が全体にずれた」ときなので、超えた分は適用せず
    `last_run_summary.json`の`refresh_review`へ。**適用した変更は全て`refreshed`に旧→新で残る**
  - 収集元ごとの根拠: Shopifyは取得済みのカタログ(追加リクエストなし)、VertereはWP記事の`modified`が直近`WP_MODIFIED_DAYS`(14)日以内のものだけ個別ページを読み直す
    (`refresh_wp_brewlog`)、WCBは`/ourbeers/`の一覧(最新12銘柄、`refresh_wcb_list`。説明文が無いのでホップは追記のみ)
  - 初回(2026-11-16)の適用: 32件(スタイル24・ホップ8・度数2、Revision DIPA/IPA、Sierra Nevadaの5品、Vertere Achillea等)。
    旧→新は当日のコミットメッセージと`last_run_summary.json`にある
- **商品名の整形**: 先頭の販促タグ(`【再入荷】`等)は英字の銘柄名が続くときだけ除く(タグがあるとブリュワリー名の接頭辞除去も効かなかった)。セット名はそのまま
- **売り切れ商品も読むため**、解析できない1商品でソース全体が止まらないよう、商品ごとにtry/exceptし`parse_errors`に記録する
- **総チェック**: `python scripts/coverage_check.py [--json 出力先]`(読み取り専用)。A=登録漏れ(A1在庫あり未登録/A2除外条件で外れた在庫あり商品の目視用/A3売り切れ最近公開の未登録/A4公式サイト系の未登録/A5型は対象なのに題名の除外語だけで外れた商品=誤除外の疑い、2026-12-17新設)、
  B=更新漏れ(B1・B2=次回の週次が直す差、B3=ハンドル失効と別ハンドルでの再掲載、B4=チャートに無いホップ、B5=公開ページとの一致)。
  更新の判定は週次と同じ`refresh_changes`を呼ぶので食い違わない。修正後の状態では A1/A3/A4/B1/B2/B4 が全て0、B3は廃盤(再掲載の疑い0件)になる
- **HBC 522 / Alora**: B4で見つかったチャート未収録のホップ。HBC 522は米国植物特許PP29894(Hop Breeding Company、Columbus×986-2、香り「シトラス、フローラル」、α酸9.9〜11.7%)、
  AloraはHopsteiner社のデータシート(香り「ピーチ、ゆず、甘いメロン、アプリコット」、α酸7.0〜10.0%)を根拠に、`hops_tab.js`へ追加した
  (0〜5スコアは出典の香りの語からの感覚評価。Peacharine等の既存品種に合わせた)
- **West Coast Brewingの過去分を全件取り込み**(2026-11-16、ユーザー依頼「取り込んで」。540銘柄のうち未登録だった517件。商品は969→1486件):
  実行は `BACKFILL_SOURCES=westcoast python -u scripts/update_products.py`(約15分)。結果: 説明文・画像は全件あり、ABV不明3件、ホップ空136件
  (副原料だけの行・「w/」行なし。説明文から補えた10件を除く)、`added`はCMS公開日(2015-10〜2021-11)なのでNEWバッジは1件も付かない。既存レコードへの影響0。
  解析ルールは前述の`wcb_hops`。この過程で**チャートに20項目を追加**(233品種): 実在確認済みの本体=Anchovy(Segal Ranchの実験品種)・Kohia Nelson(Freestyle Hopsのブレンド)・
  Wai-iti・Ramosa(Segal Ranch、2026年に命名)・Cryo Pop(Yakima Chiefのブレンド)、加工品=El Dorado Cryo/Incognito/Quantum、Talus Cryo、Sabro Cryo、Idaho 7 Cryo、
  Comet/Nelson Sauvin/Motueka/Riwaka/Cashmere CGX、Nelson Sauvin/Waimea/Wai-iti/Rakau Kief(元品種のベクトルと共通の説明文を機械的に写した)。
  Yakima Chiefの成分パネル(`ych_map.json`)は、これらの新項目を未登録のまま(同社サイトはPythonから取れないので、必要ならアプリ内ブラウザ経由。「成分データ」の節)。
  `hop_text.py`の`EN_COMMON`にAnchovyを追加(食べ物のアンチョビと同形のため、説明文からは「hop」が近くにあるときだけ採用)。
  スタイル分類にGrodziskie(ポーランドの燻製小麦ビール)を追加。残る「その他のビール」7件はFruited Ale/Fruit/Blueberry Ale/Milkshake/Winter Ale/Low ABV Brews(0.5%)
- **画面の確認(1486件)**: 検索の再描画は約20〜40ミリ秒、DOMは約1.9万ノード、ページは1.9MB。ブラウザのコンソールエラーなし
- **総チェックは毎週、週次更新の直後にGitHub上で自動実行する**(2026-12-15、ユーザー提案「取りこぼしがあるなら週1回」。**2026-12-17に更新が毎日になり、
  総チェックも毎日(火曜=full、他=light)へ発展した。下の「更新を毎日にした」を参照。以下はその導入時点の記録**。それまでは2026-11-26の
  ユーザー提案「月次だと、在庫が無くなるとWEB表示が消える。2週間に1回はどうか」で、偶数週の水曜に単独で起動していた):
  `coverage-check.yml`は`workflow_call`+手動実行になり、`weekly-update.yml`の最後のジョブ`coverage-check`として呼ばれる(`needs: update-products`、
  更新が一部失敗しても`!cancelled()`で走る)。最新のmain(週次のボットのコミットを含む)を点検するので、「更新の後に公開された遅れ分」は出ない。
  人が見るべきもの(未登録・登録後の食い違い・二重登録の疑い・チャートに無いホップ・**ビール以外の混入(B6)**・公開ページの不一致・読めない収集元)が1つでもあれば失敗扱いになり、
  GitHubの通知メールで気づける。何も無ければ静かに成功する。結果のJSON(`attention`に要確認の一覧)は成果物`coverage-report`(14日保存)に残るので、
  手元で修正する側は`gh run download <id> -n coverage-report`で取れる(手元のPCから全カタログを取らずに済む)。
  直前の週次より後(同日含む)に公開された未登録、記事の修正日が前回の週次より後のB2は、次の週次が自分で直すだけなので数えない。
  **2026-12-15の総チェックで分かったこと**(取りこぼしの正体は「更新の後に公開された遅れ分」ではなかった): ①ビール以外の飲料が**毎回違う名前で**混入した
  (10/6ハードセルツァー、12/1 Hard Tea 4件、12/8 Kure's Craft BeverageのRTD cocktail 4件+NA Ginger Beer 1件)。vendor/タグの完全一致の除外は新しい名前に弱いので、
  スペック欄のスタイル(無ければvendor)の文字列を`update_products.NON_BEER_STYLE_RX`でも判定する(`shopify_scope`)。B6は登録済みの全商品に同じ語を当てる逆方向の点検
  ②月次の自動修正タスクが12/2に途中で落ち(アプリ内ブラウザのnavigateでセッションが`error_during_execution`)、検証済みの修正が13日間コミットされなかった
  ③Vertere Ambraxのように、週次の数時間後に修正された記事が翌日の総チェックに出る(遅れ分)。GitHubのスケジュール実行は毎時0分が混むため、週次のcronを`17 0 * * 2`にした
  (0分ちょうどでは12/1が12時間24分、12/8が8時間42分遅れた)
  **「在庫が無くなるとWEB表示が消える」件**: Shopifyのフィード(このツールが読む裏側)には、売り切れ商品も残っている(2026-11-26時点でAntennaは在庫あり297件に対し
  売り切れ2,693件がフィードに残り、うち1年超が2,105件。京都醸造は売り切れ103件)。表示から消えるのは店頭の一覧だけで、フィードからは消えない。
  フィードから消えるのは廃盤(Antenna42件・Southbound62件)だけで、これらは削除せず残す。取りこぼすのは「公開されて週次の前に完全に消えた商品」だけなので、
  確認の頻度を上げるより、週次の巡回(売り切れでも公開14日以内なら登録)で足りている。月次の監査(`audit_catalog.py`)は従来どおり月1回
- **週次の修正タスク(2026-12-15新設、このPCのClaude Code scheduled task `hop-tracker-weekly-fix`、毎週水曜10:20 JST、アプリ起動中のみ。2026-12-17に毎日へ変更、下の「更新を毎日にした」を参照)**:
  総チェックが挙げた`attention`を、翌日に実在確認して直す役割(月次タスク`hop-tracker-monthly-audit`と同じ判断基準。月次は重複統合・説明文からのホップ抽出の確認・WCBの取りこぼし等、総チェックに無い項目を毎月2日に担当)。
  指示書の正は`~/.claude/scheduled-tasks/hop-tracker-weekly-fix/SKILL.md`。手順は「最新の総チェックの成果物`coverage-report`を`gh run download`で取る→`attention`を項目ごとに解決→**1項目ごとに検証・コミット・push**」。
  **各項目は、直す前に現在のコードでまだ当てはまるか確認する**(同日にユーザー承認で追記)。成果物はその週の火曜時点のスナップショットなので、手動で直したあと・前回の実行で直したあとも古い報告が残る
  (2026-12-15は、9件を手動で直したあとも、直近に完了した週次の報告には9件が載ったままだった)。確認せず処理すると、チャート項目などを二重に足す。「今すぐ実行」を押すときも、直近の週次が新しいか確かめる。
  月次タスクが10/2・11/2・12/2に「stopped」になった原因を見て、次を禁止事項にした: ①アプリ内ブラウザを使わない(12/2はnavigateでセッションが`error_during_execution`になり、検証済みの修正が13日間コミットされなかった。
  Yakima Chiefの成分取り込みは対話セッションで)、②自分の指示書(SKILL.md)を編集しない(自動モードで拒否され、10/2・11/2は最後のこの編集でセッションが止まった。仕事自体はコミット・push済みだった)。
  週次の火曜の実行が飛ばされたとき(最新の完了した実行が8日より古い)は、このタスクが`gh workflow run weekly-update.yml`で手動起動する。
  **同じ日(2026-12-15)にユーザー承認(「進めて」)で、月次タスク`hop-tracker-monthly-audit`の指示書にも同じ3点を追記した**(新しい節「実行が止まる原因の再発防止」。
  ①アプリ内ブラウザを使わない=Yakima Chiefの成分取り込みは月次では行わず報告に「YCH取り込み待ち: <品種>」と書くだけ、②自分の指示書を編集しない=「このタスクのプロンプトにも教訓を追記」の旧指示を
  「コミットメッセージとREADMEに残し、追記案は報告に書く」へ変更、③カテゴリを1つ直すごとにbuild_html→テスト→commit→push)。
  **週次ワークフローのpushの競合対策(同日)**: ボットのコミット手順は単なる`git push`で、実行中(約5分)に人や自動タスクが別のコミットをpushすると拒否され、その週の更新が失敗した。
  `git pull --rebase --autostash origin main`をpushの前に足した(使い捨てリポジトリで再現して検証: 別コミットが入っても更新が乗る/変更なしでも無害/未コミットの変更があっても動く/
  同じファイルの本当の競合は失敗で止まり上書きしない)。それでも**週次の実行中にpushしない**のが安全(競合は人の変更とボットが同じファイルに触れたときだけ起きる)。
  初回の実例(2026-12-15、手動で実施): 総チェックの指摘9件=ホップ名7(Samba=旧称Zamba・Wet Centennial=Centennial・LUPOMAX=Citra Lupomax・Tropical Fusion SubZero Kief=Tropical Fusion Kief・
  Limequat/Galaxy Abstrax/Simcoe Abstraxをチャートに追加)、二重登録の疑い2(DBA銀賞受賞記念6本セットはurl付替え、Firestone Walker DBAの旧レコードは現行ハンドルの記録へ統合)
- **二重登録の疑い(B3)の処理**: 同じ銘柄が別ハンドルで再掲載されたとき(缶サイズ違いの再掲載等)は、旧レコードのidは変えずurlだけ新しいハンドルへ付け替える
  (旧URLはリンク切れで、付け替えないと在庫が戻ったとき新商品として二重登録される)。2026-11-26にAntennaのKing Sue・Pseudo Sueで実施。
  目で確かめて別の銘柄だったもの(Wormtown Be Juicy Hazy IPA。候補のBe Wild/Be Smoothは別のビール)は`coverage_check.NOT_RELOCATED`に入れて、毎回の失敗通知を避ける
- **手元から取れなくなったとき(2026-11-25)**: この端末のIPからAntenna/Southboundの`products.json`がCloudflareのボット確認
  (HTTP 403 `cf-mitigated: challenge`。直前に429)で取れなくなった(Vertere・WCBは取れる)。GitHub Actionsの週次実行(11/17・11/24)は成功していた。
  **突破しない**(User-Agent偽装・ブラウザ自動化・Cookie流用はしない。Anny CMSと同じ方針)。総チェックはこの2つを「点検できなかった収集元」として出し(「問題なし」にしない)、
  代わりにCIの結果(`gh run list`・`data/last_run_summary.json`・`gh workflow run weekly-update.yml`)で見る。
  見立て: 11/16に全カタログ(各約12リクエスト)を手元から何度も取った(総チェック3回・調査・試走)ことが引き金の可能性が高い。
  **全カタログを手元から短時間に繰り返し取らない**(調べ物は一度取ってキャッシュして使う)
- **更新を毎日にした(2026-12-17、ユーザー「更新漏れがなくなるのであればどんどん改善して。その他のブルワリーも追加予定なので宜しく！」)**:
  - **なぜ**: 週1回(火曜)では、更新の直後に公開された商品が次の週まで入らず、公開後すぐ売り切れて消える限定品も取りこぼしやすい。さらにGitHubの定期実行の
    開始遅れが年々伸びていた(火曜00:00 UTCの名目時刻からの遅れ: 8月0.4時間、9月1.5〜2.1時間、10月2〜4時間、11月4〜7時間、12/1は12.4時間、12/8は8.7時間、12/15は19.2時間。
    分を17にずらしても効かなかった)。翌日(水曜10:20 JST)の修正タスクの余裕は約6時間まで縮んでいた。毎日なら遅れが最大1日で済み、1回落ちても翌日に入る
  - **ワークフロー**(`weekly-update.yml`。ファイル名は参照が多いので変えない。表示名は"Hop Product Update (daily, all sources)"、ボットのコミットは"Daily update: 日付"):
    cronは`43 3 * * 2`(火曜)と`43 3 * * 0,1,3,4,5,6`(それ以外)の2本。03:43 UTC(12:43 JST)は、世界中のcronが集中する毎時0分と00:00 UTCを避けた時刻。
    **開始の実測(`gh run list`)を見て、遅れが残るなら時刻を動かす**(2026-12-17時点で、新しい時刻での実測はまだ無い)。
    2本に分けたのは、火曜の実行だけを`github.event.schedule`(cron式の文字列そのもの)で見分けて総チェックをfullにするため(日付や時刻で判定すると、開始が日をまたいで遅れた週にfullが飛ぶ)。
    **cron式を変えるときは、`run-name:`と`coverage-check`ジョブの`mode:`の中の`'43 3 * * 2'`も同じ文字列に直す**(書き写しなので、`mode`が常にlightになる事故を防ぐ印としてコメントを付けてある)。
    実行の題名(`run-name`)は`scheduled (full check)`/`scheduled (light check)`/`manual (full check)`/`manual (light check)`。手元の確認タスクが「直近8日にfullが走ったか」を、成果物を開かずに判断できる。
    手動実行は`gh workflow run weekly-update.yml [-f check_mode=light]`(既定はfull)。2026-12-17に手動で、full・light・(アクションを新版にしたあとの)fullの3回を実行して確認済み
  - **総チェックは2種類**(`coverage_check.py --light`、`coverage-check.yml`の`mode`入力): **full**=従来どおり全項目(収集元のサイトを全件取って突き合わせる。約3分。火曜と手動の既定)、
    **light**=登録済みのデータと公開ページだけ(B4・B5・B6・B7。収集元のサイトには1回もアクセスしない。約15秒)。毎日fullにしないのは、収集元のサイトへのアクセスを増やさないため
    (特にWCBは全アーカイブ約45ページ、Antenna/Southboundは各カタログ約12ページ)。**lightの報告にA*・B1〜B3が無いのは「点検していない」の意味で、0件ではない**。報告JSONの`mode`で区別する。
    テストは`test_coverage_light.py`(収集元を取りに行く関数が呼ばれたら失敗にする。混入・未知ホップを入れた偽データで`--strict`が終了コード1になることも見る)
  - **直列化**: `concurrency: hop-data-writes`(`cancel-in-progress: false`)を更新と月次監査の両方に付けた。どちらも`data/`と`docs/`を書き換えてコミットするので、同時には走らせない
    (待機は1件まで。古い待ちは取り消されるが、更新は冪等なので翌日に入る)。月次監査のcronも`23 3 1 * *`(00:00 UTCは12/1に15時間遅れた)にし、pushの前に
    `git pull --rebase --autostash origin main`を足した(毎日のボットのコミットと重なりやすくなったため)
  - **収集元への負荷**: 1日あたりのアクセスは、Shopify系のカタログ全ページ(Antennaは約12、他は1〜数ページ)+Vertere・WCBの一覧+新規・更新された個別ページだけ。
    京都醸造の「空の項目を埋める再読込」(`PAGE_REFRESH_MAX`=40)は、2026-12-17時点の対象が7件
  - **修正タスクも毎日**(`hop-tracker-weekly-fix`。IDは歴史的経緯でweeklyのまま、表示名は「【毎日】ホップトラッカー 更新・点検の要確認を解決」、毎日10:20 JST頃。
    指示書は2026-12-17にユーザー承認(「どんどん改善して」)で直接書き換えた):
    ①**`attention`が空でも、直近に登録された商品を必ず読む**(前は空だと即終了して、機械の点検が拾えない誤り=ホップの誤抽出や新しい種類の非ビールを見る機会が無かった)。
    読むのは`python scripts/recent_additions.py --days 3`(gitの履歴から「N日前のproducts.jsonに無かったid」を取り出し、ホップ空・チャートに無いホップ・非ビール・その他のビール・ホップ8品種以上の旗を付ける。
    `last_run_summary.json`は最後の1回分しか残らず、タスクが数日止まったあとの回で途中の日の新商品が見えなくなるため。`added`の日付は京都醸造のように公開日で登録する収集元ではずれるので使わない)。
    ②**心拍**: 最新の完了した実行が3日より古い(定期実行が止まった)ときは`gh workflow run weekly-update.yml`で手動起動する。
    ③**fullの鮮度**: 直近8日の完了した実行に題名`full`が1つも無い(火曜の実行が落ちた)ときも手動起動する。
    ④pushの前に`git pull --rebase --autostash origin main`(ボットが毎日コミットするので、手元が古いとpushが拒否される)。
    **この毎日のタスクは、PCのClaudeアプリが起動していて眠っていないときだけ動く**(止まっていた分は次の起動時に1回だけ実行される)。止まっても更新・総チェック(GitHub上)は動き続け、
    失敗すれば通知メールが届く。タスクが止まって困るのは「修正が溜まる」ことだけで、データが古くなることではない
  - **B7の既読印**: `coverage_check.REVIEWED_OTHER_BEER`(id→理由)。「その他のビール」が妥当と判断した商品(Smog City Winter Ale。季節の限定ビールは強さも作りも幅広く合う細分類が無い)を、
    毎日判断し直さないための印。`style_class.py`にはウィートワイン・グロジスキー(京都醸造の日本語表記)を足した
  - **説明文からのホップ抽出の取りこぼし**: Revision What Whatの説明文「Equinoxホップも加え」を拾えていなかった(Equinox=Ekuanotの旧称。2016年に改称)。
    `hop_text.EN_NEEDS_SUFFIX`(名前の直後に「ホップ」「hop(s)」が付くときだけ採用。「Spring Equinox」「Equinox Brewing」を品種にしない)と`HOP_NAME_FIXES`を足した。
    全1746件の説明文の前後比較で、抽出が変わったのはこの1件だけ。直後の更新が通常の更新点検でホップを埋めた(`refreshed`に`[] → [Ekuanot]`)。この商品は、
    新しい`recent_additions.py`が「旗: NO_HOPS」で見つけた(旗つきの一覧が実際に取りこぼしを拾った最初の例)
  - **題名の除外語が別の語に当たる穴(2026-12-17、A5新設)**: 京都醸造の`scope.exclude_title_regex`は「セット/パック/コース」を題名に含む商品を単品ビールの対象から外す(福袋・コース=定期便の誤登録を防ぐため)が、
    「コース」が**「ウェストコースト」の「コース」に当たって**、「西の酉 ウェストコーストダブルIPA編」(2026-12-08公開、350ml缶、在庫あり)が9日間未登録だった。
    A1(収集対象の未登録)にもA2(除外された在庫あり商品の内訳。理由は`title looks like a set/pack`と出るだけ)にも「誤り」としては出ない種類の取りこぼしで、
    京都醸造の全カタログをGitHub上で取って突き合わせて見つけた。直し方は、正規表現を`コース(?!ト)`にした(コースター・福は家コースは引き続き除外。回帰テストは`test_kyoto.py`)。
    **再発の検知がA5**: 型は対象(Beer)でタグ除外にも当たらないのに題名の語だけで外れた商品(在庫あり、または売り切れも集めるソースでは売り切れも)を`attention`に出す。
    本当にセットなら`coverage_check.REVIEWED_TITLE_EXCLUDED`にhandle(理由つき)を足す(京都醸造の限定ミックス4件=福始セット・壱・弐セット・古今往来セット・夏休みセットは確認済みで入っている)。
    題名の語が別の語に当たっただけなら`update_sources.json`の正規表現を直す。**新しいブルワリーに`exclude_title_regex`を足すときは、先に生のカタログ全件に当てて、単品ビールが外れないか確かめる**
    (外れた商品の題名を全部見る。上の手順の下見で取った生データでオフラインにできる)
  - **GitHub Actionsのバージョン**: checkout v4→v7、setup-python v5→v7、upload-artifact v4→v7(Node 24対応。それまではNode 20のアクションがNode 24へ強制実行され、警告が出ていた)。
    新版での手動実行は成功し、警告は消えた
  - **新しいブルワリーを足すとき**: `update_sources.json`に1件足すだけで、更新も総チェック(Shopify系なら`check_shopify`が自動で対応)も対象になる。構造が新しいサイトだけ、
    収集関数と`coverage_check`の点検関数が要る(「新しい収集先の追加チェックリスト」)。下見は`gh workflow run probe-shopify.yml -f base_url=...`(手元からカタログを取らない)。
    初回の取り込みは`BACKFILL_SOURCES=<source_key>`。取り込み直後は`recent_additions.py --days 3`で、一括で入った商品の旗(ホップ空・未知ホップ・非ビール)を見る
  - **奈良醸造・Blacktide Brewingを足した(2026-12-21、ユーザー依頼)**: Shopify以外の公式サイトの2例目・3例目(WordPress製)。構造が新しいサイトだったので、収集関数(`collect_nara_list`/`collect_blacktide_rest`)・
    更新点検(`refresh_*`)・月次監査の未登録検査(`audit_catalog.UNREGISTERED_CHECKS`)・総チェック(`coverage_check.check_nara`/`check_blacktide`)を足した。**総チェックのB2(登録後の食い違い)は、
    サイト側の更新日(奈良=サイトマップのlastmod、Blacktide=REST APIのmodified)が取り込み日(`NARA_IMPORT_DATE`/`BLACKTIDE_IMPORT_DATE`=2026-12-21)より後の銘柄だけ読み直して比べる**
    (取り込み前から更新日が古い銘柄は、取り込み時に読んだ値と同じはずなので、毎回全件を読み直さない=サイトに負担をかけない)。日々のサイトへのリクエストは、
    通常は奈良=サイトマップ1+新作の個別ページ、Blacktide=REST一覧1(+分類語1)+新作の個別ページで、更新点検の読み直しは両方とも1回20ページまで。
    **ホップ欄の整形を収集先共通の`normalize_hop_row`/`hop_row_names`にした**(括弧つきの加工品・行替え・ゼロ幅文字・「Mt. Hood」の誤分割の修正を含む。既存の収集先の保存データ(1767件)に当てて差が出ないことを確認済み:
    旧コードで割れた「Mt. Hood」2件だけが直る)。`HOP_NAME_FIXES`にBlacktide・奈良の綴りゆれを追加した(Hüll Melon・Simocoe・Cenntenial・Equanot Cryo・BRU-1・Ishinomai Cascade等。実物のページに出た表記だけ)。
    スタイル分類に`Belgo`(奈良の看板スタイル American-Belgo-Style Ale=13銘柄)と`Dortmunder`を足した(`style_class.py`)
  - **ユーザー依頼の総チェック(2026-12-29、「Green Cheekなどが追加されているので登録店舗・ブルワリーを総チェック」)**: GitHub上で全7収集元を更新+full点検し、
    在庫あり・収集対象の登録漏れは0(A1・A3・A4・A5なし)。Green Cheekはショップの掲載30件のうち在庫ありの7件(12/18・12/21入荷の缶6種と6本セット)が全て登録済み。
    指摘は二重登録の疑い4件だけで、3件は同じ銘柄の別ハンドル(Cali-Squeeze→b047-c12138a、Fear.Movie.Lions→b010-c16129、Mind Haze 3種セット→set-31-sep-28)へurlを付け替え、
    Mind Haze本体は別の派生ビールの引っかかり(`NOT_RELOCATED`)。あわせて同じ蔵元が2表記に分かれて絞り込みに出ていた5組(Allagash・Bootstrap・Societe・MIX・Los Angeles Ale Works)を
    `BREWERY_ALIASES`で統一した。**新しい蔵元は、別表記が同じ蔵元コード(Antennaのハンドル先頭bNNN)に並んでいないかを見ると見つけやすい**

## 月次監査（scripts/audit_catalog.py）

週次の`update_products.py`は「新商品の検出」と、登録済み商品のスタイル・ABV・ホップの更新(前章)だけを行う軽量処理であり、以下は拾えない。これを毎月1日に
`monthly-audit.yml`が自動実行して点検する(2026-10-02導入、きっかけは同日に発見した実例: Shopify側のURL変更で
5商品のIDが無効化し、次週の週次実行が「新商品」と誤認して重複追加する一歩手前だった事象):

- 商品の二重登録（ブリュワリー名+商品名の一致で検出）
- 商品ページのURL/IDがサイト側のハンドル変更で無効化していないか
- 説明文中にホップ品種名が埋もれていて構造化欄(hops)に未反映のもの(`hop_text.py`の辞書ベース抽出。ライブページの本文全体も見る)。
  拾えたものは**hopsに自動で追記**し(`auto_fixed.hops_from_description`)、拾えなかったが説明文に「ホップ」の語が
  列挙の形である最近60日の商品は `needs_review.recent_products_hop_words_without_names`(辞書に無い日本語表記の発見用)に出す
- hops[]に使われているが hops_tab.js のアロマチャートに未収録の品種名
- ブルワリー公式サイト系(Vertere / West Coast Brewing)で、週次の収集が見る範囲(Vertere=最新30件、WCB=最新12件)を外れた取りこぼし
  (`needs_review.unregistered_items`。Vertere・WCBとも、全記事/全銘柄のIDと照合する(VertereはREST API、WCBは540件超=REST 6リクエスト。WCBのRESTがGitHubから403なら、アーカイブのHTML全ページで代替)。
  見つかったら `BACKFILL_SOURCES=<source_key> python scripts/update_products.py` で取り込む。WCBは
  `BACKFILL_SOURCES=westcoast BACKFILL_ONLY=<unregistered_itemsのid(slug),...>` とidまで指定する(`added`はREST公開日になる)。
  `BACKFILL_ONLY`が無いと、一覧の対象ページ内の未登録を全て取り込んでしまう)。
  **検査が未実装の収集先は `sources_without_completeness_check` に列挙される**(「問題なし」と区別して必ず報告に出す)。
  Shopify系はライブカタログと全件照合する対象を`update_sources.json`から自動で決める

このうち「表記ゆれの再正規化」「IDが今も有効なハンドルに一致する商品の欠落フィールド補完」「説明文からの
ホップ抽出(辞書ベース。検証済み)」は機械的に安全なため自動適用される(月次のClaudeタスクが`auto_fixed`の中身を確認する)。
それ以外（二重登録候補・ハンドル不整合候補・辞書で拾えなかった説明文・未知の品種名）は**自動適用せず** `data/audit_review.json` に記録するだけに留める
——いずれも「本当に同一商品か」「実在する品種名か」の判断にWeb検索や人間的判断が必要なため、
誤った自動適用はデータ破損や品種の捏造になり得る。月1回、Claudeが`data/audit_review.json`を読んで
Web検索で裏取りし、安全と確認できたものだけ反映する運用（スケジュール済みタスクとして設定済み）。

## 成分データ（Yakima Chief公開の典型値、2026-10-13導入）

アロマチャートの品種ごとに「成分」欄(α酸・β酸・コフムロン・総オイル・精油組成8成分の典型値の範囲)と、
Yakima Chief Hops社のページへのリンク(同社の官能評価=13分類のレーダーチャートがある)を表示する。

- データ: `data/ych_specs.json`(品種名 -> 値)、対応表: `data/ych_map.json`(品種名 -> 同社ページのパス)。
  同社が扱わない品種(Helios・Delta・Vic Secret・Lemondrop等)や他社製の濃縮加工品(Incognito・Lupocore・CGX・Abstrax・Kief等)は載らない(表示も非表示)
- 取り込み: `scripts/ych_collect.browser.js`(アプリ内ブラウザで実行) → `scripts/ych_merge.py`。
  同社サイトはPython等のHTTPクライアントを429で拒否する。**その制限を回避するなりすましはしないこと**。
  robots.txtは全面許可だが、収集は1ページ/1.5秒以上・1回きり(静的な典型値なので定期収集は不要)
- 権利: 同社の利用規約は「データ編集物を含むサイトの内容は同社の知的財産」としている。そのため公開サイト上では
  数値の範囲のみを出典明記で表示し、官能評価(13分類・ロット別のパネル値)は**転載せずリンクで誘導**する。
  転載の拡大(官能評価の値の掲載等)をする場合は、先に同社へ許諾を取ること
- 新品種をアロマチャートに追加したら、同社に掲載があるか(`https://www.yakimachief.com/variety/<slug>`)を確認し、
  あれば `ych_map.json` に追記して上記の手順で取り込む。掲載が無ければ何もしない

- **2026-10-02時点の状態**: GitHub Pagesで公開中、週次(`weekly-update.yml`)・月次(`monthly-audit.yml`)とも
  実運用で動作確認済み。商品492件・ホップ175品種。`ANTHROPIC_API_KEY`は登録されているが値が無効(401)の
  ままだが、収集本体には影響しない(説明文からの追加ホップ抽出機能のみ使われない)
