"""
総チェックの「軽い点検」(coverage_check.py --light)の回帰テスト。ネットワークには一切出ない(公開ページの取得も差し替える)。
軽い点検は、毎日の更新の直後に走る。収集元のサイトを取りに行かないこと(=サイトへの負荷が増えないこと)が約束なので、
「収集元の一覧を読みに行かない」「サイトを取る関数を呼ばない」を確かめる。ルールを変えたら必ず実行すること:
    python scripts/test_coverage_light.py
(失敗があれば終了コード1。ワークフローには組み込んでいない)
"""
import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import coverage_check as cc  # noqa: E402
import update_products as up  # noqa: E402

failures = []


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


class Touched(Exception):
    pass


def forbidden(name):
    def f(*a, **k):
        raise Touched(f"{name} was called in --light mode")
    return f


def run_light(argv_extra=()):
    """軽い点検を実行して、(終了コード, 出力されたJSON)を返す。サイトを取る関数は呼ばれたら例外にする"""
    saved = {}
    patches = {
        (up, "load_sources"): forbidden("up.load_sources"),
        (cc, "check_shopify"): forbidden("check_shopify"),
        (cc, "check_vertere"): forbidden("check_vertere"),
        (cc, "check_wcb"): forbidden("check_wcb"),
        # 公開ページの取得だけは、ネットワークに出ない形で差し替える(中身は「一致」)
        (cc, "check_pages"): lambda data, report: report.__setitem__(
            "B5", {"data_last_updated": data.get("last_updated"), "data_count": len(data["products"]),
                   "docs_file": {"count": len(data["products"]), "ids_equal": True, "hops_differ": 0},
                   "github_pages": {"count": len(data["products"]), "ids_equal": True, "hops_differ": 0}}),
    }
    for (mod, name), repl in patches.items():
        saved[(mod, name)] = getattr(mod, name)
        setattr(mod, name, repl)
    out = Path(tempfile.mkdtemp()) / "r.json"
    argv0 = sys.argv
    sys.argv = ["coverage_check.py", "--light", "--json", str(out), *argv_extra]
    code = 0
    try:
        with redirect_stdout(io.StringIO()):
            try:
                cc.main()
            except SystemExit as e:
                code = e.code or 0
    finally:
        sys.argv = argv0
        for (mod, name), orig in saved.items():
            setattr(mod, name, orig)
    return code, json.loads(out.read_text(encoding="utf-8"))


# ---- 実データ(いまのproducts.json)で軽い点検を走らせる ----
code, rep = run_light()
check("mode is light", rep.get("mode"), "light")
check("no per-source section (no site was touched)", [k for k in ("antenna", "southbound", "vertere", "westcoast", "kyoto", "nara", "blacktide") if k in rep], [])
check("offline checks present", all(k in rep for k in ("B4", "B5", "B6", "B7", "attention", "errors")), True)
check("errors empty", rep["errors"], {})
# 実データは総チェックで要確認0になっているはず(1件でもあれば、混入・チャートに無いホップ名のどちらか)
check("attention is empty on the real data", rep["attention"], [])
check("exit code 0 with --strict not given", code, 0)
check("B7 does not repeat a product already reviewed and left in 'other beer'", [x["id"] for x in rep["B7"] if x["id"] in cc.REVIEWED_OTHER_BEER], [])

# ---- --strict: 軽い点検でも、人が見るべきものがあれば終了コード1(B6の混入は軽い点検で拾える) ----
saved_load = cc.DATA_PATH
tmp = Path(tempfile.mkdtemp()) / "products.json"
data = json.loads(saved_load.read_text(encoding="utf-8"))
data["products"].append({"id": "test-rtd", "name": "Pina Colada RTD Cocktail", "brewery": "Test", "style": "RTD cocktail",
                         "abv": "5%", "hops": [], "url": "", "image": "", "description": "", "source": "antenna", "added": "2026-12-17"})
data["products"].append({"id": "test-hop", "name": "Test Hazy", "brewery": "Test", "style": "Hazy IPA",
                         "abv": "6%", "hops": ["Totally Unknown Hop 9000"], "url": "", "image": "", "description": "", "source": "antenna",
                         "added": "2026-12-17"})
tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
cc.DATA_PATH = tmp
try:
    code, rep = run_light(("--strict",))
finally:
    cc.DATA_PATH = saved_load
check("strict light: exit code 1 when something needs a look", code, 1)
joined = " | ".join(rep["attention"])
check("B6 contamination is caught in light mode", "B6" in joined and "test-rtd" in joined, True)
check("B4 unknown hop is caught in light mode", "B4" in joined and "Totally Unknown Hop 9000" in joined, True)
check("light mode still sees no sources", [k for k in ("antenna", "southbound") if k in rep], [])

if failures:
    print(f"FAILED {len(failures)}")
    for f in failures:
        print("  - " + f)
    sys.exit(1)
print("OK: coverage_check --light cases passed (no network, no source sites touched)")
