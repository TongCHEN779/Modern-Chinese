#!/usr/bin/env python3
"""《英国工人阶级的形成》(丛书第 8 册) 的预处理：OCR 的 full.txt 把页脚注并进正文段、块引文（左右各缩进约 90px）也混在正文里，
kawabata_stage 无法分开。这里按 json 版面几何重建 OCR/mingzhu/src/8、英国工人阶级的形成/full.txt：
  - 页脚注区（页面下部连续的小字号行）整块摘出；注首行以圈号开头且正文里有同号圈号的才保留为脚注（按正文圈号顺序），其余的丢弃（OCR 丢了注号，无法对应）；
    跨页的注（页首不缩进的小字行）并入上页最后一条注。
  - 块引文（版心内缩、左缘比正文缩进 60~130px、右缘比版心右缘内缩 ≥55px 的相邻行）合成一个段，并把 src/json 里这些行右移 150px，
    让 kawabata_stage 的 --quote-block 当作引文。
  - 正文按“上一行写满版心、本行不缩进”接续成段。
先跑 mingzhu_clean.py，再跑本脚本，再跑 mingzhu_jobs.py。不改 cluster 里的原始数据。用法：python3 tools/renwen_prep_08.py"""
import json
import os
import re
import shutil
import statistics

CL = "/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/8、英国工人阶级的形成/"
SRC = "/Users/tchen/Documents/Python/OCR/mingzhu/src/8、英国工人阶级的形成/"
PAGES = list(range(7, 14)) + list(range(18, 999))
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
SHIFT = 150
SUBRX = re.compile(r"^\d{1,2}\s*[.．]\s*[一-龥]")


def join(a, b):
    return a + (" " if a and b and re.match(r"[A-Za-z0-9.,]", a[-1]) and re.match(r"[A-Za-z0-9(]", b[0]) else "") + b


def left_margin(ws):
    ls = sorted(x for x in ws)
    return next((x for x in ls if sum(1 for y in ls if x - 12 <= y <= x + 24) >= 4), ls[0])


def build(j):
    """返回 (正文段[(类型,文本)], 注[{'v','txt','cont'}], 引文框下标集合, 摘要)"""
    items = [(t.strip(), list(b)) for t, b in zip(j["texts"], j["boxes"]) if t.strip()]
    items.sort(key=lambda x: (round(x[1][1] / 14), x[1][0]))
    n = len(items)
    if n == 0:
        return [], [], {}, None
    hs = [b[3] - b[1] for t, b in items if len(t) >= 15] or [b[3] - b[1] for t, b in items]
    med = statistics.median(hs)
    wide = [(t, b) for t, b in items if b[2] - b[0] > 700 and len(t) >= 15 and (b[3] - b[1]) >= 0.9 * med]
    if len(wide) >= 3:
        L = left_margin([b[0] for t, b in wide])
        xs = sorted(b[2] for t, b in wide)
        R = xs[int(0.9 * (len(xs) - 1))]
    else:
        L = min(b[0] for t, b in items)
        R = max(b[2] for t, b in items)
    dig = [bool(re.fullmatch(r"[\d\s]+", t)) for t, b in items]
    H = j.get("H", 2587)
    # 脚注区：页面下部连续的小字号行
    z = n
    nd = [i for i in range(n) if not dig[i]]
    for k, i in enumerate(nd):
        t, b = items[i]
        h = b[3] - b[1]
        later = [items[x][1][3] - items[x][1][1] for x in nd[k + 1:]]
        if h <= 0.88 * med and b[1] > 0.45 * H and all(x <= 0.97 * med for x in later) and (not later or statistics.mean(later) <= 0.9 * med):
            z = i
            break
    body = [i for i in range(z) if True]
    zone = [i for i in range(z, n) if not dig[i]]
    # 引文框
    cand = []
    for i in body:
        t, b = items[i]
        h = b[3] - b[1]
        ind = b[0] - L
        cand.append(60 <= ind <= 130 and (R - b[2]) >= 55 and h >= 0.9 * med and not dig[i] and h < 1.25 * med and b[1] > 300)
    qb = set()
    i = 0
    while i < len(body):
        if cand[i]:
            k = i
            while k + 1 < len(body) and cand[k + 1] and abs(items[body[k + 1]][1][0] - items[body[i]][1][0]) <= 40:
                k += 1
            run = range(i, k + 1)
            if k > i or (55 <= R - items[body[i]][1][2] <= 140):
                qb |= {body[x] for x in run}
            i = k + 1
        else:
            i += 1
    # 正文段
    paras = []      # (类型 'b'/'q'/'t'/'d', 文本, 首框下标)
    cur = None
    prev_full = False
    prev_i = None
    for i in body:
        t, b = items[i]
        h = b[3] - b[1]
        if dig[i]:
            cur = None
            paras.append(("d", t, i))
            prev_full = False
            continue
        is_title = h >= 1.2 * med or re.match(r"^第.{1,3}[章部]", t) or (SUBRX.match(t) and len(t) <= 22 and not re.search(r"[，。；！？]", t))
        if is_title:
            paras.append(("t", t, i))
            cur = None
            prev_full = False
            continue
        if i in qb:
            if cur is not None and cur[0] == "q" and b[0] < cur[3] + 35 and prev_i is not None and prev_i in qb:
                cur[1] = join(cur[1], t)
            else:
                cur = ["q", t, i, b[0]]
                paras.append(cur)
            prev_full = False
            prev_i = i
            continue
        full = b[2] >= R - 70
        if cur is not None and cur[0] == "b" and prev_full and b[0] < L + 40 and prev_i is not None and prev_i not in qb:
            cur[1] = join(cur[1], t)
        else:
            cur = ["b", t, i, b[0]]
            paras.append(cur)
        prev_full = full
        prev_i = i
    out = [(p[0], p[1], p[2]) for p in paras]
    # 注
    notes = []
    for i in zone:
        t, b = items[i]
        start = b[0] >= L + 35
        if start or not notes and False:
            m = t[0] in CIRC
            notes.append({"v": CIRC.index(t[0]) + 1 if m else None, "txt": t[1:].strip() if m else t, "cont": False})
        else:
            if notes:
                notes[-1]["txt"] = join(notes[-1]["txt"], t)
            else:
                notes.append({"v": None, "txt": t, "cont": True})
    return out, notes, {"items": items, "qb": qb, "L": L, "R": R, "z": z}, (med, L, R, z, n)


