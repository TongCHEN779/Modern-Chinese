#!/usr/bin/env python3
"""按版面找章/篇标题：页上部的大字号框（高≥HMIN，y<Y）。竖排标题常被识别成逐字碎片，按 x 自左向右拼回。
只输出 页码 → 标题候选，不输出正文。用法：kawabata_titles.py <含 json/ 的文件夹> [起页 止页] [--hmin 75]
"""
import json
import sys
from pathlib import Path

args = sys.argv[1:]
hmin = 75
if "--hmin" in args:
    i = args.index("--hmin"); hmin = int(args[i + 1]); del args[i:i + 2]
src = Path(args[0])
lo, hi = (int(args[1]), int(args[2])) if len(args) >= 3 else (1, 99999)
for f in sorted((src / "json").glob("p*.json")):
    p = int(f.stem[1:])
    if not lo <= p <= hi:
        continue
    j = json.load(open(f))
    big = [(b[0], b[1], b[3] - b[1], t.strip()) for t, b in zip(j["texts"], j["boxes"]) if b[1] < j["H"] * 0.4 and b[3] - b[1] >= hmin and t.strip()]
    big.sort(key=lambda x: (round(x[1] / 60), x[0]))
    t = "".join(x[3] for x in big) if all(len(x[3]) <= 2 for x in big) else " | ".join(x[3] for x in big)
    if big and len(t) <= 14 and not any(c in t for c in "，。！？”“"):
        print(p, t)
