#!/usr/bin/env python3
"""按 PDF 自带文字层里的编号行，补回/复核编号小标题。只加标题行、改编号行前缀、在编号处拆段。

用法：fill_textlayer.py <work> [--apply]
<work>/txt/*.json 为 {pdf, pages:[每页文字]}。输出不含正文。
"""
import bisect, collections, json, re, sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fill_numerals import (REPO, N, HZ, PARENT, TITLED, body, cn, find_gaps, heading, read, to_cn, token, files)

SKIP = {"sources/moyanzuopinji/text/p01/01.txt"}
SKIP_SLUG = {"renwenyushehui"}      # 文字层里的脚注号、公式号、页码混杂，认不准       # 已按文字层整篇重排
NUM = re.compile(rf"^\s*({N}|\d{{1,3}})\s*$")


def hz(s):
    return "".join(HZ.findall(s))


def pdf_marks(path):
    """文字层里独占一行的编号，带其后正文汉字。"""
    j = json.load(open(path))
    pages = [[l.strip() for l in p.split("\n") if l.strip()] for p in j["pages"]]
    if sum(1 for p in pages if len(hz("".join(p))) > 100) <= 0.5 * len(pages):
        return None
    off = collections.Counter()                      # 页码：数字与页序之差恒定
    for pn, p in enumerate(pages):
        for v in {int(l) for l in p if re.fullmatch(r"\d{1,4}", l)}:
            off[v - pn - 1] += 1
    folio = {o for o, c in off.items() if c >= max(8, 0.08 * len(pages))}
    edge = collections.Counter()
    for p in pages:
        for l in set(p[:2] + p[-2:]):
            k = re.sub(r"\d", "", l)
            if k:
                edge[k] += 1
    lines = []
    for pn, p in enumerate(pages):
        for i, l in enumerate(p):
            at_edge = i < 2 or i >= len(p) - 2
            k = re.sub(r"\d", "", l)
            if at_edge and k and edge[k] >= 5:      # 页眉页脚
                continue
            lines.append((pn + 1, l, at_edge))
    marks = []
    for i, (pn, l, at_edge) in enumerate(lines):
        m = NUM.match(l)
        tk = token(l)
        if m:
            g = m.group(1)
            if g.isdigit() and int(g) - pn in folio:      # 页码
                continue
            k, n = ("ar", int(g)) if g.isdigit() else ("cn", cn(g))
        elif tk and tk[0] in TITLED + ("pcn",) and len(l) <= 30 and l[-1] not in "。，；,;：:":
            k, n = tk
        else:
            continue
        if not n:
            continue
        nxt, q = "", i + 1
        while len(nxt) < 30 and q < len(lines):
            if not NUM.match(lines[q][1]):
                nxt += hz(lines[q][1])
            q += 1
        if len(nxt) >= 14:
            marks.append(dict(k=k, n=n, text=l, page=pn, nxt=nxt))
    return marks


class Doc:
    """正文文件的汉字流，偏移可回到 (行, 段内字符下标)。"""

    def __init__(self, f):
        self.L = read(f)
        self.starts, self.lines, parts, n = [], [], [], 0
        for j, l in enumerate(self.L):
            t = body(l)
            if t is None:
                continue
            h = hz(t)
            if h:
                self.starts.append(n)
                self.lines.append(j)
                parts.append(h)
                n += len(h)
        self.s = "".join(parts)

    def locate(self, off):
        i = bisect.bisect_right(self.starts, off) - 1
        j = self.lines[i]
        p = off - self.starts[i]
        t = self.L[j].split("：", 1)[1]
        idx = [x for x, c in enumerate(t) if HZ.match(c)]
        return j, p, idx[p], t


SHIFTS = (0, 4, 9, 14)


def find_in(args):
    """在一个正文文件里找各编号后面的文字。"""
    f, anchors = args
    d = Doc(f)
    hits = collections.defaultdict(list)
    for i in range(len(d.s) - 9):
        g = d.s[i:i + 10]
        if g in anchors:
            for mi, shift in anchors[g]:
                hits[mi].append((shift, i - shift))
    return f, dict(hits)


