"""
新しいブルワリー(Shopify以外)の収集先の下見(README_MIGRATION.md「新しい収集先の追加チェックリスト」2)。
指定したURLを1.5秒間隔で順に取得し、状態(HTTPコード・サイズ・サーバー・ボット確認の有無)を表示し、本文を probe_out/ に保存する
(ワークフロー probe-urls.yml が artifact にする)。何も登録しない・何も書き換えない。

使い方(GitHub上で実行する。大量のページを手元のPCから取ると、サイトのレート制限/ボット確認で止められることがある):
    gh workflow run probe-urls.yml -f urls="https://example.com/beers/ https://example.com/wp-json/wp/v2/types"
    gh run download <id> -n probe-urls -D <出力先>   # probe_out/index.tsv と本文(NNN.body)を手元で解析する。サイトへの再アクセスは要らない

守ること: ①正直なUser-Agent(なりすまし・ブラウザ偽装はしない) ②1.5秒より短い間隔にしない ③ボット確認(403 challenge/429)に当たったら
そのサイトは止めて報告する(突破しない) ④1回の上限は MAX_URLS 件 ⑤https以外・IPアドレス直指定・localhostは取らない
"""
import ipaddress
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit, urlunsplit
from urllib.request import Request, urlopen

USER_AGENT = "Mozilla/5.0 (compatible; HopTrackerBot/1.0; +https://github.com/)"  # update_products.USER_AGENT と同じ
MIN_DELAY = 1.5
MAX_URLS = 400
TIMEOUT = 30
OUT_DIR = Path(__file__).parent.parent / "probe_out"


def parse_urls(text: str) -> list[str]:
    """空白・改行区切りのURLを、重複を除いて出現順に返す。カンマでは区切らない(WordPress REST の `_fields=id,slug,date` のように、
    URLの中にカンマが入る。2026-12-17、カンマで割って REST のURLが壊れた実例)。"""
    seen, out = set(), []
    for u in re.split(r"\s+", text or ""):
        u = u.strip()
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def check_url(url: str) -> str:
    """取ってよいURLか。ダメなら理由、よければ空文字。"""
    parts = urlsplit(url)
    if parts.scheme != "https":
        return "only https URLs are fetched"
    host = (parts.hostname or "").lower()
    if not host or host == "localhost" or host.endswith(".localhost") or host.endswith(".local") or host.endswith(".internal"):
        return "local hosts are not fetched"
    try:
        ipaddress.ip_address(host)
        return "IP-address hosts are not fetched"
    except ValueError:
        pass
    return ""


def fetch(url: str) -> dict:
    """1回だけ取得する(再試行しない)。{status, bytes, ctype, server, mitigated, body, error}"""
    parts = urlsplit(url)
    safe = urlunsplit((parts.scheme, parts.netloc, quote(parts.path, safe="/%"), parts.query, ""))  # 日本語のパスをパーセントエンコード
    req = Request(safe, headers={"User-Agent": USER_AGENT, "Accept-Language": "ja,en;q=0.8"})
    try:
        with urlopen(req, timeout=TIMEOUT) as r:
            body = r.read()
            h = {k.lower(): v for k, v in r.headers.items()}
            return {"status": r.status, "bytes": len(body), "ctype": h.get("content-type", ""), "server": h.get("server", ""),
                    "mitigated": h.get("cf-mitigated", ""), "body": body, "error": ""}
    except HTTPError as e:
        h = {k.lower(): v for k, v in e.headers.items()}
        return {"status": e.code, "bytes": 0, "ctype": h.get("content-type", ""), "server": h.get("server", ""),
                "mitigated": h.get("cf-mitigated", ""), "body": b"", "error": f"HTTP {e.code}"}
    except (URLError, TimeoutError, OSError) as e:
        return {"status": 0, "bytes": 0, "ctype": "", "server": "", "mitigated": "", "body": b"", "error": f"{type(e).__name__}: {e}"}


def main():
    urls = parse_urls(" ".join(sys.argv[1:]) if len(sys.argv) > 1 else os.environ.get("URLS", ""))
    if not urls:
        sys.exit("usage: probe_urls.py URL [URL ...]   (or URLS env)")
    if len(urls) > MAX_URLS:
        sys.exit(f"too many URLs ({len(urls)} > {MAX_URLS}); split them into several runs")
    delay = max(float(os.environ.get("DELAY") or MIN_DELAY), MIN_DELAY)
    OUT_DIR.mkdir(exist_ok=True)
    rows = []
    blocked_hosts: set[str] = set()
    for i, url in enumerate(urls, 1):
        why = check_url(url)
        host = urlsplit(url).hostname or ""
        if why:
            res = {"status": 0, "bytes": 0, "ctype": "", "server": "", "mitigated": "", "body": b"", "error": why}
        elif host in blocked_hosts:
            res = {"status": 0, "bytes": 0, "ctype": "", "server": "", "mitigated": "", "body": b"",
                   "error": "skipped: this host answered with a bot check / rate limit earlier in the run (not bypassed)"}
        else:
            if rows:
                time.sleep(delay)
            res = fetch(url)
            if res["status"] == 429 or res["mitigated"] or res["status"] == 403:
                blocked_hosts.add(host)  # ボット確認/レート制限に当たったホストは、この回はもう取らない(突破しない)
        name = f"{i:03d}.body"
        if res["body"]:
            (OUT_DIR / name).write_bytes(res["body"])
        rows.append((i, url, res["status"], res["bytes"], res["ctype"], res["server"], res["mitigated"], res["error"], name if res["body"] else ""))
        print(f"[{i:03d}] {res['status'] or 'ERR'} {res['bytes']:>8} bytes  {url}  server={res['server']} cf-mitigated={res['mitigated'] or '-'} {res['error']}")
    with open(OUT_DIR / "index.tsv", "w", encoding="utf-8") as f:
        f.write("n\turl\tstatus\tbytes\tcontent_type\tserver\tcf_mitigated\terror\tfile\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    ok = sum(1 for r in rows if r[2] == 200)
    print(f"\n{ok}/{len(rows)} URL(s) answered 200. Bodies are in probe_out/ (index.tsv lists them).")


if __name__ == "__main__":
    main()
