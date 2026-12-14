#!/usr/bin/env python3
"""《人文与社会译丛》第 8、9、10 册的预处理：缩进不深、但字号较小的块引文（整块左缘缩进约一个字号、字号小于正文），
kawabata_stage 的 --quote-block/--quote-indent 认不出来。这里按版面几何找出这样的块，把 OCR/mingzhu/src/<册>/json/ 里这些行的左缘右移 150，
让后续流程当作引文。引文只由版面判定（相邻 ≥2 行、字号 ≤0.97 正文、左缘比版心左缘缩进 55~130 且彼此对齐）。
先跑 mingzhu_clean.py，再跑本脚本，再跑 mingzhu_jobs.py。用法：python3 tools/renwen_prep_08_09_10.py "10、文化生产：媒体与都市艺术" 12 186"""
import json
import statistics
import sys

CL = "/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/"
SRC = "/Users/tchen/Documents/Python/OCR/mingzhu/src/"
SHIFT = 150


def blocks(j):
    T, B = j["texts"], j["boxes"]
    bx = [(t, b) for t, b in zip(T, B) if len(t) >= 10 and b[1] < 2250]
    if len(bx) < 6:
        return []
    med = statistics.median(b[3] - b[1] for _, b in bx)
    xs = sorted(b[0] for _, b in bx)
    Lm = xs[len(xs) // 5]
    lg = [b[2] for t, b in bx if len(t) >= 24]
    if not lg:
        return []
    R = statistics.median(lg)
    n = len(T)
    seed = [(B[i][3] - B[i][1]) <= 0.97 * med and Lm + 55 <= B[i][0] <= Lm + 130 and B[i][2] > R - 50 and len(T[i]) >= 27 and B[i][1] < 2250 for i in range(n)]
    out, i = [], 0
    while i < n:
        if seed[i] and i + 1 < n and seed[i + 1] and abs(B[i][0] - B[i + 1][0]) <= 15:
            k = i
            while k + 1 < n and seed[k + 1] and abs(B[k + 1][0] - B[i][0]) <= 15:
                k += 1
            x0 = statistics.median(B[x][0] for x in range(i, k + 1))
            def full(x):
                return 0 <= x < n and (B[x][3] - B[x][1]) <= 1.0 * med and abs(B[x][0] - x0) <= 15 and B[x][2] <= R + 5 and len(T[x]) >= 27 and B[x][1] < 2250
            def last(x):
                return 0 <= x < n and (B[x][3] - B[x][1]) <= 1.12 * med and abs(B[x][0] - x0) <= 15 and B[x][2] < R - 100 and len(T[x]) >= 2 and B[x][1] < 2250
            lo, hi = i, k
            while full(lo - 1):
                lo -= 1
            while full(hi + 1):
                hi += 1
            if last(hi + 1):
                hi += 1
            out.append((lo, hi))
            i = hi + 1
        else:
            i += 1
    return out


def main():
    folder, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    tot = 0
    import os
    import shutil
    sj = f"{SRC}{folder}/json"
    if os.path.islink(sj):      # src 里的 json 是指向 cluster 原始扫描数据的符号链接：换成副本，绝不能写穿到原始数据
        os.unlink(sj)
        shutil.copytree(f"{CL}{folder}/json", sj)
    for p in range(a, b + 1):
        try:
            j = json.load(open(f"{CL}{folder}/json/p{p:04d}.json"))      # 总是从原始数据算，重复运行结果一致
        except FileNotFoundError:
            continue
        bl = blocks(j)
        if not bl:
            continue
        for lo, hi in bl:
            for x in range(lo, hi + 1):
                j["boxes"][x][0] += SHIFT
            tot += hi - lo + 1
        json.dump(j, open(f"{SRC}{folder}/json/p{p:04d}.json", "w"), ensure_ascii=False)
        print(f"p{p}: {len(bl)} 块，行 {[(lo, hi) for lo, hi in bl]}")
    print("共", tot, "行")


if __name__ == "__main__":
    main()
