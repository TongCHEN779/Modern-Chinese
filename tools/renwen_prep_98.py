#!/usr/bin/env python3
"""《马基雅维里时刻》(人文与社会译丛 98 号) 的预处理：OCR 的 full.txt 把页脚注（阿拉伯数字编号、小字或同字号、首行缩进约 35px）并进正文段，
kawabata_stage 无法分开。这里按 json 版面几何重建 OCR/mingzhu/src/98、…·x/full.txt：
  - 正文行按“上一行写满版心、本行不缩进”接续成段（块引文的首行深缩进、续行浅缩进，接续规则同 kawabata_stage 的 --quote-block）。
  - 页脚注区：从页下部第一个“以 1～3 位数字起首、缩进 20～52px、且该数字作为角标出现在前文”的行起，到页尾；注首行的数字编号改写成 ①②…（按页内顺序），
    正文里对应的数字角标（按先后依次在文中找）改写成同号圈号；找不到角标的注丢弃（OCR 丢了角标），跨页续注不处理。
  - json 坐标按比例放大到宽 1764（kawabata_stage 的阈值按此定）。
先跑 mingzhu_clean.py（建 OCR/mingzhu/src/98、…），再跑本脚本（建 98、…·x，并写 prep.done，之后 mingzhu_jobs 不再覆盖），再跑 mingzhu_jobs.py。
只在本机运行，文本不经过 Claude，只打印页数、条数等统计。不改 cluster 里的原始数据。用法：python3 tools/renwen_prep_98.py"""
import json
import re
from pathlib import Path

NAME = "98、马基雅维里时刻：佛罗伦萨政治思想和大西洋共和主义传统"
CL = Path("/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛") / NAME
DST = Path("/Users/tchen/Documents/Python/OCR/mingzhu/src") / (NAME + "·x")
PAGES = range(6, 627)
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
TARGET = 1764
D = "零一二三四五六七八九"
CJK = "一-鿿"