def place(d, hs, nxt):
    """两处以上锚点一致，或段首处一处锚点，才认定位置。返回 (行, 汉字下标, 字符下标)。"""
    c = collections.Counter(s for _, s in hs if s >= 0)
    if not c:
        return None
    by = sorted(c, key=lambda s: (-c[s], s))
    for s in by[:4]:
        for off in (s, s - 1, s + 1, s - 2, s + 2):
            if not 0 <= off < len(d.s):
                continue
            j, p, ci, t = d.locate(off)
            head = d.s[off:off + 6]
            same = sum(a == b for a, b in zip(head, nxt[:6]))
            if same < 4:
                continue
            if p:                                  # 段中：须在句子边界上，且不止一处锚点
                c0 = ci
                while c0 > 0 and t[c0 - 1] in "“‘（《—…\"'「『":
                    c0 -= 1
                prev = t[c0 - 1] if c0 else ""
                if c0 and (prev not in "。！？…”’）—.!?」』\"" or c[s] < 2 or same < 5):
                    continue
                ci = c0
            elif c[s] < 2 and same < 5:
                continue
            return j, p, ci
    return None


def has_heading(L, j, k, n):
    """第 j 行段首之前（紧邻的标题/空行/注）是否已有此号。"""
    q = j - 1
    while q >= 0 and (not L[q].strip() or heading(L[q]) or L[q].startswith(("注", "题解"))):
        h = heading(L[q])
        if h:
            tk = token(h[1])
            if tk and tk[1] == n:
                return q
        q -= 1
    b = body(L[q]) if q >= 0 else None
    if b is not None and token(b) == (k, n):
        return q
    return None


def style_of(L, j):
    """就近的编号标题：(前缀, 样式, 原文)。"""
    best = None
    for i, l in enumerate(L):
        h = heading(l)
        if h and not PARENT.match(h[1]) and token(h[1]):
            d = abs(i - j)
            if best is None or d < best[0]:
                best = (d, h[0], token(h[1])[0], h[1])
    return best[1:] if best else None


def second_pass(d, found, marks, seen):
    """已定位的 n-1 与 n+1 之间缺 n：在这一小段里用较短的片段再找。"""
    at = sorted(((d.starts[bisect.bisect_left(d.lines, j)] + p, m) for j, p, _, m in found), key=lambda x: x[0])
    for (o1, a), (o2, b) in zip(at, at[1:]):
        if a["pdf"] != b["pdf"] or not 1 < b["n"] - a["n"] <= 4 or a["k"] != b["k"]:
            continue
        for n in range(a["n"] + 1, b["n"]):
            for m in marks:
                if not (m["pdf"] == a["pdf"] and m["n"] == n and m["k"] == a["k"] and a["page"] <= m["page"] <= b["page"]):
                    continue
                seg = d.s[o1:o2 + 8]
                hs = [(sh, o1 + seg.index(g) - sh) for sh in range(0, 20, 2)
                      for g in [m["nxt"][sh:sh + 6]] if len(g) == 6 and seg.count(g) == 1]
                got = place(d, hs, m["nxt"])
                if got and (got[0], got[1], n) not in seen:
                    seen.add((got[0], got[1], n))
                    found.append((*got, m))
                    break


def in_sequence(L, pure):
    """只收放得进本节编号序列的：前小后大，且与前一号或后一号相连（文字层会把六认成八之类）。"""
    exist, cuts = [], []
    for i, l in enumerate(L):
        h = heading(l)
        if not h:
            continue
        t = None if PARENT.match(h[1]) else token(h[1])
        if t and t[0] in ("cn", "ar"):
            exist.append((i, t[1]))
        elif l.startswith("# "):
            cuts.append(i)
    ok = set()
    last = None                                   # (节号, 号)
    for i, x in enumerate(pure):
        j, p, n = x[0], x[1], x[3]["n"]
        sec = bisect.bisect_left(cuts, j)
        lo = cuts[sec - 1] if sec else -1
        hi = cuts[sec] if sec < len(cuts) else len(L)
        before = [(q, t) for q, t in exist if lo < q < j]
        after = [t for q, t in exist if j < q < hi]
        prev = before[-1][1] if before else None
        if last and last[0] == sec and (not before or last[2] > before[-1][0]):
            prev = last[1]
        nxt = after[0] if after else None
        if p == 0 and any(t == n and 0 < j - q <= 2 for q, t in before):
            continue
        later = [y[3]["n"] for y in pure[i + 1:i + 4] if bisect.bisect_left(cuts, y[0]) == sec]
        chain = n + 1 in later and (n + 2 in later or (prev is not None and prev < n)) and (prev is None or prev < n)
        if n == 1:
            good = (prev is None or prev > 2) and (nxt == 2 or (nxt is None and 2 in later and 3 in later))
        else:
            opener = n == 2 and last is not None and last[0] == sec and last[1] == 1
            good = opener or ((prev is None or prev < n) and (nxt is None or n < nxt)
                    and (prev == n - 1 or nxt == n + 1 or chain))
        if good:
            ok.add(id(x))
            last = (sec, n, j)
    return ok


