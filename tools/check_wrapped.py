#!/usr/bin/env python3
"""检查 src/<slug> 里有没有“逐版面行成段”的断行（宽度不一的短段）。新书构建后必跑：

  python3 tools/check_wrapped.py [slug ...]     # 缺省检查 git 里有改动的 sources/ 下的书，无改动则全部

判据：连续 3 行以上、12–45 字、不以句末标点收尾的 原： 行。
诗、表格、目录也会命中，需人工判断；非诗文的命中应在 build_*.py 里调用 textfix.merge_wrapped / join_full。
只输出页号和行号，不输出正文。有命中时退出码为 1。
"""
import glob
import re
import subprocess
import sys

END = re.compile(r"[。！？”’」』…）)；：.!?\"》—]$")


def check(slug):
    hits = []
    for f in sorted(glob.glob(f"sources/{slug}/text/*/*.txt")):
        page = f.split("/")[3]
        L = [l.rstrip("\n") for l in open(f, encoding="utf8")]
        run = 0
        for i, l in enumerate(L + ["#"]):
            if l.startswith("原：") and not l.startswith("原：〔") and 12 <= len(l) - 2 <= 45 and not END.search(l):
                run += 1
            else:
                if run >= 3:
                    hits.append((page, i - run + 1, run))
                run = 0
    return hits


def main():
    slugs = sys.argv[1:]
    if not slugs:
        out = subprocess.run(["git", "status", "--short", "sources"], capture_output=True, text=True).stdout
        slugs = sorted({l.split("/")[1] for l in out.splitlines() if "/" in l})
        slugs = slugs or sorted(x.split("/")[1] for x in glob.glob("sources/*/text/"))
    bad = 0
    for s in slugs:
        h = check(s)
        n = sum(r for _, _, r in h)
        print(f"{s}: " + (f"{len(h)} 处 {n} 行  例：" + ", ".join(f"{p}:{i}×{r}" for p, i, r in h[:6]) if h else "OK"))
        bad += bool(h)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