def cn(n):
    if n < 10:
        return D[n]
    if n < 20:
        return "十" + (D[n - 10] if n > 10 else "")
    if n < 100:
        return D[n // 10] + "十" + (D[n % 10] if n % 10 else "")
    return str(n)


def join(a, b):
    return a + (" " if a and b and re.match(r"[A-Za-z0-9.,;:)]", a[-1]) and re.match(r"[A-Za-z0-9(]", b[0]) else "") + b


def left_margin(xs):
    ls = sorted(xs)
    return next((x for x in ls if sum(1 for y in ls if x - 12 <= y <= x + 24) >= 4), ls[0])


SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹"


def find_marker(text, n, start):
    """正文里数字角标 n 的位置与长度：ASCII 数字（前一字是汉字或标点、后一字不是年月日等），或上标数字字符（²）"""
    sup = "".join(SUP[int(d)] for d in str(n))
    best = None
    for m in re.finditer(rf"(?<!\d){n}(?!\d)|(?<![{SUP}]){sup}(?![{SUP}])", text):
        if m.start() < start:
            continue
        pv = text[m.start() - 1] if m.start() else ""
        nx = text[m.end()] if m.end() < len(text) else ""
        if m.group(0) == str(n):
            if not pv or not re.match(rf"[{CJK}。！？”’）)，、；：…—」』》]", pv):
                continue
            if pv == "第" or (nx and re.match(r"[年月日世纪%‰.．\-/章节部卷篇页条款项号个次种位名人]", nx)):
                continue
        return m.start(), len(m.group(0))
    return None


def build_page(j):
    W, H = j["W"], j["H"]
    items = [(t.strip(), list(b)) for t, b in zip(j["texts"], j["boxes"]) if t.strip()]
    if not items:
        return [], {}
    items.sort(key=lambda x: (x[1][1], x[1][0]))
    head, nums, flow, pnum = [], {}, [], []
    for t, b in items:
        cx, cy = (b[0] + b[2]) / 2 / W, (b[1] + b[3]) / 2 / H
        if re.fullmatch(r"[\d\s]{1,4}", t):
            if 0.3 < cx < 0.7 and cy < 0.8 and cy > 0.12 and re.fullmatch(r"\d{1,2}", t) and 1 <= int(t) <= 80:
                flow.append((cn(int(t)), b, "num"))
            else:
                pnum.append(t)
            continue
        if b[1] < 0.14 * H:
            head.append(t)
            continue
        flow.append((t, b, "b"))
    long_ = [(t, b) for t, b, k in flow if len(t) >= 25 and 0.15 * H < b[1] < 0.92 * H]
    if len(long_) >= 4:
        L = left_margin([b[0] for t, b in long_])
        xs = sorted(b[2] for t, b in long_)
        R = xs[int(0.9 * (len(xs) - 1))]
    elif flow:
        L = min(b[0] for t, b, k in flow)
        R = max(b[2] for t, b, k in flow)
    else:
        return head + pnum, {}
    hs = sorted(b[3] - b[1] for t, b, k in flow if len(t) >= 15) or [30]
    med = hs[len(hs) // 2]
    # ---- 脚注区 ----
    z = None
    for i, (t, b, k) in enumerate(flow):      # 注的编号每页从 1 起：页下部第一个以“1”起首、缩进 20～52px 的行
        m = re.match(r"^(\d{1,3})(?!\d)", t)
        if k == "b" and m and int(m.group(1)) == 1 and b[1] > 0.45 * H and 20 <= b[0] - L <= 52:
            z = i
            break
    notes = []
    body = flow if z is None else flow[:z]
    if z is not None:
        for t, b, k in flow[z:]:
            m = re.match(r"^(\d{1,3})(?!\d)\s*(.*)$", t)
            if k == "b" and m and 20 <= b[0] - L <= 52 and int(m.group(1)) == (notes[-1][0] + 1 if notes else 1):
                notes.append([int(m.group(1)), m.group(2)])
            elif notes:
                notes[-1][1] = join(notes[-1][1], t)
    # ---- 正文成段 ----
    paras = []      # [文本, 类型 b/q/t/n, 首行缩进]
    cur, prev_full = None, False
    for t, b, k in body:
        ind = b[0] - L
        h = b[3] - b[1]
        if k == "num":
            paras.append([t, "n", 0]); cur, prev_full = None, False
            continue
        cen = abs((b[0] + b[2]) / 2 - (L + R) / 2) <= 0.08 * (R - L) and ind >= 45 and b[2] <= R - 45 and len(t) <= 40
        if cen or h >= 1.25 * med:
            paras.append([t, "t", ind]); cur, prev_full = None, False
            continue
        full = b[2] >= R - 30
        if cur is not None and prev_full and ((cur[1] == "b" and ind < 40) or (cur[1] == "q" and 31 <= ind <= 85)):
            cur[0] = join(cur[0], t)
        else:
            cur = [t, "q" if 90 <= ind <= 250 else "b", ind]
            paras.append(cur)
        prev_full = full
    # ---- 注号：圈号 ----
    out_notes, ci, pi, pos = [], 0, 0, 0
    for n, txt in notes:
        if ci >= len(CIRC):
            break
        found = None
        for pj in range(pi, len(paras)):
            if paras[pj][1] == "n":
                continue
            s = find_marker(paras[pj][0], n, pos if pj == pi else 0)
            if s is not None:
                found = (pj, s)
                break
        if found is None:
            continue
        pj, (s, ln) = found
        paras[pj][0] = paras[pj][0][:s] + CIRC[ci] + paras[pj][0][s + ln:]
        pi, pos = pj, s + 1
        out_notes.append(CIRC[ci] + txt)
        ci += 1
    lines = head + [p[0] for p in paras] + pnum + out_notes
    return lines, {"notes": len(notes), "kept": len(out_notes), "paras": len(paras), "q": sum(1 for p in paras if p[1] == "q"), "zone": z is not None}


def main():
    (DST / "json").mkdir(parents=True, exist_ok=True)
    k = TARGET / 1112
    st = {"页": 0, "有注页": 0, "注": 0, "保留注": 0, "q段": 0}
    miss = []
    with open(DST / "full.txt", "w", encoding="utf8") as f:
        for p in PAGES:
            fp = CL / "json" / f"p{p:04d}.json"
            if not fp.exists():
                continue
            j = json.load(open(fp, encoding="utf8"))
            lines, info = build_page(j)
            f.write(f"[p{p:04d}]\n" + "\n".join(lines) + ("\n" if lines else ""))
            st["页"] += 1
            if info.get("zone"):
                st["有注页"] += 1
            st["注"] += info.get("notes", 0)
            st["保留注"] += info.get("kept", 0)
            st["q段"] += info.get("q", 0)
            if info.get("notes", 0) > info.get("kept", 0):
                miss.append((p, info["notes"], info["kept"]))
            kk = k if j["W"] == 1112 else TARGET / j["W"]
            j["boxes"] = [[v * kk for v in b] for b in j["boxes"]]
            j["W"], j["H"] = TARGET, round(j["H"] * kk)
            json.dump(j, open(DST / "json" / fp.name, "w", encoding="utf8"), ensure_ascii=False)
    (DST / "prep.done").write_text("ok", encoding="utf8")
    print(st)
    print("丢注的页（页, 注数, 保留）:", miss[:60], "共", len(miss))


if __name__ == "__main__":
    main()
