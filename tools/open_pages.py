"""版面判定篇首页：篇首页正文起点比普通页靠下，且上方有大字标题。用法：open_pages.py <OCR 目录> [起页 止页]"""
import json, glob, statistics as st, sys


def openers(d, a=1, b=10**6, drop=120):
    n = len(glob.glob(d + "/json/p*.json"))
    pg = {}
    for p in range(max(a, 1), min(b, n) + 1):
        try:
            j = json.load(open(f"{d}/json/p{p:04d}.json"))
        except Exception:
            continue
        bx = sorted(zip(j["boxes"], j["texts"]), key=lambda x: x[0][1])
        if bx:
            pg[p] = bx
    base = st.median(bx[0][0][1] for bx in pg.values())
    out = []
    for p, bx in pg.items():
        if bx[0][0][1] >= base + drop:
            med = st.median(x[3] - x[1] for x, _ in bx)
            top = [t.strip() for x, t in bx if x[3] - x[1] >= 1.15 * med and x[1] < bx[0][0][1] + 250][:3]
            out.append((p, "/".join(top) or "?" + bx[0][1].strip()[:10]))
    return out


if __name__ == "__main__":
    d = sys.argv[1]
    a = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    b = int(sys.argv[3]) if len(sys.argv) > 3 else 10**6
    print(" ".join(f"{p}:{t}" for p, t in openers(d, a, b)))