def plan(d, found):
    """found: [(行, 汉字下标, 字符下标, mark)]，按位置排序后只收成序列的。"""
    found.sort(key=lambda x: (x[0], x[1]))
    seq = in_sequence(d.L, [x for x in found if x[3]["k"] in ("cn", "ar")])
    gaps, tails = find_gaps(d.L)
    out = []
    for x in found:
        j, p, ci, m = x
        k, n = m["k"], m["n"]
        if p == 0 and has_heading(d.L, j, k, n) is not None and body(d.L[has_heading(d.L, j, k, n)]) is None:
            continue
        st = style_of(d.L, j)
        if k in ("cn", "ar"):
            if id(x) not in seq or (k == "ar" and (not st or st[1] not in ("cn", "ar"))):
                continue
            title = to_cn(n) if (st and st[1] == "cn") or (not st and k == "cn") else str(n)
        else:                                          # 带题的只补缺号
            if not any(g["k"] == k and n in g["missing"] and g["a"] <= j <= g["b"] for g in gaps + tails):
                continue
            title = m["text"]
        out.append(dict(line=j, hz=p, ci=ci, pre=st[0] if st else "小题：", title=title, k=k, n=n, page=m["page"]))
    return out


def edit(L, items, drop):
    """按计划改写：drop 为要撤掉的标题行号。返回新行。"""
    at = collections.defaultdict(list)
    for x in items:
        at[x["line"]].append(x)
    out = []
    for j, l in enumerate(L):
        if j in drop:
            continue
        xs = sorted(at.get(j, []), key=lambda x: x["ci"])
        if not xs:
            out.append(l)
            continue
        tag, t = l.split("：", 1)
        last = 0
        for x in xs:
            if x["ci"] > last:
                out.append(f"{tag}：{t[last:x['ci']]}")
                last = x["ci"]
            q = len(out) - 1
            while q >= 0 and not out[q].strip():
                q -= 1
            if q >= 0 and body(out[q]) is not None and token(body(out[q])) == (x["k"], x["n"]):
                out[q] = x["pre"] + body(out[q])          # 编号行原在正文里：升为标题
                continue
            if x["pre"] == "# " and out and out[-1].strip():
                out.append("")
            out.append(x["pre"] + x["title"])
        out.append(f"{tag}：{t[last:]}" if last else l)
    return out


def content(L):
    """不计编号标题与编号行的正文。"""
    out = []
    for l in L:
        if not l.strip():
            continue
        h = heading(l)
        t = h[1] if h else body(l)
        if t is None:
            out.append(l)
        elif not (token(t) and (h or len(t) <= 4)):
            out.append(t)
    return "".join(out)


