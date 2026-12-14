#!/usr/bin/env python3
"""版面标题：整页内高度≥hmin 的短文本框（大字号），每个单独列出（一页可有多篇）。只输出 页:标题 与标题框高度。
用法：kawabata_titles2.py <含 json/ 的文件夹> 起页 止页 [hmin]"""
import json, sys
from pathlib import Path
src, lo, hi = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
hmin = int(sys.argv[4]) if len(sys.argv) > 4 else 70
out = []
for f in sorted((src / "json").glob("p*.json")):
    p = int(f.stem[1:])
    if not lo <= p <= hi: continue
    j = json.load(open(f))
    for t, b in zip(j["texts"], j["boxes"]):
        t = t.strip()
        if b[3] - b[1] >= hmin and 1 <= len(t) <= 16 and not any(c in t for c in "，。！？”“") and not t.isdigit():
            out.append(f"{p}:{t}({b[3]-b[1]})")
print(" ".join(out))
