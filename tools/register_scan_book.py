#!/usr/bin/env python3
"""据 sources/<slug>/meta.json 在 build.py 登记扫描整理的书（_scan_spec、BOOK_INTRO、INITIAL），幂等。
用法：python3 tools/register_scan_book.py <slug> [<slug> ...]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(slugs):
    p = ROOT / "build.py"
    s = p.read_text(encoding="utf8")
    for slug in slugs:
        m = json.loads((ROOT / f"sources/{slug}/meta.json").read_text(encoding="utf8"))
        if f'"{slug}": _scan_spec(' in s:
            print("已登记", slug)
            continue
        a = '    "bnbz_100": _scan_spec("bnbz_100", "尘埃落定", "阿来 著"),\n'
        assert a in s
        s = s.replace(a, a + f'    "{slug}": _scan_spec("{slug}", {json.dumps(m["title"], ensure_ascii=False)}, {json.dumps(m["author"], ensure_ascii=False)}),\n', 1)
        i = s.index('    "bnbz_100": "')
        j = s.index("\n", i) + 1
        s = s[:j] + f'    "{slug}": {json.dumps(m["intro"], ensure_ascii=False)},\n' + s[j:]
        c = m["title"].lstrip("《")[0]
        k = s.index("INITIAL = {")
        e = s.index("\n", k) + 1
        if f'INITIAL.setdefault("{c}"' not in s and f'"{c}": "' not in s[k:e]:
            s = s[:e] + f'INITIAL.setdefault("{c}", "{m["initial"]}")\n' + s[e:]
        print("登记", slug, m["title"])
    p.write_text(s, encoding="utf8")


main(sys.argv[1:])
