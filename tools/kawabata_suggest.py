#!/usr/bin/env python3
"""由版面大字框给出 --at 建议：把同一行的 1~2 字碎片按 x 拼成标题，3 字以上的框独立成标题；每页只输出标题与页码。
用法：kawabata_suggest.py <含 json/ 的文件夹> 起页 止页 [hmin=70]"""
import json, re, sys
from pathlib import Path
src, lo, hi = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
hmin = int(sys.argv[4]) if len(sys.argv) > 4 else 70
res = []
for f in sorted((src / "json").glob("p*.json")):
    p = int(f.stem[1:])
    if not lo <= p <= hi: continue
    j = json.load(open(f))
    bx = [(t.strip(), b) for t, b in zip(j["texts"], j["boxes"]) if b[3] - b[1] >= hmin and t.strip() and not t.strip().isdigit() and "说：" not in t and not re.search(r"[，。！？”“]", t)]
    if not bx: continue
    short = sorted([x for x in bx if len(x[0]) <= 2], key=lambda x: (round(x[1][1] / 70), x[1][0]))
    longs = [x for x in bx if len(x[0]) > 2]
    parts = ["".join(x[0] for x in short)] if short else []
    parts += [x[0] for x in longs]
    res.append(f"{p}:{'/'.join(q for q in parts if q)}")
print(",".join(res))