def main():
    sj = SRC + "json"
    if os.path.islink(sj):
        os.unlink(sj)
        shutil.copytree(CL + "json", sj)
    orig = open(CL + "full.txt", encoding="utf8").read() if False else open(SRC + "full.txt", encoding="utf8").read()
    if not os.path.exists(SRC + "full.orig.txt"):
        open(SRC + "full.orig.txt", "w", encoding="utf8").write(orig)
    orig = open(SRC + "full.orig.txt", encoding="utf8").read()
    pg = {int(m.group(1)): m.group(2) for m in re.finditer(r"\[p(\d+)\]\n(.*?)(?=\n\[p|\Z)", orig, re.S)}
    res = {}
    for p in PAGES:
        try:
            j = json.load(open(f"{CL}json/p{p:04d}.json"))
        except FileNotFoundError:
            continue
        res[p] = (j, build(j))
    # 跨页注：页首不缩进的小字行并入上一页最后一条注
    last = None
    for p in PAGES:
        if p not in res:
            continue
        paras, notes, info, _ = res[p][1]
        if notes and notes[0]["cont"]:
            c = notes.pop(0)
            if last is not None:
                last["txt"] = join(last["txt"], c["txt"])
        last = notes[-1] if notes else last
    stat = {"页": 0, "注行": 0, "保留注": 0, "引文行": 0}
    outpg = dict(pg)
    for p, (j, (paras, notes, info, _)) in res.items():
        if info is None or not info:
            continue
        stat["页"] += 1
        items, qb, L, R = info["items"], info["qb"], info["L"], info["R"]
        bodytxt = "\n".join(t for k, t, i in paras)
        marks = [c for c in re.findall(f"[{CIRC}]", bodytxt)]
        keep = []
        used = set()
        for nt in notes:
            stat["注行"] += 1
            if nt["v"] and nt["v"] not in used and CIRC[nt["v"] - 1] in bodytxt:
                keep.append(nt)
                used.add(nt["v"])
        # 注按正文里圈号出现的先后排序
        pos = {}
        for m in re.finditer(f"[{CIRC}]", bodytxt):
            pos.setdefault(CIRC.index(m.group(0)) + 1, m.start())
        keep.sort(key=lambda x: pos[x["v"]])
        kv = {x["v"] for x in keep}
        stat["保留注"] += len(keep)
        lines = []
        for k, t, i in paras:
            t = re.sub(f"[{CIRC}]", lambda m: m.group(0) if CIRC.index(m.group(0)) + 1 in kv else "", t)
            lines.append(t)
        # 保留的圈号在正文里的重复出现只留第一次
        seen = set()
        def dedup(t):
            def r(m):
                v = CIRC.index(m.group(0)) + 1
                if v in seen:
                    return ""
                seen.add(v)
                return m.group(0)
            return re.sub(f"[{CIRC}]", r, t)
        lines = [dedup(t) for t in lines]
        lines += [CIRC[x["v"] - 1] + x["txt"] for x in keep]
        outpg[p] = "\n".join(lines)
        # json：引文行右移（整行 +SHIFT；每段最后一行右缘不动，免得被当作写满版心而吞掉下一段）
        qs = sorted(qb)
        if qs:
            # 对应到原始 json 的框：按文本+坐标匹配
            idx = {}
            for x, (t, b) in enumerate(zip(j["texts"], j["boxes"])):
                idx[(t.strip(), tuple(b))] = x
            runs, cur = [], []
            for i in qs:
                if cur and i - cur[-1] == 1:
                    cur.append(i)
                else:
                    if cur:
                        runs.append(cur)
                    cur = [i]
            if cur:
                runs.append(cur)
            for r in runs:
                for pos_, i in enumerate(r):
                    t, b = items[i]
                    x = idx.get((t, tuple(j["boxes"][0])), None)
                    for xx, (tt, bb) in enumerate(zip(j["texts"], j["boxes"])):
                        if tt.strip() == t and bb[0] == b[0] and bb[1] == b[1]:
                            bb[0] += SHIFT
                            bb[2] = min(bb[2] + SHIFT, R - 100) if pos_ == len(r) - 1 else bb[2] + SHIFT
                            break
                    stat["引文行"] += 1
        json.dump(j, open(f"{SRC}json/p{p:04d}.json", "w"), ensure_ascii=False)
    with open(SRC + "full.txt", "w", encoding="utf8") as f:
        for p in sorted(outpg):
            f.write(f"[p{p:04d}]\n{outpg[p]}\n")
    print(stat)


if __name__ == "__main__":
    main()
