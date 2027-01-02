"""版面辅助：按各册自己的段首缩进校准 kawabata_stage 的 --quote-indent。

小说的段首缩进（约两个字宽）若低于阈值，连续两个单行段落会被误当成缩进引文。真正的整块引文总比段首缩进更深，
所以阈值取“该册最常见的段首缩进 + 40 像素”（没有明显段首缩进的取 55）。只读 json 版面，不碰正文。
"""
import collections
import json
from pathlib import Path


def auto_quote_indent(src, a, b, default=55):
    c, n = collections.Counter(), 0
    step = max(1, (b - a) // 120)
    for p in range(a, b + 1, step):
        f = Path(src) / "json" / f"p{p:04d}.json"
        if not f.exists():
            continue
        j = json.load(open(f))
        v = [bx for t, bx in zip(j["texts"], j["boxes"]) if len(t.strip()) >= 6 and not (bx[3] - bx[1] > 150 and bx[3] - bx[1] > 2.5 * (bx[2] - bx[0]))]
        if len(v) < 6:
            continue
        L = min(bx[0] for bx in v)
        for bx in v:
            n += 1
            c[round((bx[0] - L) / 10) * 10] += 1
    if not n:
        return default
    cand = [(k, x) for k, x in c.items() if 25 <= k <= 200 and x >= 0.05 * n]
    if not cand:
        return default
    peak = max(cand, key=lambda kx: kx[1])[0]
    return max(default, peak + 40)
