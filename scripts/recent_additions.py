"""
直近に登録された商品の一覧と、見落としやすい点の旗 (scripts/recent_additions.py)

実行: python scripts/recent_additions.py [--days 3] [--all] [--json 出力先.json]
何も書き換えない(読み取り専用)。手元のgit履歴が要る(GitHub Actionsの浅いcloneでは使えない)。
過去の商品をまとめて取り込んだ回(2026-12-29に2,000件超)は、登録日(added=公開日)が古い商品は件数だけ出す(--all で全件)。

なぜ必要か: 更新が毎日になった(2026-12-17)ので、data/last_run_summary.json は「最後の1回」の分しか残らない。手元の確認タスクが
数日止まったあとの回では、止まっていた間の新商品が見えなくなる。そこで、gitの履歴から「N日前のproducts.jsonに無かったid」=
直近N日に登録された商品を取り出す。`added`の日付は使わない(京都醸造のように公開日で登録する収集元では、実際の登録日とずれる)。
新しい収集先を足した直後の一括取り込み(数百件)でも、旗の付いたものだけを先に詳しく出すので読める。

旗(機械で拾える「見落としやすい点」。旗が無い=問題が無い、ではない。ホップの抽出ミスのような静かな誤りは目で見る):
  NO_HOPS       ホップが空(スペック欄にも説明文にも品種名が無い。本当に載っていないことが多い)
  UNKNOWN_HOP   アロマチャートに無いホップ名(coverage_check.py の B4 と同じ判定)
  NON_BEER?     スタイル/商品名がビール以外の飲料に見える(B6 と同じ判定。update_products.NON_BEER_STYLE_RX)
  OTHER_BEER    スタイルが「その他のビール」に落ちた(B7 と同じ判定。style_class.py に足せるか見る)
  NO_STYLE      スタイルが空
  MANY_HOPS     ホップが8品種以上(説明文の一般論や別のビールの記載を拾った疑い。セット商品は対象外)
"""
import argparse
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import audit_catalog as ac  # noqa: E402
import style_class as sc  # noqa: E402
import update_products as up  # noqa: E402

ROOT = Path(__file__).parent.parent
DATA_REL = "data/products.json"
MANY_HOPS = 8
DESC_EXCERPT = 240      # 旗が付いた商品の説明文を何文字まで出すか
PLAIN_LIMIT = 80        # 旗の無い商品を一覧で何件まで出すか(新しい収集先の一括取り込みで長くなりすぎないように)
OLD_DAYS = 30           # 登録日(added)が調べる期間よりこれ以上前の商品は、過去分の取り込みとみなして件数だけ出す


def git(*args, repo: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def base_commit(days: int, repo: Path = ROOT, today: date | None = None) -> str | None:
    """N日前の時点でproducts.jsonに最後に触ったコミット。履歴がそこまで無ければNone"""
    since = ((today or date.today()) - timedelta(days=days)).isoformat()
    out = git("log", f"--before={since}T00:00:00", "-1", "--format=%H", "--", DATA_REL, repo=repo).strip()
    return out or None


def products_at(commit: str, repo: Path = ROOT) -> list[dict]:
    return json.loads(git("show", f"{commit}:{DATA_REL}", repo=repo))["products"]


def new_products(base: list[dict], current: list[dict]) -> list[dict]:
    """currentにあってbaseに無いid(=その間に登録された商品)。currentの並び順のまま"""
    seen = {p["id"] for p in base}
    return [p for p in current if p["id"] not in seen]


def split_backfill(products: list[dict], today: date, days: int) -> tuple[list[dict], list[dict]]:
    """(直近の新商品, 過去分の取り込み)に分ける。登録日が空の商品は直近の側"""
    cutoff = (today - timedelta(days=days + OLD_DAYS)).isoformat()
    old = [p for p in products if (p.get("added") or cutoff) < cutoff]
    return [p for p in products if (p.get("added") or cutoff) >= cutoff], old


def flags_for(p: dict, known_hops: set) -> list[str]:
    flags = []
    hops = p.get("hops") or []
    style, name = p.get("style") or "", p.get("name") or ""
    if not hops:
        flags.append("NO_HOPS")
    if any(h not in known_hops and h not in ac.KNOWN_UNRESOLVED_HOPS for h in hops):
        flags.append("UNKNOWN_HOP")
    if up.NON_BEER_STYLE_RX.search(" | ".join(x for x in (style, name) if x)):
        flags.append("NON_BEER?")
    if sc.classify_style(style, name)[1] == sc.FALLBACK:
        flags.append("OTHER_BEER")
    if not style.strip():
        flags.append("NO_STYLE")
    if len(hops) >= MANY_HOPS and not sc.SET_NAME_RE.search(name):
        flags.append("MANY_HOPS")
    return flags


def line(p: dict) -> str:
    return (f"{p['id']} | {p.get('brewery', '')} | {p['name'][:46]} | {p.get('style', '')!r} {p.get('abv', '')} | "
            f"hops: {', '.join(p.get('hops') or []) or '-'} | {p.get('source', '')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=3, help="何日前までに登録された商品を出すか(既定3。自動タスクが数日止まっても取りこぼさない余裕)")
    ap.add_argument("--json", help="結果をJSONで書き出す先")
    ap.add_argument("--all", action="store_true", help="過去分の取り込み(登録日が古い商品)も一覧に出す")
    args = ap.parse_args()
    current = json.loads((ROOT / DATA_REL).read_text(encoding="utf-8"))["products"]
    base = base_commit(args.days)
    if base is None:
        print(f"!! {args.days}日前より前のコミットが見つからない(履歴が浅い?)。何が新しいか判断できない", file=sys.stderr)
        sys.exit(2)
    new = new_products(products_at(base), current)
    old = []
    if not args.all:
        new, old = split_backfill(new, date.today(), args.days)
    known = up.known_hop_names()
    flagged = [(p, flags_for(p, known)) for p in new]
    print(f"直近{args.days}日に登録された商品: {len(new)}件 (基準コミット {base[:8]}、現在の登録 {len(current)}件)")
    if old:
        print(f"(ほかに、登録日が{args.days + OLD_DAYS}日より前の{len(old)}件は過去分の取り込みなので出さない。--all で全件)")
    with_flags = [(p, f) for p, f in flagged if f]
    print(f"\n--- 旗の付いた商品 {len(with_flags)}件(先に見る) ---")
    for p, f in with_flags:
        print(f"[{', '.join(f)}] {line(p)}")
        desc = (p.get("description") or "").replace("\n", " ")
        if desc:
            print(f"     説明: {desc[:DESC_EXCERPT]}{'...' if len(desc) > DESC_EXCERPT else ''}")
    plain = [p for p, f in flagged if not f]
    print(f"\n--- 旗の無い商品 {len(plain)}件(ホップの抽出が説明文と合っているかは目で見る) ---")
    for p in plain[:PLAIN_LIMIT]:
        print("  " + line(p))
    if len(plain) > PLAIN_LIMIT:
        print(f"  ... ほか{len(plain) - PLAIN_LIMIT}件(--json で全件)")
    if args.json:
        Path(args.json).write_text(json.dumps(
            {"days": args.days, "base_commit": base, "count": len(new), "omitted_old": len(old),
             "products": [{**p, "flags": f} for p, f in flagged]}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n(詳細JSON: {args.json})")


if __name__ == "__main__":
    main()
