"""
説明文からのホップ抽出(hop_text.py)の回帰テスト。実際の商品説明から取った例で、拾えるべきものと
拾ってはいけないもの(シトラス/フローラル/クリスタルモルト/地名/比較文など)を確認する。

hop_text.py の辞書やルールを変えたら必ず実行すること:
    python scripts/test_hop_text.py
(失敗があれば終了コード1。週次/月次のワークフローには組み込んでいない)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import update_products as up  # noqa: E402

CHART = up.known_hop_names()


def extract(text):
    return up.hops_from_description(text, CHART)


# (説明文, 期待するホップ)  ※実在の商品説明から抜粋(出典の商品はコメント)
POSITIVE = [
    ("Freestyle Hops社のコヒアネルソン、スーパーデリック、ラカウ、ネクタロンでドライホッピングを施したピルスナー。",
     ["Kohia Nelson", "Superdelic (NZ Hops)", "Rakau", "Nectaron"]),  # 8 bit Echoes of Gravity
    ("シトラ、シトラ・アブストラックス、エクリプス、シムコー、シムコー・クライオを使用しダブルドライホッピング。",
     ["Citra", "Citra Abstrax", "Eclipse", "Simcoe", "Simcoe Cryo"]),  # 8 bit Neon Playground
    ("Simcoe、Eclipse、Mosaic Cryoで贅沢にドライホップされています", ["Simcoe", "Eclipse", "Mosaic Cryo"]),  # Almanac Fun House
    ("シトラとアマリロホップを使用した、力強いNew England IPA。華やかなシトラスとトロピカルフルーツのアロマが広がります。",
     ["Citra", "Amarillo"]),  # Heavy Riff Daisy Glaze
    ("ネルソン、リワカ、シムコーホップを使用し、白ブドウやパッションフルーツを思わせる華やかな果実味に、粘り気のある樹脂感が重なります。",
     ["Nelson Sauvin", "Riwaka", "Simcoe"]),  # Piha Break
    ("ホップにシトラ、モザイク、エルドラド、ネルソンを使用したHazy Pale Ale。",
     ["Citra", "Mosaic", "El Dorado", "Nelson Sauvin"]),  # Vertere UNLEARN
    ("更にエルドラード、モトゥエカ、メリディアン、そしてシムコーといったフレッシュなホップでドライホップを加えました。",
     ["El Dorado", "Motueka", "Meridian", "Simcoe"]),  # Jester King Das Wunderkind
    ("Bière de Coupage is young farmhouse ale cut with mature SPON, then dry hopped with organic Fuggle and Perle from The Oregon Hophouse.",
     ["Fuggle", "Perle"]),  # Jester King Biere de Coupage (英語段落)
    ("T90、クライオ、ダイナブースト、リキッド・ルプリンとさまざまな形態のモザイクをはじめ、シトラ、シトラ・クライオ、チヌーク、シムコーを贅沢に使用。",
     ["Mosaic", "Citra", "Citra Cryo", "Chinook", "Simcoe"]),  # Complicated Shirt(ホップ語が文中に無くても目立つ名前は拾う)
    ("ホップ：Citra, Cascade, Chinook", ["Citra", "Cascade", "Chinook"]),
    ("Mosaic、Apollo、Columbusホップを贅沢に使用", ["Mosaic", "Apollo", "Columbus"]),  # Faction Pale
    ("Mosaic と El Doradoホップ由来のマンゴーやパイナップルのようなトロピカルフルーツを思わせる味わい。", ["Mosaic", "El Dorado"]),
    ("Cashmere, Mandarina Bavaria, Amarilloホップの柑橘やトロピカルフルーツのような味わいが際立つ", ["Cashmere", "Mandarina Bavaria", "Amarillo"]),
    ("希少な実験的ホップHBC 1134を使用したイタリアンスタイル・ピルスナー。", ["HBC 1134"]),
    ("ニュージーランド産のネクタロンを中心に、人気の高いモザイク（通常版とクライオ）を使用しました", ["Nectaron", "Mosaic"]),
    ("リワカとモザイクをダブルドライホップでたっぷり使用し、ジューシーなグアバ、完熟パイナップルの風味が広がります。", ["Riwaka", "Mosaic"]),
    ("モザイクとヴィクシークレットホップを使ったCold IPA。", ["Mosaic", "Vic Secret"]),
    ("ワイメアホップのみを使用した、フレッシュで華やかな味わいが魅力の一杯。", ["Waimea"]),
    ("そこにザーツホップ由来のスパイシーなキレが加わり", ["Saaz"]),
    ("フランスのアルザス地方で栽培されている最高級のアロマホップ、フレンチ・ストリッセルシュパルトを組み合わせています。", ["Strisselspalter"]),
    ("ドルシータ、シトラ、モザイクホップを限界まで投入！", ["Dolcita", "Citra", "Mosaic"]),  # Belching Beaver
    ("マニリタ、センテニアル、ネクタロン、エルドラドの新たなホップとモルトの組み合わせが生み出す", ["Manilita", "Centennial", "Nectaron", "El Dorado"]),
    ("ホップにはMckenzieとMittelfrühをセレクト。", ["McKenzie", "Hallertauer Mittelfruher"]),  # WCB Bohemian Pils(2026-12-02)
    ("Hallertau Mittelfrüh hops give a floral note.", ["Hallertauer Mittelfruher"]),
    ("シトラ、ギャラクシー、クラッシュという強力な3種のホップを贅沢に使用したHazy Double IPAです。", ["Citra", "Galaxy", "Krush"]),
    ("クラッシュ・クライオ、リワカ、ストラータ、カスケードホップを使用し、ピルスナーモルトを組み合わせています。",
     ["Krush Cryo", "Riwaka", "Strata", "Cascade"]),
    # --- カタカナ表記(ユーザー質問 2026-10-28: Citra→シトラ、Mosaic→モザイク。辞書にある表記は拾える) ---
    ("シトラを使用したIPA", ["Citra"]),
    ("モザイクとシトラ", ["Mosaic", "Citra"]),
    ("シトラホップとモザイクホップをたっぷり使用", ["Citra", "Mosaic"]),
    ("ホップはシトラ、モザイク、シムコー", ["Citra", "Mosaic", "Simcoe"]),
    ("ホップはベルマ、シトラ、モザイクを使用", ["Belma", "Citra", "Mosaic"]),
    ("テトナングホップのスパイシーな香りと、スタイリアンゴールディングホップ由来の穏やかな苦味", ["Tettnanger", "Savinjski Golding"]),
    ("エクイノックスホップを使用したIPA", ["Ekuanot"]),
    ("ペッコ、アデーナ、マニリタホップを使用", ["Pekko", "Adeena", "Manilita"]),
    # 2026-12-21 Antenna Green Cheek Member Manalita West Coast IPA(「マニリータ」の長音つき表記)
    ("Coleman Ag社の厳選されたモザイクホップと、Freestyle Hops社のマニリータホップを使用しています。", ["Mosaic", "Manilita"]),
    ("リバティホップとオパールホップを使用", ["Liberty", "Opal"]),  # 日常語と同形の名前は「…ホップ」と続くときだけ
    ("Dry Hopped with Anchovy hops and Strata", ["Anchovy", "Strata"]),  # 実在のホップ(Segal Ranchの実験品種)
    # --- 旧称のEquinox(=Ekuanot)。名前の直後に「ホップ」「hops」が付くときだけ拾う(2026-12-17) ---
    ("“C Hops” と呼ばれる頭文字がCから始まるアメリカを代表するホップ数種類にEquinoxホップも加え、ホップのキャラクターを最大限に詰め込んだDouble India Pale Ale。",
     ["Ekuanot"]),  # Revision What What
    ("Dry hopped with Equinox hops and Citra.", ["Ekuanot", "Citra"]),
    ("Equinox Brewing's hazy IPA is hopped with Citra.", ["Citra"]),  # ブルワリー名のEquinoxは品種にしない
]

# 拾ってはいけない例(すべて空リストが期待値)
NEGATIVE = [
    "鮮やかなシトラスとマンゴーの風味がまるでギャラクシーホップを思わせるインパクトを放ちます。",  # 別品種の香りの例え
    "すべてのエクリプスは、ダークチョコレート、エスプレッソ、滑らかで複雑な香りをもつスタウトです。",  # ビール名のEclipse
    "ジューシーなシトラスのアロマに、完熟したストーンフルーツの味わいが重なります。",  # シトラス=citrus
    "松の木と柑橘の力強いアロマ。シエラネバダが誇るダンクフルIPA。",  # シエラ(Sierra)
    "トウモロコシの穀物感がアクセントとなったラガー。フローラルなアロマ。",  # フローラル=floral
    "ナッツの風味と、僅かなスモークモルト、クリスタルモルト、そしてチョコレートのべースが特徴です。",  # crystal malt
    "コロラド州の小さな町パリセード産のフレッシュなピーチを使用したサワーエール。",  # 地名
    "ノーブルホップによるフローラルで爽快なアロマに香ばしいパンのようなニュアンス。",  # 品種名なし
    "Waves of pineapple, melon, and citrus cascade across the palate leaving trails of tropical punch.",  # 動詞のcascade
    "Summer Sapling is a simple yet elegant hoppy Belgian-style blonde brewed last summer.",  # Summer(ホップ名と同形)
    "Cascade、Chinook、Centennialホップを使用したクラシックな苦味のTower 10 IPAとは対照的に、トロピカルなアロマを前面に押し出した。",  # 比較文
    "驚くほどクリスプで、ドイツにあるSeitz Familyホップのハーバルな香りと絶妙に調和します。",  # 農家名
    "Cascade Brewing's barrel-aged sour is blended with hops grown nearby.",  # ブルワリー名
    "カスケード山脈で育ったホップをふんだんに使っています。",  # 地名
    "レシピには全てクライオ系のホップを使用し、その95％を煮沸後に加えることで", # 品種名なし
    "ホッピーなオレンジジュースを絞ったかのような一杯です。",  # ホッピー(風味)
    "Troy氏と初めて会ったのは、Moonlight Brewingの伝説的なホップ畑で、約20年前のことでした。",  # ホップ畑
    "ジューシーなシトラスのような香りと、モザイクタイルのラベル。",  # citrus / mosaic tile
    "オーロラの下で飲みたくなる、リバティ号のような自由なビール。",  # ホップ語が無い一般名詞
    "プログレスバーのように少しずつ苦味が増していく。",  # 一般名詞
    "「オーロラのようにホップアロマが輝く」新サンディエゴスタイルIPA",  # 比喩のオーロラ(実例: Karl Strauss Aurora Hoppyalis)
    "ホップにはリバティ号のような自由さがある。",  # 日常語のリバティ(ホップ語は同じ文にあるが名前の直後に「ホップ」が無い)
    "This hoppy lager pairs well with a pizza topped with Anchovy and olives.",  # 食べ物のanchovy(ホップ語は近くに無い)
    "Brewed on the Spring Equinox with Pilsner malt and a touch of hops.",  # 春分の意味のEquinox(名前の直後にホップ語が無い)
    "秋分(Equinox)の日に仕込んだ、ホップ香る一杯。",  # 同上(日本語の文でもEquinoxの直後がホップではない)
]


# Antennaのスペック欄(<li>ラベル：値</li>)の解析: セット商品は「ホップ：」が銘柄ごとに並ぶので和集合にする。
# 「ホップ：-」(非公開の印)はホップ名として混入させない(2026-11-10に先頭が「-」のセットで混入した実例)
SPEC_CASES = [
    ("<ul><li>ABV：5%</li><li>ホップ：Citra, Mosaic</li></ul>", ["Citra", "Mosaic"]),
    ("<li>ホップ：Nugget, Crystal</li><li>ホップ：Nugget, Chinook, Mosaic</li>", ["Nugget", "Crystal", "Chinook", "Mosaic"]),
    ("<li>ホップ：-</li><li>ホップ：Citra, Rakau</li>", ["Citra", "Rakau"]),
    ("<li>ホップ：Citra, Rakau</li><li>ホップ：-</li>", ["Citra", "Rakau"]),
    ("<li>ホップ：-</li>", []),
    ("<li>ABV：5%</li>", []),
]


def main():
    failures = []
    for html, expected in SPEC_CASES:
        got = list(dict.fromkeys(up.split_hops(up.antenna_spec_fields(html).get("ホップ") or "")))
        if got != expected:
            failures.append(f"SPEC expected {expected} got {got}: {html[:60]}")
    for text, expected in POSITIVE:
        got = extract(text)
        if got != expected:
            failures.append(f"POSITIVE expected {expected} got {got}: {text[:60]}")
    for text in NEGATIVE:
        got = extract(text)
        if got:
            failures.append(f"NEGATIVE expected [] got {got}: {text[:60]}")
    total = len(POSITIVE) + len(NEGATIVE) + len(SPEC_CASES)
    if failures:
        print(f"FAILED {len(failures)}/{total}")
        for f in failures:
            print("  " + f)
        sys.exit(1)
    print(f"OK: {total} cases passed ({len(POSITIVE)} positive, {len(NEGATIVE)} negative)")


if __name__ == "__main__":
    main()
