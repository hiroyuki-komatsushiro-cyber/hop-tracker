"""
recent_additions.py(直近に登録された商品の一覧と旗)の回帰テスト。ネットワークには出ない。gitの部分は一時リポジトリで確かめる。
ルールを変えたら必ず実行すること:
    python scripts/test_recent_additions.py
(失敗があれば終了コード1。ワークフローには組み込んでいない)
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import recent_additions as ra  # noqa: E402
import update_products as up  # noqa: E402

failures = []


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


KNOWN = up.known_hop_names()


def prod(pid, name="Test Beer", style="Hazy IPA", hops=("Citra", "Mosaic"), abv="6%"):
    return {"id": pid, "name": name, "brewery": "Test", "style": style, "abv": abv, "hops": list(hops),
            "url": "", "image": "", "description": "", "source": "antenna", "added": "2026-12-17"}


# ---- new_products: 基準に無いidだけ、現在の並び順のまま ----
base = [prod("a"), prod("b")]
cur = [prod("a"), prod("c"), prod("b"), prod("d")]
check("new_products picks ids absent from the base, in order", [p["id"] for p in ra.new_products(base, cur)], ["c", "d"])
check("new_products with identical lists", ra.new_products(cur, cur), [])
check("a removed product is not reported", [p["id"] for p in ra.new_products(cur, base)], [])

# ---- split_backfill: 登録日(added)が古いものは過去分の取り込み ----
today_s = date(2026, 12, 29)
mix = [dict(prod("fresh"), added="2026-12-28"), dict(prod("edge"), added="2026-11-26"),
       dict(prod("old"), added="2026-11-25"), dict(prod("blank"), added="")]
recent_p, old_p = ra.split_backfill(mix, today_s, 3)
check("split_backfill keeps recent, edge and undated items", [p["id"] for p in recent_p], ["fresh", "edge", "blank"])
check("split_backfill moves long-ago publish dates aside", [p["id"] for p in old_p], ["old"])

# ---- flags_for ----
check("clean product has no flags", ra.flags_for(prod("x"), KNOWN), [])
check("no hops", ra.flags_for(prod("x", hops=()), KNOWN), ["NO_HOPS"])
check("hop missing from the aroma chart", ra.flags_for(prod("x", hops=("Citra", "Totally Unknown Hop 9000")), KNOWN), ["UNKNOWN_HOP"])
check("a known-unresolved hop (CO2 EXTRACT) is not flagged as unknown", ra.flags_for(prod("x", hops=("Citra", "CO2 EXTRACT")), KNOWN), [])
check("non-beer drink by style", "NON_BEER?" in ra.flags_for(prod("x", style="Hard Tea"), KNOWN), True)
check("non-beer drink by name", "NON_BEER?" in ra.flags_for(prod("x", name="Pina Colada RTD Cocktail", style="Cocktail"), KNOWN), True)
check("cider is not a non-beer flag", "NON_BEER?" in ra.flags_for(prod("x", style="Hard Cider", hops=()), KNOWN), False)
check("style that falls to other beer", "OTHER_BEER" in ra.flags_for(prod("x", style="Winter Ale"), KNOWN), True)
check("empty style", "NO_STYLE" in ra.flags_for(prod("x", style=""), KNOWN), True)
many = ("Citra", "Mosaic", "Simcoe", "Cascade", "Centennial", "Amarillo", "Chinook", "Galaxy")
check("8 hops in one beer is flagged", "MANY_HOPS" in ra.flags_for(prod("x", hops=many), KNOWN), True)
check("7 hops is not", "MANY_HOPS" in ra.flags_for(prod("x", hops=many[:7]), KNOWN), False)
check("a set product may legitimately list many hops", "MANY_HOPS" in ra.flags_for(prod("x", name="人気のIPA 6本セット", hops=many), KNOWN), False)


# ---- git: 一時リポジトリで「N日前の基準コミット」と「その間の新商品」 ----
def run_git(repo, args, when=None):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                   cwd=repo, env=env, check=True, capture_output=True)


def commit_products(repo, products, when, msg):
    p = Path(repo) / "data"
    p.mkdir(exist_ok=True)
    (p / "products.json").write_text(json.dumps({"products": products}, ensure_ascii=False), encoding="utf-8")
    run_git(repo, ["add", "data/products.json"])
    run_git(repo, ["commit", "-m", msg], when=when)


repo = Path(tempfile.mkdtemp())
run_git(repo, ["init", "-q"])
commit_products(repo, [prod("a"), prod("b")], "2026-12-07T10:00:00", "old")
commit_products(repo, [prod("a"), prod("b"), prod("c")], "2026-12-15T10:00:00", "mid")
commit_products(repo, [prod("a"), prod("b"), prod("c"), prod("d", style="Hard Tea")], "2026-12-16T10:00:00", "new")
today = date(2026, 12, 17)
current = json.loads((repo / "data" / "products.json").read_text(encoding="utf-8"))["products"]

b3 = ra.base_commit(3, repo=repo, today=today)   # 12/14より前の最後=12/07のコミット
check("3 days: base is the last commit before 12/14", [p["id"] for p in ra.products_at(b3, repo=repo)], ["a", "b"])
check("3 days: new products are c and d", [p["id"] for p in ra.new_products(ra.products_at(b3, repo=repo), current)], ["c", "d"])
b1 = ra.base_commit(1, repo=repo, today=today)   # 12/16より前の最後=12/15のコミット
check("1 day: base is the 12/15 commit", [p["id"] for p in ra.products_at(b1, repo=repo)], ["a", "b", "c"])
check("1 day: only d is new", [p["id"] for p in ra.new_products(ra.products_at(b1, repo=repo), current)], ["d"])
check("history shorter than the window gives None (cannot tell what is new)", ra.base_commit(30, repo=repo, today=today), None)

if failures:
    print(f"FAILED {len(failures)}")
    for f in failures:
        print("  - " + f)
    sys.exit(1)
print("OK: recent_additions cases passed (flags and the git window)")
