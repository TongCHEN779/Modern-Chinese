#!/usr/bin/env python3
"""补回正文里缺失的编号小标题。只插入标题行（或把独占一段的编号行升为标题），不改正文。

用法（在仓库根目录；--work 是中间文件目录）：
  fill_numerals.py scan                 列出缺口
  fill_numerals.py run [--apply]        定位、核对并（--apply 时）插入；结果写到 --work 目录
依据依次为：正文里独占一段的编号行、OCR 结果里段落前的编号行、版面上段落前空白处的小墨块。
没有现成 OCR json 的书，用 tools/vision_ocr.swift 在本机识别 PDF，结果放在 <work>/vision/<slug>/json/。
任何输出都不含正文。
"""
import argparse, collections, json, os, pickle, re, sys
from multiprocessing import Pool
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OCR = Path("/Users/tchen/Documents/Python/OCR")
CN = "零一二三四五六七八九"
N = "[零〇一二三四五六七八九十百]{1,5}"


def cn(s):
    s = s.replace("〇", "零")
    if not s:
        return None
    if "百" in s:
        a, _, b = s.partition("百")
        h = (CN.index(a) if a and a in CN else 1) * 100
        b = b.lstrip("零")
        if not b:
            return h
        t = cn(b)
        return h + t if t else None
    if "十" in s:
        a, _, b = s.partition("十")
        if len(a) > 1 or len(b) > 1 or (a and a not in CN) or (b and b not in CN):
            return None
        return (CN.index(a) if a else 1) * 10 + (CN.index(b) if b else 0)
    if len(s) == 1:
        return CN.index(s) if s in CN else None
    if all(c in CN for c in s):
        return int("".join(str(CN.index(c)) for c in s))
    return None