def main():
    work = Path(sys.argv[1])
    apply = "--apply" in sys.argv
    with Pool(10) as pool:
        docs = [(p.name, m) for p, m in zip(sorted((work / "txt").glob("*.json")),
                                             pool.map(pdf_marks, sorted((work / "txt").glob("*.json")))) if m]
    marks = [dict(m, pdf=name) for name, ms in docs for m in ms]
    anchors = collections.defaultdict(list)
    for i, m in enumerate(marks):
        for s in SHIFTS:
            if len(m["nxt"]) >= s + 10:
                anchors[m["nxt"][s:s + 10]].append((i, s))
    gap_slugs = {f.relative_to(REPO).parts[1] for f in files() if find_gaps(read(f))[0]}
    mine = [x for r in (1, 2) if (work / f"applied_round{r}.json").exists()
            for x in json.load(open(work / f"applied_round{r}.json"))]
    gap_slugs |= {x["file"].split("/")[1] for x in mine}
    fs = [f for f in files() if f.relative_to(REPO).parts[1] in gap_slugs and str(f.relative_to(REPO)) not in SKIP and f.relative_to(REPO).parts[1] not in SKIP_SLUG]
    with Pool(10, initializer=_set, initargs=(dict(anchors),)) as pool:
        res = pool.map(_find, fs, chunksize=4)
    log, removed, covered, confirmed = [], [], {}, []
    for f, hits in res:
        if not hits:
            continue
        rel = str(f.relative_to(REPO))
        d = Doc(f)
        found, seen, per_pdf = [], set(), collections.Counter()
        for mi, hs in hits.items():
            per_pdf[marks[mi]["pdf"]] += len(hs) >= 2
        for mi, hs in sorted(hits.items(), key=lambda kv: (-per_pdf[marks[kv[0]]["pdf"]], kv[0])):
            m = marks[mi]
            at = place(d, hs, m["nxt"])
            if at and (at[0], at[1], m["n"]) not in seen:     # 同书多版本只取一次
                seen.add((at[0], at[1], m["n"]))
                found.append((*at, m))
        if not found:
            continue
        second_pass(d, found, marks, seen)
        covered[rel] = [(j, p, m["k"], m["n"], m["pdf"]) for j, p, _, m in found]
        # 复核上一轮插入的标题：文字层把同一号放在别处的撤掉
        drop = set()
        for x in [x for x in mine if x["file"] == rel]:
            cand = [i for i, l in enumerate(d.L) if heading(l) and heading(l)[1] == x["title"]]
            for i in cand:
                nxt = next((q for q in range(i + 1, len(d.L)) if body(d.L[q]) is not None), None)
                if nxt is None:
                    continue
                k, n = token(x["title"]) or (None, None)
                same = [(j, p) for j, p, _, m in found if m["n"] == n and m["k"] in (k, "cn", "ar")]
                if (nxt, 0) in same:
                    confirmed.append((rel, x["title"], x["how"]))
                    break
                prv = [q for q in range(i) if heading(d.L[q]) and token(heading(d.L[q])[1])]
                aft = [q for q in range(i + 1, len(d.L)) if heading(d.L[q]) and token(heading(d.L[q])[1])]
                lo, hi = (prv[-1] if prv else 0), (aft[0] if aft else len(d.L))
                if x["how"] != "text" and any(lo < j < hi for j, p in same):
                    drop.add(i)
                    removed.append(dict(file=rel, title=x["title"], how=x["how"]))
                    break
        items = plan(d, found)
        items = [x for x in items if not (x["hz"] == 0 and has_heading(d.L, x["line"], x["k"], x["n"]) is not None
                                          and has_heading(d.L, x["line"], x["k"], x["n"]) not in drop
                                          and body(d.L[has_heading(d.L, x["line"], x["k"], x["n"])]) is None)]
        if not items and not drop:
            continue
        new = edit(d.L, items, drop)
        if content(new) != content(d.L):
            print("跳过（正文校验不过）", rel)
            continue
        for x in items:
            log.append(dict(file=rel, title=x["title"], split=x["hz"] > 0, page=x["page"]))
        if apply:
            f.write_text("\n".join(new), encoding="utf8")
    json.dump(dict(added=log, removed=removed, confirmed=confirmed, covered=covered),
              open(work / ("textlayer_applied.json" if apply else "textlayer_planned.json"), "w"), ensure_ascii=False)
    print("带文字层PDF", len(docs), "编号行", len(marks), "对上文件", len(covered))
    print("补回", len(log), "其中拆段", sum(x["split"] for x in log), "撤掉", len(removed),
          "复核一致", len(confirmed), "涉及书", len({x["file"].split("/")[1] for x in log}))
    print(collections.Counter(x["file"].split("/")[1] for x in log).most_common(30))


ANCH = None


def _set(a):
    global ANCH
    ANCH = a


def _find(f):
    return find_in((f, ANCH))


if __name__ == "__main__":
    main()