def to_cn(n):
    if n < 10:
        return CN[n]
    if n < 20:
        return "十" + (CN[n % 10] if n % 10 else "")
    if n < 100:
        return CN[n // 10] + "十" + (CN[n % 10] if n % 10 else "")
    h, r = divmod(n, 100)
    return CN[h] + "百" + ("" if not r else ("零" + CN[r] if r < 10 else ("一" if r < 20 else "") + to_cn(r)))


PARENT = re.compile(rf"^第\s*({N}|\d{{1,3}})\s*[章回卷部篇编讲]")
STYLES = [
    ("cn", re.compile(rf"^({N})$")),
    ("pcn", re.compile(rf"^[（(]\s*({N})\s*[）)](?!\s*[（(])(.{{0,30}})$")),
    ("cnd", re.compile(rf"^({N})(?:\s*[、．.]\s*|[ 　]+)\S.{{0,28}}$")),
    ("ar", re.compile(r"^(\d{1,3})$")),
    ("ard", re.compile(r"^(\d{1,3})\s*[．.、]\s*(?!\d)\S.{0,28}$")),
    ("jie", re.compile(rf"^第\s*({N}|\d{{1,3}})\s*节.{{0,28}}$")),
]
CHILDREN = {"jie": ("cnd", "cn", "pcn", "ard", "ar"), "cnd": ("pcn", "ard", "ar"), "pcn": ("ard", "ar")}
TITLED = ("cnd", "ard", "jie")


def token(t):
    t = t.strip()
    for k, r in STYLES:
        m = r.match(t)
        if m:
            g = m.group(1)
            n = int(g) if g.isdigit() else cn(g)
            if n:
                return k, n
    return None


def heading(line):
    if line.startswith("# "):
        return "# ", line[2:].strip()
    if line.startswith("小题："):
        return "小题：", line[3:].strip()
    return None


def body(line):
    m = re.match(r"^(原|引|诗)：(.*)$", line)
    return m.group(2).strip() if m else None


def find_gaps(L):
    """返回 (gaps, tails)。gap: dict(k, missing, a, b, pa, pb)；a/b 为区间两端的标题行号。"""
    gaps, tails, last, reset, seen = [], [], {}, 0, {}

    def close(keys, end):
        for k in keys:
            if k in last:
                n, i, pre = last.pop(k)
                tails.append(dict(k=k, missing=[n + 1], a=i, b=end, pre=pre))

    for i, l in enumerate(L):
        h = heading(l)
        if not h:
            continue
        pre, text = h
        tk = None if PARENT.match(text) else token(text)
        if not tk:
            if pre == "# " or PARENT.match(text):
                close(list(last), i)
                reset = i
            continue
        k, n = tk
        close(CHILDREN.get(k, ()), i)
        if k in last:
            pn, pi, _ = last[k]
            if pn + 1 < n <= pn + 5:
                gaps.append(dict(k=k, missing=list(range(pn + 1, n)), a=pi, b=i, pre=pre))
            elif n < pn:
                close([k], i)
                if 1 < n <= 3:
                    gaps.append(dict(k=k, missing=list(range(1, n)), a=pi, b=i, pre=pre))
        elif n in (2, 3) and not (seen.get(k) and seen[k] in (n - 1, n)):
            gaps.append(dict(k=k, missing=list(range(1, n)), a=reset, b=i, pre=pre))
        last[k] = (n, i, pre)
        seen[k] = n
        for c in CHILDREN.get(k, ()):
            seen.pop(c, None)
    close(list(last), len(L))
    return gaps, tails


def files():
    return sorted((REPO / "sources").glob("*/text/**/*.txt"))


def read(f):
    return f.read_text(encoding="utf8").split("\n")


HZ = re.compile(r"[㐀-鿿]")


def key(s):
    return "".join(HZ.findall(s))[:10]


# ---------- OCR 索引 ----------

def ocr_dirs(work):
    out = []
    for root in (OCR, work / "vision"):
        for d, sub, fs in os.walk(root):
            if d.endswith("/json") and any(f.startswith("p") and f.endswith(".json") for f in fs):
                out.append(d)
                sub[:] = []
    return out


def load_page(path):
    j = json.load(open(path))
    if "texts" not in j:
        return None
    ls = sorted(((b[1], b[0], b[2], b[3], t) for t, b in zip(j["texts"], j["boxes"])))
    return dict(W=j["W"], H=j["H"], lines=[dict(x0=x0, y0=y0, x1=x1, y1=y1, t=t) for y0, x0, x1, y1, t in ls])


WANT = None


def _init(w):
    global WANT
    WANT = w


def _scan_dir(d):
    hits = []
    for name in os.listdir(d):
        if not (name.startswith("p") and name.endswith(".json")):
            continue
        try:
            pg = load_page(os.path.join(d, name))
        except (OSError, ValueError):
            continue
        if not pg:
            continue
        for n, ln in enumerate(pg["lines"]):
            k = key(ln["t"])
            if len(k) >= 7 and k in WANT:
                hits.append((k, int(name[1:-5]), n))
    return d, hits


def build_index(work, want):
    index = collections.defaultdict(list)
    with Pool(10, initializer=_init, initargs=(want,)) as pool:
        for d, hits in pool.imap_unordered(_scan_dir, ocr_dirs(work)):
            for k, p, n in hits:
                index[k].append((d, p, n))
    return index


class Book:
    cache = {}

    def __init__(self, d):
        self.d = d
        self.pages = {}

    @classmethod
    def get(cls, d):
        if d not in cls.cache:
            cls.cache[d] = cls(d)
        return cls.cache[d]

    def page(self, p):
        if p not in self.pages:
            f = os.path.join(self.d, f"p{p:04d}.json")
            self.pages[p] = load_page(f) if os.path.exists(f) else None
        return self.pages[p]

    def pdf(self):
        d = Path(self.d).parent
        for root, pdfroot in (("vision", None), ("cluster", OCR / "cluster" / "pdf")):
            if root == "vision" and "/vision/" in self.d:
                stem = d.name
                hit = list((OCR / "cluster" / "pdf").glob(f"*/{stem}.pdf")) + list((OCR / "cluster" / "pdf").glob(f"{stem}.pdf"))
                return hit[0] if hit else None
            if root == "cluster" and self.d.startswith(str(OCR / "cluster") + "/"):
                f = pdfroot / (str(d.relative_to(OCR / "cluster")) + ".pdf")
                return f if f.exists() else None
        return None


def lis(items):
    """items: [(行号, 位置)]，行号递增、同一行号内位置递减排列；取位置严格递增的最长链。"""
    import bisect
    tails, idx, back = [], [], [None] * len(items)
    for i, (_, pos) in enumerate(items):
        k = bisect.bisect_left(tails, pos)
        if k == len(tails):
            tails.append(pos)
            idx.append(i)
        else:
            tails[k] = pos
            idx[k] = i
        back[i] = idx[k - 1] if k else None
    out, i = {}, idx[-1] if idx else None
    while i is not None:
        out[items[i][0]] = items[i][1]
        i = back[i]
    return out


def align(L, index):
    """正文行号 -> (Book, 页, 行)。合集页可能来自多本 OCR，按本逐一对齐。"""
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    n = 0
    for j, l in enumerate(L):
        t = body(l)
        if t is None or len(key(t)) < 7:
            continue
        n += 1
        for d, p, i in index.get(key(t), ()):
            per[d][j].append((p, i))
    res = {}
    for d, m in sorted(per.items(), key=lambda kv: -len(kv[1])):
        if len(m) < max(3, 0.04 * n):
            continue
        items = [(j, pos) for j in sorted(m) for pos in sorted(m[j], reverse=True)]
        chain = lis(items)
        if len(chain) < max(3, 0.04 * n):
            continue
        for j, (p, i) in chain.items():
            res.setdefault(j, (Book.get(d), p, i))
    return res


# ---------- OCR 里找编号行 ----------

CONFUSE = {1: {"—", "-", "－", "ー", "―", "–", "一", "_"}, 2: {"=", "＝", "二", "ニ"}, 3: {"≡", "三", "ミ"}, 10: {"+", "十"}}


def in_margin(pg, ln):
    return ln["y1"] < 0.085 * pg["H"] or ln["y0"] > 0.915 * pg["H"]


def match_line(k, m, text, pg, ln):
    """返回 None 或 (方式, 文本)。方式 sure=字面一致，confuse=形近误识。"""
    s = text.strip()
    if k in ("cn", "ar"):
        s2 = s.strip(" .,·。、:：'\"`‘’“”•*")
        if k == "cn":
            if re.fullmatch(N, s2) and cn(s2) == m:
                return "sure", s2
            if s2.isdecimal() and int(s2) == m and not in_margin(pg, ln):
                return "arabic", s2
            if m in CONFUSE and (s2 in CONFUSE[m] or s in CONFUSE[m]):
                return "confuse", s2
        elif s2.isdecimal() and int(s2) == m and not in_margin(pg, ln):
            return "sure", s2
        return None
    tk = token(s)
    if tk != (k, m) or PARENT.match(s) or len(s) > 32 or s[-1] in "。，；,;：:":
        return None
    return "sure", s


def lookback(pos, k, m, maxback=4):
    """段落首行之前紧邻的编号行。"""
    book, p, i = pos
    pg = book.page(p)
    if not pg or i >= len(pg["lines"]):
        return None
    steps, q = 0, i - 1
    pages_back = 0
    while steps < maxback:
        if q < 0:
            p -= 1
            pages_back += 1
            pg = book.page(p)
            if not pg or pages_back > 1:
                return None
            q = len(pg["lines"]) - 1
            continue
        ln = pg["lines"][q]
        hit = match_line(k, m, ln["t"], pg, ln)
        if hit:
            if k in ("cn", "ar"):
                for r, o in enumerate(pg["lines"]):       # 编号须独占一行
                    if r != q and min(o["y1"], ln["y1"]) - max(o["y0"], ln["y0"]) > 0.6 * (ln["y1"] - ln["y0"]):
                        return None
            return dict(how=hit[0], text=hit[1], book=book, page=p, line=ln, pg=pg)
        s = ln["t"].strip()
        if in_margin(pg, ln) or (len(s) <= 3 and not HZ.search(s)):
            q -= 1
            continue
        if k in TITLED or k == "pcn":            # 标题可能折行
            steps += 2
            q -= 1
            continue
        return None
    return None


def column(pg):
    xs0 = sorted(l["x0"] for l in pg["lines"] if l["x1"] - l["x0"] > 0.5 * pg["W"])
    xs1 = sorted(l["x1"] for l in pg["lines"] if l["x1"] - l["x0"] > 0.5 * pg["W"])
    if len(xs0) < 3:
        return None
    hs = sorted(l["y1"] - l["y0"] for l in pg["lines"] if l["x1"] - l["x0"] > 0.5 * pg["W"])
    return xs0[len(xs0) // 4], xs1[len(xs1) * 3 // 4], hs[len(hs) // 2]


def offset(pg, x0, x1):
    """编号中心在版心里的位置（以字高为单位：距左边、距中线）。"""
    c = column(pg)
    if not c:
        return None
    left, right, em = c
    xc = (x0 + x1) / 2
    return (xc - left) / em, (xc - (left + right) / 2) / em


def near(off, samples):
    if off is None:
        return False
    if len(samples) < 2:
        return abs(off[1]) < 2
    for axis in (0, 1):
        v = sorted(s[axis] for s in samples)
        if abs(off[axis] - v[len(v) // 2]) < 1.8:
            return True
    return False


# ---------- 版面图像 ----------

_docs = {}


def render(book, p, pg, box):
    import fitz
    import numpy as np
    pdf = book.pdf()
    if not pdf:
        return None
    if pdf not in _docs:
        _docs[pdf] = fitz.open(pdf)
    page = _docs[pdf][p - 1]
    zx, zy = pg["W"] / page.rect.width, pg["H"] / page.rect.height
    x0, y0, x1, y1 = box
    clip = fitz.Rect(x0 / zx, y0 / zy, x1 / zx, y1 / zy)
    pix = page.get_pixmap(matrix=fitz.Matrix(zx, zy), clip=clip, colorspace=fitz.csGRAY)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.stride)[:, :pix.w]


def blob(img, em):
    """带状区域里的墨迹外框与横向笔画层数。"""
    import numpy as np
    from scipy import ndimage
    a = img < 140
    lab, n = ndimage.label(a)
    if not n or n > 80:
        return None
    keep = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if (lab[sl] == i).sum() < 0.012 * em * em:
            continue
        if sl[0].start <= 1 or sl[0].stop >= a.shape[0] - 1:       # 贴着上下行的残笔
            if h < 0.35 * em and w < 0.35 * em:
                continue
            return None
        keep.append((i, sl))
    if not keep:
        return None
    y0 = min(s[0].start for _, s in keep); y1 = max(s[0].stop for _, s in keep)
    x0 = min(s[1].start for _, s in keep); x1 = max(s[1].stop for _, s in keep)
    rows = np.isin(lab, [i for i, _ in keep]).any(axis=1)[y0:y1]
    runs = int(rows[0]) + int(((~rows[:-1]) & rows[1:]).sum())
    return dict(x0=x0, y0=y0, x1=x1, y1=y1, w=(x1 - x0) / em, h=(y1 - y0) / em, runs=runs, parts=len(keep))


def shape_ok(k, m, b):
    w, h = b["w"], b["h"]
    if k == "cn":
        s = to_cn(m)
        if s == "一":
            return 0.5 <= w <= 1.3 and h <= 0.35 and b["parts"] == 1
        if s == "二":
            return 0.5 <= w <= 1.3 and 0.3 <= h <= 1.1 and b["runs"] == 2 and b["parts"] == 2
        if s == "三":
            return 0.5 <= w <= 1.3 and 0.45 <= h <= 1.2 and b["runs"] == 3 and b["parts"] == 3
        return 0.6 * len(s) <= w <= 1.6 * len(s) + 0.4 and 0.6 <= h <= 1.3
    if k == "ar":
        d = len(str(m))
        return 0.15 <= w <= 0.75 * d + 0.3 and 0.5 <= h <= 1.15 and b["parts"] <= d + 1
    return False


def gap_blob(cache, where, tops):
    """段首行上方留白里的墨块：(blob, 版心位置) 或 None。"""
    book, p, i = where
    pg = book.page(p)
    col = column(pg) if pg and i < len(pg["lines"]) else None
    if not col:
        return None
    left, right, em = col
    cur = pg["lines"][i]
    prev = None
    for q in range(i - 1, -1, -1):
        o = pg["lines"][q]
        if o["y1"] <= cur["y0"] + 0.3 * em and (not in_margin(pg, o) or o["x1"] - o["x0"] > 0.5 * pg["W"]):
            prev = o
            break
    if prev and prev["y1"] > 0.11 * pg["H"]:
        top = prev["y1"]
    else:                               # 页首：要求比本书正文常见起点低
        top = max([o["y1"] for o in pg["lines"][:i] if o["y1"] < 0.13 * pg["H"]] + [int(0.06 * pg["H"])])
        if book.d not in tops:
            tops[book.d] = page_top(book)
        if tops[book.d] is None or cur["y0"] - tops[book.d] < 1.2 * em:
            return None
    if cur["y0"] - top < 0.85 * em:
        return None
    k = (book.d, p, i)
    if k not in cache:
        box = (max(0, left - em), top + int(0.12 * em), min(pg["W"], right + em), cur["y0"] - int(0.12 * em))
        img = render(book, p, pg, box)
        b = blob(img, em) if img is not None and img.size else None
        cache[k] = (b, offset(pg, box[0] + b["x0"], box[0] + b["x1"])) if b else None
    return cache[k]


def page_top(book):
    """该书正文首行的常见高度。"""
    vals = []
    names = sorted(os.listdir(book.d))
    for name in names[len(names) // 5: len(names) // 5 + 80]:
        if not name.endswith(".json"):
            continue
        try:
            pg = load_page(os.path.join(book.d, name))
        except (OSError, ValueError):
            continue
        if not pg:
            continue
        ys = [l["y0"] for l in pg["lines"] if l["x1"] - l["x0"] > 0.5 * pg["W"] and not in_margin(pg, l)]
        if ys:
            vals.append(min(ys))
    vals.sort()
    return vals[len(vals) // 4] if vals else None


# ---------- 主流程 ----------

def sibling_text(L, g, m, found):
    k = g["k"]
    ref = ""
    for i in (g["b"], g["a"]):
        if 0 <= i < len(L) and heading(L[i]) and token(heading(L[i])[1] or "") and token(heading(L[i])[1])[0] == k:
            ref = heading(L[i])[1]
            break
    if k == "cn":
        return to_cn(m)
    if k == "ar":
        return str(m)
    s = found["text"] if found else ""
    s = re.sub(r"[*＊①-⑳]+", "", s).replace("•", "·").replace("・", "·").strip()
    if k == "pcn":
        r = STYLES[1][1].match(s) if s else None
        rest = r.group(2) if r else ""
        o, c = ("(", ")") if ref.startswith("(") else ("（", "）")
        return f"{o}{to_cn(m)}{c}{rest}"
    if k == "jie":
        r = re.match(r"^(第\s*[^节]+节)\s*(.*)$", s)
        sep = re.match(r"^第[^节]+节([\s　、]*)", ref)
        return r.group(1).replace(" ", "") + ((sep.group(1) if sep else "　") + r.group(2) if r.group(2) else "")
    r = re.match(rf"^({N}|\d+)(?:\s*[、．.]\s*|[ 　]+)(.*)$", s)
    sep = re.match(rf"^(?:{N}|\d+)(\s*[、．.]\s*|[ 　]+)", ref)
    return r.group(1) + (sep.group(1) if sep else "、") + r.group(2)


def standalone(L, j, k, m):
    """正文中独占一段的编号行。"""
    l = L[j]
    t = body(l)
    if t is None or token(t) != (k, m) or PARENT.match(t):
        return False
    if k in ("cn", "ar"):
        return True
    nxt = next((x for x in L[j + 1:] if x.strip() and not x.startswith("注")), "")
    u = body(nxt) or ""
    tk = token(u)
    if tk == (k, m + 1):                          # 下一行就是下一号：列表不是小节
        return False
    if k not in ("cn", "ar") and u and len(u) <= 30 and not (tk and tk[0] != k):
        return False
    if k in TITLED + ("pcn",) and (("，" in t and len(t) > 16) or re.search(r"\d+年|\d+日", t)):
        return False
    return len(t) <= 24 and t[-1] not in "。，；：！？…”）,.;:" or (k == "pcn" and len(t) <= 4)


def process(f, L, index, stats):
    gaps, tails = find_gaps(L)
    ups, ins = {}, {}          # 行号 -> (前缀, 标题, 依据)
    pos = align(L, index) if index is not None else {}
    bodies = {body(l) for l in L if body(l)}
    heads = [i for i, l in enumerate(L) if heading(l)]

    samples, tops, cache, later = collections.defaultdict(list), {}, {}, []
    arabic = collections.Counter()          # 本书把这种编号印成阿拉伯数字
    for h in heads:             # 用已有编号标题学习版面位置
        tk = token(heading(L[h])[1])
        if not tk:
            continue
        j = next((x for x in range(h + 1, min(h + 4, len(L))) if x in pos), None)
        if j is None:
            continue
        hit = lookback(pos[j], *tk)
        if hit and hit["how"] == "arabic":
            arabic[hit["book"].d] += 1
        if hit and hit["how"] in ("sure", "arabic"):
            off = offset(hit["pg"], hit["line"]["x0"], hit["line"]["x1"])
            if off:
                samples[(hit["book"].d, tk[0])].append(off)
        else:
            later.append((pos[j], tk))

    if any(x["k"] in ("cn", "ar") for x in gaps):      # OCR 漏掉的已有编号，从版面上补样本
        for where, tk in later:
            key_ = (where[0].d, tk[0])
            if tk[0] in ("cn", "ar") and len(samples[key_]) < 4:
                got = gap_blob(cache, where, tops)
                if got and got[1] and shape_ok(tk[0], tk[1], got[0]) and abs(got[1][1]) < 8:
                    samples[key_].append(got[1])

    def busy(j):
        q = j - 1
        while q >= 0 and not L[q].strip():
            q -= 1
        h = heading(L[q]) if q >= 0 else None
        return j in ins or bool(h and token(h[1]) and not PARENT.match(h[1]))

    def ocr_find(k, m, lo, hi):
        hits = []
        for j in range(lo, hi):
            if j not in pos or busy(j):
                continue
            hit = lookback(pos[j], k, m)
            if not hit:
                continue
            if k in TITLED and (hit["text"] in bodies):
                continue
            if hit["how"] == "arabic":
                off = offset(hit["pg"], hit["line"]["x0"], hit["line"]["x1"])
                if arabic[hit["book"].d] < 3 or not near(off, samples[(hit["book"].d, k)]):
                    continue
            t = body(L[j])
            if k in ("cn", "ar") and t.startswith(hit["text"]):
                continue
            if hit["how"] == "confuse" or k in ("cn", "ar"):
                off = offset(hit["pg"], hit["line"]["x0"], hit["line"]["x1"])
                smp = samples[(hit["book"].d, k)]
                if (hit["how"] == "confuse" or len(smp) >= 2) and not near(off, smp):
                    continue
            hits.append((j, hit))
        return hits

    for g in gaps:
        k, a, b = g["k"], g["a"], g["b"]
        lo, left = a + 1, []
        for m in g["missing"]:
            up = [j for j in range(lo, b) if j not in ups and standalone(L, j, k, m)]
            if len(up) == 1:
                ups[up[0]] = (g["pre"], body(L[up[0]]), "text")
                lo = up[0] + 1
                continue
            hits = ocr_find(k, m, lo, b)
            if len(hits) == 1 or (hits and k in ("cn", "ar") and len({h["page"] for _, h in hits}) == 1):
                j, hit = hits[0]
                ins[j] = (g["pre"], sibling_text(L, g, m, hit), "ocr", m, hit["book"], hit["page"], hit["line"])
                lo = j + 1
                continue
            left.append(m)
        if not left or k not in ("cn", "ar"):
            continue
        # 版面：仅当夹在已确定的前后编号之间的候选数恰好等于缺号数时插入
        known = sorted([(x[3], j) for j, x in ins.items() if a < j < b] + [(token(x[1])[1], j) for j, x in ups.items() if a < j < b])
        groups = collections.defaultdict(list)
        for m in left:
            prev = max([j for n, j in known if n < m] + [a])
            nxt = min([j for n, j in known if n > m] + [b])
            groups[(prev, nxt)].append(m)
        for (prev, nxt), ms in groups.items():
            region = [j for j in range(prev + 1, nxt) if body(L[j]) and not busy(j)]
            if heading(L[prev]) and token(heading(L[prev])[1]):
                region = region[1:]        # 上一号标题下的首段不可能再起新号
            books = collections.Counter(pos[j][0].d for j in region if j in pos)
            if not books:
                continue
            d = books.most_common(1)[0][0]
            smp = samples[(d, k)]
            if len(smp) < 2:
                continue
            cands = []
            for j in region:
                if j in pos:
                    got = gap_blob(cache, pos[j], tops)
                    if got and near(got[1], smp):
                        cands.append((j, got[0]))
            picked, it = [], iter(cands)
            for m in ms:
                for j, bl in it:
                    if shape_ok(k, m, bl):
                        picked.append((m, j))
                        break
            total = [j for j, bl in cands if any(shape_ok(k, m, bl) for m in ms)]
            if not (len(picked) == len(ms) and len(total) == len(ms)):
                # 一、二、三笔画层数各异：区间内该字形恰有一处就可认定
                picked = []
                for m in ms:
                    one = [j for j, bl in cands if k == "cn" and m <= 3 and shape_ok(k, m, bl)]
                    if len(one) == 1 and (not picked or one[0] > picked[-1][1]):
                        picked.append((m, one[0]))
            if picked:
                for m, j in picked:
                    bk, p, i = pos[j]
                    ins[j] = (g["pre"], to_cn(m) if k == "cn" else str(m), "layout", m, bk, p, bk.page(p)["lines"][i])

    for t in tails:            # 末尾缺号：只认 OCR 字面一致的编号行
        k, m, lo = t["k"], t["missing"][0], t["a"] + 2
        while k != "ard":
            up = [j for j in range(lo, t["b"]) if j not in ups and standalone(L, j, k, m) and k in ("cn", "pcn", "jie")]
            if len(up) == 1:
                ups[up[0]] = (t["pre"], body(L[up[0]]), "text")
                lo, m = up[0] + 2, m + 1
                continue
            hits = [(j, h) for j, h in ocr_find(k, m, lo, t["b"]) if h["how"] == "sure"]
            if len(hits) != 1:
                break
            j, hit = hits[0]
            ins[j] = (t["pre"], sibling_text(L, t, m, hit), "ocr", m, hit["book"], hit["page"], hit["line"])
            lo, m = j + 2, m + 1

    # 整节没有任何编号标题：正文里成序列的独占编号行，或同书其他节用编号时在 OCR 里找
    kinds = collections.Counter()
    for h in heads:
        tk = token(heading(L[h])[1])
        if tk and tk[0] in ("cn", "ar"):
            kinds[(tk[0], heading(L[h])[0])] += 1
    secs = [i for i, l in enumerate(L) if l.startswith("# ") and (PARENT.match(l[2:]) or not token(l[2:]))]
    for s, e in zip([-1] + secs, secs + [len(L)]):
        if any(heading(L[i]) and token(heading(L[i])[1]) for i in range(s + 1, e)) or (s >= 0 and token(L[s][2:])):
            continue
        for k in ("cn", "ar"):
            seq, m, lo = [], 1, s + 1
            while True:
                j = next((j for j in range(lo, e) if standalone(L, j, k, m)), None)
                if j is None:
                    break
                seq.append(j)
                lo, m = j + 1, m + 1
            nxt = [body(L[x]) for x in range(s + 1, e) if body(L[x]) and token(body(L[x])) and token(body(L[x]))[0] == k]
            if len(seq) >= 2 and len(nxt) == len(seq) and all(sum(1 for x in range(p + 1, q) if body(L[x])) >= 3 for p, q in zip(seq, seq[1:] + [e])):
                for j in seq:
                    ups[j] = ("小题：", body(L[j]), "text")
                break
        else:
            for (k, pre), c in kinds.items():
                if c < 4:
                    continue
                seq, m, lo = [], 1, s + 1
                while True:
                    hits = [(j, h) for j, h in ocr_find(k, m, lo, e) if h["how"] == "sure"]
                    if len(hits) != 1:
                        break
                    seq.append((m, *hits[0]))
                    lo, m = hits[0][0] + 2, m + 1
                if len(seq) >= 2:
                    for m, j, hit in seq:
                        ins[j] = (pre, hit["text"], "ocr", m, hit["book"], hit["page"], hit["line"])
                    break
    stats.extend(glued(f, L, pos, gaps, ups, ins))
    return ups, ins


def glued(f, L, pos, gaps, ups, ins):
    """OCR 里确有编号行，但它后面那一段在正文里已并进上一段：要拆段才能补，只记录。"""
    out, full = [], {}
    for g in gaps:
        a, b, k = g["a"], g["b"], g["k"]
        done = {token(x[1])[1] for j, x in list(ups.items()) + list(ins.items()) if a < j < b and token(x[1])}
        left = [m for m in g["missing"] if m not in done]
        inside = sorted(j for j in pos if a <= j <= b)
        if not left or not inside:
            continue
        book = pos[inside[0]][0]
        lo, hi = pos[inside[0]][1], max(pos[j][1] for j in inside if pos[j][0] is book)
        if hi - lo > 80:
            continue
        for m in left:
            found = []
            for p in range(lo, hi + 1):
                pg = book.page(p)
                for i, ln in enumerate(pg["lines"] if pg else []):
                    hit = match_line(k, m, ln["t"], pg, ln)
                    if not hit or hit[0] != "sure":
                        continue
                    nxt = next((key(x["t"]) for x in pg["lines"][i + 1:i + 3] if len(key(x["t"])) >= 8), None)
                    if not nxt:
                        q = book.page(p + 1)
                        nxt = next((key(x["t"]) for x in (q["lines"][:3] if q else []) if len(key(x["t"])) >= 8), None)
                    if not nxt:
                        continue
                    for j in range(a + 1, b):
                        if body(L[j]):
                            if j not in full:
                                full[j] = "".join(HZ.findall(body(L[j])))
                            at = full[j].find(nxt)
                            if at > 0:
                                found.append(dict(file=str(f.relative_to(REPO)), line=j, after=a, k=k, n=m, hanzi_offset=at, page=p))
            if len(found) == 1:
                out.append(found[0])
    return out


def apply(L, ups, ins):
    """返回新行与新增行下标；升级行只换前缀。"""
    out, added = [], set()
    blank = {}
    for i, l in enumerate(L):
        h = heading(l)
        if h and i and token(h[1]):
            blank[h[0]] = blank.get(h[0], 0) + (1 if not L[i - 1].strip() else -1)
    for j, l in enumerate(L):
        x = ins.get(j) or ups.get(j)
        if x:
            pre = x[0]
            want_blank = blank.get(pre, 1 if pre == "# " else -1) > 0
            if want_blank and out and out[-1].strip():
                added.add(len(out))
                out.append("")
            if j in ins:
                added.add(len(out))
                out.append(pre + x[1])
                out.append(l)
            else:
                out.append(pre + x[1])
        else:
            out.append(l)
    return out, added


def verify(L, new, added, ups):
    kept = [l for i, l in enumerate(new) if i not in added]
    assert len(kept) == len(L)
    for i, (a, b) in enumerate(zip(L, kept)):
        if a != b:
            assert i in ups and body(a) == heading(b)[1], i
    assert all(not new[i].strip() or heading(new[i]) for i in added)


def remaining(work, log, stuck, applied):
    """复扫剩下的缺口，写 remaining.json。"""
    stuck_at = {(x["file"], x["k"], x["n"], x["after"]): x for x in stuck}
    nsrc = collections.defaultdict(set)
    for x in log:
        nsrc[x["file"]].add(x["line"])
    out = []
    index = pickle.load(open(work / "index_all.pkl", "rb"))
    for f in files():
        L = read(f)
        gaps, _ = find_gaps(L)
        if not gaps:
            continue
        rel = str(f.relative_to(REPO))
        ocr = bool(align(L, index))
        for g in gaps:
            for m in g["missing"]:
                s = stuck_at.get((rel, g["k"], m, g["a"]))
                why = "段落粘连，需拆段" if s else ("有OCR但未找到可靠依据" if ocr else "本机无OCR和PDF")
                r = dict(file=rel, style=g["k"], n=m, after=g["a"] + 1, before=g["b"] + 1, why=why)
                if s:
                    r.update(glued_line=s["line"] + 1, hanzi_offset=s["hanzi_offset"], page=s["page"])
                out.append(r)
    json.dump(out, open(work / "remaining.json", "w"), ensure_ascii=False, indent=0)
    print("剩余", len(out), dict(collections.Counter(x["why"] for x in out)), "本", len({x["file"].split("/")[1] for x in out}),
          "" if applied else "（未写入，剩余按原文件计）")


def run(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    fs = files()
    cache = work / "index_all.pkl"
    want = set()
    for f in fs:
        L = read(f)
        if any(heading(l) and token(heading(l)[1]) for l in L):
            want.update(k for k in (key(body(l)) for l in L if body(l)) if len(k) >= 7)
    if cache.exists() and not args.reindex:
        index = pickle.load(open(cache, "rb"))
    else:
        index = dict(build_index(work, want))
        pickle.dump(index, open(cache, "wb"))
    log, stats = [], []
    for f in fs:
        if args.only and f.relative_to(REPO).parts[1] not in args.only:
            continue
        L = read(f)
        if str(f.relative_to(REPO)) == "sources/moyanzuopinji/text/p01/01.txt":
            continue                      # 已按 PDF 文字层整篇重排
        if not any((heading(l) and token(heading(l)[1])) or (body(l) and len(body(l)) <= 5 and token(body(l))) for l in L):
            continue
        ups, ins = process(f, L, index, stats)
        if not ups and not ins:
            continue
        new, added = apply(L, ups, ins)
        verify(L, new, added, ups)
        rel = str(f.relative_to(REPO))
        for j, x in ups.items():
            log.append(dict(file=rel, line=j, title=x[1], how="text"))
        for j, x in ins.items():
            log.append(dict(file=rel, line=j, title=x[1], how=x[2], page=x[5], dir=x[4].d,
                            box=[x[6]["x0"], x[6]["y0"], x[6]["x1"], x[6]["y1"]]))
        if args.apply:
            f.write_text("\n".join(new), encoding="utf8")
    json.dump(log, open(work / ("applied.json" if args.apply else "planned.json"), "w"), ensure_ascii=False, indent=0)
    if not args.only:
        remaining(work, log, stats, args.apply)
    c = collections.Counter(x["how"] for x in log)
    print("补回", len(log), dict(c), "本", len({x["file"].split("/")[1] for x in log}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "run"])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--reindex", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--work", default="/tmp/fill_numerals")
    args = ap.parse_args()
    if args.cmd == "run":
        run(args)
    else:
        books, n, c = set(), 0, collections.Counter()
        for f in files():
            g, _ = find_gaps(read(f))
            for x in g:
                n += len(x["missing"])
                c[f.relative_to(REPO).parts[1]] += len(x["missing"])
                books.add(f.relative_to(REPO).parts[1])
        print("缺口", n, "本", len(books))
        for s, v in c.most_common():
            print(s, v)
