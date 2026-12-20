#!/usr/bin/env python3
"""把 sources/<书>/text/ 下的标注文本生成静态网页。用法：python3 build.py"""
import collections
import hashlib
import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent


def text_dir(slug):
    """标注文本：sources/<书>/text/<页>/*.txt（每页一个或几个 .txt，格式见 README）。"""
    return ROOT / "sources" / slug / "text"


_IMG_DONE = set()
BOOKS_OUT = ROOT / "books"  # 生成的各书页面统一放在 books/<slug>/ 下

NUM = "零一二三四五六七八九十"


def cn(n):
    if n >= 100:
        h, r = divmod(n, 100)
        if r == 0:
            return NUM[h] + "百"
        if r < 10:
            return NUM[h] + "百零" + NUM[r]
        t, u = divmod(r, 10)
        return NUM[h] + "百" + NUM[t] + "十" + (NUM[u] if u else "")
    if n <= 10:
        return NUM[n]
    if n < 20:
        return "十" + NUM[n - 10]
    t, u = divmod(n, 10)
    return NUM[t] + "十" + (NUM[u] if u else "")


BOOKS = []

import hashlib as _hl
_CSS_V = _hl.md5((Path(__file__).resolve().parent / "assets" / "style.css").read_bytes()).hexdigest()[:8]      # 样式改了就换链接，避免浏览器沿用旧缓存
CSS_LINK = '<link rel="stylesheet" href="{r}assets/style.css?v=' + _CSS_V + '">'
_READER_V = _hl.md5((Path(__file__).resolve().parent / "assets" / "reader.js").read_bytes()).hexdigest()[:8]      # 脚本改了也换链接


def esc(s):
    return html.escape(s, quote=True)


GLOSS = re.compile(r"(（[^（）]*）|\([^()]*\))")

SENT = re.compile(r"[^。！？；\u2063]*[。！？；\u2063]+(?:[”’」』）]*[。！？；]+)*[”’」』）]*|[^。！？；\u2063]+$")      # \u2063（不可见分隔符，不显示）可加在逗号后，让该处也断成一个悬浮句


def split_sents(s):
    parts = [x for x in SENT.findall(s) if x.strip()]
    # A trailing editorial bracket closes the preceding sentence.
    if len(parts) > 1 and parts[-1].strip() == "〉":
        closing = parts.pop()
        parts[-1] += closing
    return parts


NOTE_HEAD = re.compile(r'[^。！？；：:\n]{1,64}：')
NOTE_QUOTED_HEAD = re.compile(r'“[^”\n]{1,32}”(?:即|指|为|是|同|通|见|出自)')
NOTE_CONTINUATION = re.compile(
    r'(?:的意思是|的看法是|的观点|的立意|'
    r'来对比|借此议论|用几个例子说明|指出.*|最意外的是.*|典出.*|见《.*)$'
)


def split_notes(text):
    """拆开合写的独立词条；引文、括注和同一词条的后续解释保持完整。"""
    stack = []
    opening = {'“': '”', '‘': '’', '「': '」', '『': '』',
               '（': '）', '(': ')', '《': '》', '〈': '〉'}
    starts = [0]
    for i, char in enumerate(text):
        if not stack and i:
            # 允许句末引号后的新词条，但不在尚未结束的引用中拆分。
            before = text[:i].rstrip('”’」』）)》〉 ')
            if before and before[-1] in '。！？；':
                head = NOTE_HEAD.match(text, i)
                quoted = NOTE_QUOTED_HEAD.match(text, i)
                citation = (head and head[0][:-1].endswith(('曰', '云', '载', '爻辞', '象辞'))
                            and text[head.end():].startswith(('“', '‘', '「', '『')))
                if ((head and all(head[0].count(a) == head[0].count(b)
                                  for a, b in opening.items())
                     and not citation
                     and not NOTE_CONTINUATION.search(head[0][:-1])) or quoted):
                    starts.append(i)
        if char in opening:
            stack.append(opening[char])
        elif stack and char == stack[-1]:
            stack.pop()
    starts.append(len(text))
    return [text[a:b].strip() for a, b in zip(starts, starts[1:]) if text[a:b].strip()]


# ---- 注释位置：正文中以上标标出，注释按上标序号排列 ----
ANCHOR_STATS = collections.Counter()
NOTE_MARK = "\x02"                      # 渲染前临时插在正文里的注释位置记号，输出时换成 <sup class="n">
_PAREN = re.compile(r"（[^（）]*）|\([^()]*\)")
_QUOTES = str.maketrans("", "", "“”‘’「」『』")


def _note_terms(note):
    """从注释“词语：解释”里取出可在正文定位的词语候选（由长到短）。取不到词语返回空。"""
    m = re.match(r"([^：:\n]{1,40})[：:]", note)
    if not m:
        m = re.match(r"([^，。；：\n]{1,8})[，,]", note)      # “绠，汲水的井绳；㳅，流传。”一类
    head = m.group(1).strip() if m else ""
    cands = []
    # “某某”即……、校：“某某”他本作……：词语在引号里
    quoted = [q for q in re.findall(r"[“「‘『]([^”」’』]{1,10})[”」’』]", note[:80]) if q][:3]
    if not head or head in ("校", "按", "校勘", "案", "注") or note[:1] in "“「‘『":
        cands.extend(quoted)
    if not head:
        return cands
    for c in (head, _PAREN.sub("", head)):
        for d in (c, c.translate(_QUOTES)):
            d = d.strip()
            if d and d not in cands:
                cands.append(d)
    for piece in re.split(r"[、，,/／或]", _PAREN.sub("", head)):
        for d in (piece.strip(), piece.translate(_QUOTES).strip()):
            if d and d not in cands:
                cands.append(d)
    for q in quoted:
        if q not in cands:
            cands.append(q)
    return cands


_ZGC_NOTE = re.compile(r"底本原注\d+（主文第(\d+)字后）：〈(.*)〉")


def _locate_zgc(texts, note):
    """《战国策》“底本原注NNN（主文第N字后）”自带位置：N 与本站正文有几字的偏差，故在 N 附近找注中引用的字词来校准。"""
    m = _ZGC_NOTE.match(note)
    if not m:
        return None
    n = int(m.group(1))
    text = texts[0]
    best = None
    for tok in re.findall(r"[‘“]([^’”]{1,8})[’”]", m.group(2)):
        for k in range(max(0, n - 24), min(len(text), n + 8)):
            if text.startswith(tok, k):
                end = k + len(tok)
                if best is None or abs(end - n) < abs(best - n):
                    best = end
        if best is not None:
            break
    return 0, (best if best is not None else min(n, len(text)))


_PUNC_RE = re.compile(r'[，。、；：？！“”‘’《》〈〉·]')


def _locate_note(texts, note, p0, pos0):
    """在 texts（正文各段）里找注释词语：先从上一条注释之后找，找不到再从头找。返回 (段号, 词语末尾位置) 或 None。"""
    zgc = _locate_zgc(texts, note)
    if zgc:
        return zgc
    for cand in _note_terms(note):
        for start_p, start_pos in ((p0, pos0), (0, 0)):
            for p in range(start_p, len(texts)):
                k = texts[p].find(cand, start_pos if p == start_p else 0)
                if k >= 0:
                    return p, k + len(cand)
    for cand in _note_terms(note):      # 词语跨过后加的标点时，忽略标点再找一遍
        cs = _PUNC_RE.sub("", cand)
        if not cs:
            continue
        for start_p, start_pos in ((p0, pos0), (0, 0)):
            for p in range(start_p, len(texts)):
                idx = [i for i, ch in enumerate(texts[p]) if not _PUNC_RE.match(ch)]
                plain = "".join(texts[p][i] for i in idx)
                lo = sum(1 for i in idx if i < start_pos) if p == start_p else 0
                k = plain.find(cs, lo)
                if k >= 0:
                    return p, idx[k + len(cs) - 1] + 1
    return None


def anchor_notes(texts, notes):
    """返回 (锚点列表, 按正文位置排序后的注释)。锚点 = (段号, 词语末尾位置)；找不到词语的注释锚点为 None，排在最后。"""
    if not notes or not texts:
        return [], list(notes)
    found, cur = [], (0, 0)
    ANCHOR_STATS["notes"] += len(notes)
    for i, note in enumerate(notes):
        hit = _locate_note(texts, note, *cur)
        if hit:
            cur = hit
        found.append((hit, i))
        ANCHOR_STATS["unplaced"] += hit is None
    order = sorted(found, key=lambda a: (a[0] is None, a[0] or (0, 0), a[1]))
    return [a[0] for a in order], [notes[a[1]] for a in order]


def mark_text(text, positions):
    """在 text 的各位置（可重复）插入注释记号。"""
    for q in sorted(positions, reverse=True):
        text = text[:q] + NOTE_MARK + text[q:]
    return text


def marked_pairs(o, t, positions):
    """split_pairs 的结果里，把注释记号插进各句相应位置；对不齐时返回 None。"""
    pairs = split_pairs(o, t)
    if not positions:
        return pairs
    if "".join(x for x, _ in pairs) != o:
        return None
    ends, pos = [], 0
    for x, _ in pairs:
        pos += len(x)
        ends.append(pos)
    ins = [[] for _ in pairs]
    for q in positions:
        k = next(k for k, e in enumerate(ends) if q <= e)
        ins[k].append(max(q - (ends[k] - len(pairs[k][0])), 0))
    return [(mark_text(x, ins[k]), y) for k, (x, y) in enumerate(pairs)]


_MARKS = re.compile(NOTE_MARK + "+")


def number_marks(html_str, start=1):
    """把输出里的记号换成上标序号（同一处多条注释合并成“1,2”）；返回 (html, 下一个序号)。"""
    n = [start]

    def sub(m):
        k = len(m.group(0))
        nums = list(range(n[0], n[0] + k))
        n[0] += k
        label = f"{nums[0]}" if k == 1 else f"{nums[0]}–{nums[-1]}" if k > 2 else f"{nums[0]},{nums[1]}"
        return f'<sup class="n" data-n="{label}"></sup>'
    return _MARKS.sub(sub, html_str), n[0]


def _frag_groups(raw):
    """把只剩标点、或以逗号等起首的碎句并回上一句（如夹注括号后单独的“。”）。"""
    groups = []
    for k, x in enumerate(raw):
        if groups and (not re.search(r"[\u4e00-\u9fff]", x) or x.lstrip()[:1] in "，；：、）〉"):
            groups[-1].append(k)
        else:
            groups.append([k])
    return groups


def split_pairs(o, t):
    """按句号/叹号/问号/分号把一段原文拆成句，并与译文逐句对应。
    译文里可用「¦」显式分句；句数对不上时整段不拆；碎句并回上一句。"""
    raw = split_sents(o)
    if len(raw) > 1:
        st = t.split("¦") if "¦" in t else split_sents(t)
        if "¦" in t:         # 白话按 sent_units 的句数给（碎句已并入上一句）：原文按同一规则并句
            units = sent_units(o)
            if len(st) == len(units) != len(raw):
                return list(zip(units, st))
        groups = _frag_groups(raw)
        if len(st) == len(raw):
            if "¦" in t:
                # 显式配译保留有正文的句子，即使底本在句首多了逗号。
                # 只有纯标点碎片仍需并回上一句。
                groups = []
                for k, x in enumerate(raw):
                    # 扩展区汉字也有正文意义，不能把单字句当作纯标点。
                    if groups and not any(char.isalnum() for char in x) and _ORPHAN.fullmatch(x):
                        groups[-1].append(k)
                    else:
                        groups.append([k])
            return [("".join(raw[k] for k in g), "".join(st[k] for k in g)) for g in groups]
        if len(st) == len(groups):
            return [("".join(raw[k] for k in g), x) for g, x in zip(groups, st)]
    return [(o, t.replace("¦", ""))]


def has_sentence_pairs(chunk):
    """Recognize explicit, nonempty glosses aligned with each original sentence."""
    original = split_sents(chunk["o"])
    modern = chunk["t"].split("¦")
    return (len(original) == len(modern) and all(t.strip() for t in modern)
            and [o for o, _ in split_pairs(chunk["o"], chunk["t"])] == original)


def orig_html(text):
    """原文中编者加的括注（年份、人名、注音）用淡色显示。"""
    parts = GLOSS.split(esc(text))
    return "".join(
        f'<span class="gl">{p}</span>' if i % 2 else p for i, p in enumerate(parts)
    )


def parse_juan(path):
    lines = path.read_text(encoding="utf8").splitlines()
    heading = lines[0].strip()
    entries = []
    cur = None
    for ln in lines[1:]:
        ln = ln.rstrip()
        if ln.startswith("# "):
            cur = {"title": ln[2:].strip(), "paras": [[]], "notes": []}
            entries.append(cur)
        elif not ln.strip():
            if cur and cur["paras"][-1]:
                cur["paras"].append([])
        elif ln.startswith("注："):
            cur["notes"].extend(split_notes(ln[2:].strip()))
        elif "||" in ln:
            o, t = (x.strip() for x in ln.split("||", 1))
            cur["paras"][-1].append((o, t))
        else:
            raise ValueError(f"{path}: 无法解析：{ln}")
    for e in entries:
        e["paras"] = [p for p in e["paras"] if p]
    return heading, entries


def is_wiki_source(url):
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return any(host == domain or host.endswith("." + domain)
               for domain in ("wikisource.org", "wikipedia.org"))


def page(title, body, r, extra_js=False):
    js = f'<script src="{r}assets/reader.js?v={_READER_V}" defer></script>' if extra_js else ""
    return f"""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
{CSS_LINK.format(r=r)}
<script src="{r}assets/theme.js"></script>
{js}
</head>
<body>
{body}
</body>
</html>
"""


def crumbs(items):
    return '<nav class="crumbs">' + " › ".join(
        f'<a href="{h}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for t, h in items
    ) + "</nav>"


def render_entry(i, e):
    out = [f'<section class="entry" id="e{i}">', f'<h3><span class="no">{cn(i)}</span>{esc(e["title"])}</h3>']
    flat = [o for para in e["paras"] for o, _t in para]
    anchors, notes = anchor_notes(flat, e["notes"])
    where = [[] for _ in flat]
    tail = 0
    for a in anchors:
        if a is None:
            tail += 1
        else:
            where[a[0]].append(a[1])
    num, fi = 1, 0
    for pi, para in enumerate(e["paras"]):
        spans = ""
        for o, t in para:
            pairs = marked_pairs(o, t, where[fi])
            if pairs is None:        # 极少数对不齐：该处注释记到全篇末尾
                tail += len(where[fi])
                pairs = split_pairs(o, t)
            fi += 1
            spans += "".join(f'<span class="s" tabindex="0" data-t="{esc(t2)}">{orig_html(o2)}</span>' for o2, t2 in pairs)
        if pi == len(e["paras"]) - 1:
            spans += NOTE_MARK * tail
        spans, num = number_marks(spans, num)
        out.append(f"<p>{spans}</p>")
    if notes:
        items = "".join(f"<li>{esc(n)}</li>" for n in notes)
        out.append(
            f'<button class="note-btn" type="button" aria-expanded="false" aria-controls="n{i}">'
            f'<span class="caret">▸</span> 注释（{len(notes)}）</button>'
            f'<ol class="notes" id="n{i}" hidden>{items}</ol>'
        )
    out.append("</section>")
    return "\n".join(out)


def build_juan(book, part, vol, src_path, avail):
    pslug, ptitle, pord, nvol = part[:4]
    is_xu = len(part) > 4
    heading, entries = parse_juan(src_path)
    r = "../../../"
    toc = "".join(f'<li><a href="#e{i}">{esc(e["title"])}</a></li>' for i, e in enumerate(entries, 1))
    prev_html = (f'<a href="juan{vol-1:02d}.html">← 卷{cn(vol-1)}</a>' if (vol - 1) in avail
                 else '<span class="off">&nbsp;</span>')
    next_html = (f'<a href="juan{vol+1:02d}.html">卷{cn(vol+1)} →</a>' if (vol + 1) in avail
                 else '<span class="off">下一卷：待整理</span>')
    if is_xu:
        prev_html = next_html = '<span class="off">&nbsp;</span>'
    body = f"""<header class="top">
{crumbs([("现代文库", r + "index.html"), (book["title"], "../index.html"), (ptitle, None)])}
<h1>{esc(ptitle)}<small>{esc(pord)}</small></h1>
<h2>{esc(heading)}</h2>
</header>
<main class="reading-layout">
<details class="toc" open><summary>本卷目录</summary><ol>{toc}</ol></details>
<div class="reading-content">
{chr(10).join(render_entry(i, e) for i, e in enumerate(entries, 1))}
<nav class="pager">{prev_html}<a href="../index.html">目录</a>{next_html}</nav>
</div>
</main>
<div id="tip" role="tooltip" hidden></div>
<footer>白话译文为辅助阅读的意译，如有出入，以原文为准。</footer>"""
    out = BOOKS_OUT / book["slug"] / pslug / f"juan{vol:02d}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(f"{ptitle}·{heading.split('（')[0]}", body, r, True), encoding="utf8")
    return len(entries)


def build_book(book):
    done = {}
    for part in book["parts"]:
        d = text_dir(book["slug"]) / part[0]
        files = sorted(d.glob("juan*.txt")) if d.exists() else []
        avail = {int(f.stem[4:]) for f in files}
        for f in files:
            vol = int(f.stem[4:])
            done[(part[0], vol)] = build_juan(book, part, vol, f, avail)
    sections = []
    for part in book["parts"]:
        pslug, ptitle, pord, nvol = part[:4]
        cells = []
        for v in range(1, nvol + 1):
            label = part[4] if len(part) > 4 else f"卷{cn(v)}"
            if (pslug, v) in done:
                count = "" if len(part) > 4 else f"<small>{done[(pslug, v)]}则</small>"
                cells.append(f'<li class="ok"><a href="{pslug}/juan{v:02d}.html">{label}{count}</a></li>')
            else:
                cells.append(f'<li class="todo"><span>{label}<small>待整理</small></span></li>')
        sections.append(f'<section class="part"><h2>{esc(ptitle)}<small>{esc(pord)}{'' if len(part) > 4 else f' · 共{nvol}卷'}</small></h2><ul class="vols">{"".join(cells)}</ul></section>')
    body = f"""<header class="top">
{crumbs([("现代文库", "../../index.html"), (book["title"], None)])}
<h1>{esc(book["title"])}<small>{esc(book["author"])}</small></h1>
{intro_html(book["slug"])}
</header>
<main>{"".join(sections)}</main>
<footer>已整理 {sum(n for (p, _), n in done.items() if p != "xu")} 则。</footer>"""
    out = BOOKS_OUT / book["slug"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(book["title"], body, "../../"), encoding="utf8")


# ---------- 楚辞：按篇目成页，原文分节、逐节译文与注释 ----------
def _orig_spec(slug, title, author):
    """tools/prepare_orig.py 生成的只录原文的大书：页表与分组读自 sources/<slug>/pages.json，节名作页内小目录。"""
    pages_ = json.loads((ROOT / f"sources/{slug}/pages.json").read_text(encoding="utf8"))
    sdir = ROOT / f"sources/{slug}"
    # 页内小目录的节名：默认直接取正文里的“# 节名”行；个别书的小目录与正文不一致，在 sections.json 里单列
    sub_labels = {}
    for sl, *_ in pages_:
        d = text_dir(slug) / sl
        if d.is_dir():
            sub_labels[sl] = [ln[2:] for f in sorted(d.glob("*.txt")) for ln in f.read_text(encoding="utf8").split("\n") if ln.startswith("# ")]
    if (sdir / "sections.json").exists():
        sub_labels.update(json.loads((sdir / "sections.json").read_text(encoding="utf8")))
    pages, last = [], None
    page_authors = {}
    for sl, tt, grp, *au in pages_:
        if au:
            page_authors[sl] = au[0]
        if grp and grp != last:
            pages.append((None, grp))
        last = grp
        pages.append((sl, tt))
    return {
        "title": title, "author": author, "prose": True, "home_intro_own": True,
        "no_tip": True, "original_only": True, "ed_notes": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "", "original_footer": "未据影印本逐字校勘。",
        "sub_labels": sub_labels,
        "page_authors": page_authors,
        "pages": pages, "index_footer": "", "single_page": sum(1 for p in pages if p[0]) == 1,
    }




def _scan_spec(slug, title, author):
    """据书籍扫描件识别整理的书：同 _orig_spec，页首与篇名同名的一节不在子目录里重复，页脚注明识别整理。"""
    return {**_orig_spec(slug, title, author), "skip_lead_toc": True,
            "original_footer": "文字据书籍扫描件识别整理，尚未逐字校对。"}


def _annotated_scan_spec(slug, title, author):
    """原书带注释、题解的选注本（据扫描件识别整理）：注释与题解是原书的，不是编者自撰。"""
    return {**_scan_spec(slug, title, author),
            "original_footer": "注释与题解均为原书所有；文字据书籍扫描件识别整理，尚未逐字校对。"}


# 目录里每一页本身就是一本书（丛书、作品集）：页条目是书名，不加圆圈；书名下面的小目录才分一级（实心圆）、二级（空心圆）
BOOK_PAGES = {"renwenyushehui", "mingzhumingyi", "luxunzuopinji", "sartrewenji", "kafuka", "bolangtesanjiemei"}
BOOK_PAGES |= {k for k in ("yuhuazuopinji", "wangxiaobozuopinji", "moyanzuopinji", "maerkesizuopinji", "mishimazuopinji",
                           "murakamizuopinji", "kawabatayasunarizuopinji", "jiechuanlongzhijiezuopinji", "natsumesosekizuopinji", "daoqitengcunzuopinji", "anbugongfangzuopinji",
                           "dubianchunyizuopinji",
                           "tianshanhuadaizuopinji",
                           "yongjinghefengzuopinji",
                           "senouwaizuopinji",
                           "linfumeizizuopinji",
                           "taizaizhizuopinji", "higashinozuopinji")}

POETRY = {
    "wangguodiwang": _scan_spec("wangguodiwang", "中国历代亡国帝王传", "李祖德 主编"),
    "kaiguodiwang": _scan_spec("kaiguodiwang", "中国历代开国帝王传", "李祖德 主编"),
    "lihongzhang": _scan_spec("lihongzhang", "李鸿章传（全译本）", "梁启超 著"),
    "zhangjuzheng": _scan_spec("zhangjuzheng", "张居正大传", "朱东润 著"),
    "hongloumengyan": _scan_spec("hongloumengyan", "红楼梦魇", "张爱玲 著"),
    "lidaidiwangzhuanji": _scan_spec("lidaidiwangzhuanji", "历代帝王传记", "中华书局 编"),
    "datangli_shaonianyou": _scan_spec("datangli_shaonianyou", "少年游", "张大春 著"),
    "datangli_fenghuangtai": _scan_spec("datangli_fenghuangtai", "凤凰台", "张大春 著"),
    "datangli_jiangjinjiu": _scan_spec("datangli_jiangjinjiu", "将进酒", "张大春 著"),
    "ltlq_v1": _scan_spec("ltlq_v1", "从开端到柏拉图", "［英］C.C.W.泰勒 主编，韩东晖等 译"),
    "mrys_01": _scan_spec("mrys_01", "一代大帝：秦始皇", "吴淑君 著"),
    "mrys_02": _scan_spec("mrys_02", "包青天断案", "毕珍 著"),
    "mrys_03": _scan_spec("mrys_03", "风流学士：苏东坡", "丁永淮、熊文祥 著"),
    "mrys_04": _scan_spec("mrys_04", "菩提达摩传奇", "吴洪激 著"),
    "mrys_06": _scan_spec("mrys_06", "八大山人传奇", "李晃生 著"),
    "mrys_07": _scan_spec("mrys_07", "张居正传奇", "刘之昆 著"),
    "mrys_08": _scan_spec("mrys_08", "诗坛鬼才：李贺", "李盾 著"),
    "mrys_09": _scan_spec("mrys_09", "风流才子唐伯虎", "杨行恭 著"),
    "mrys_10": _scan_spec("mrys_10", "末代名臣——张之洞", "彭友元 著"),
    "mrys_11": _scan_spec("mrys_11", "一代名媛：王昭君", "宁发新 著"),
    "mrys_12": _scan_spec("mrys_12", "风流神判：郑板桥", "吴洪激 著"),
    "mrys_13": _scan_spec("mrys_13", "魏晋狂士：竹林七贤", "毕珍 著"),
    "mrys_14": _scan_spec("mrys_14", "北宋重臣：范仲淹", "鄢家声 著"),
    "mrys_15": _scan_spec("mrys_15", "词坛女杰：李清照", "金仕善 著"),
    "mrys_16": _scan_spec("mrys_16", "文苑异才：金圣叹", "郑卫国 著"),
    "mrys_17": _scan_spec("mrys_17", "山水诗人——孟浩然", "陈文道 著"),
    "mrys_18": _scan_spec("mrys_18", "亘古英才：陆放翁", "万文武 著"),
    "mrys_19": _scan_spec("mrys_19", "千古一相：姜子牙", "汪鹤年 著"),
    "mrys_20": _scan_spec("mrys_20", "绝色美人：西施", "熊文祥 著"),
    "bnbz_00": _scan_spec("bnbz_00", "百年百种优秀中国文学图书目录", "多人 著"),
    "bnbz_01": _scan_spec("bnbz_01", "官场现形记", "李宝嘉 著"),
    "bnbz_02": _scan_spec("bnbz_02", "孽海花", "曾朴 著"),
    "bnbz_03": _scan_spec("bnbz_03", "二十年目睹之怪现状", "吴趼人 著"),
    "bnbz_04": _scan_spec("bnbz_04", "老残游记", "刘鹗 著"),
    "bnbz_05": _scan_spec("bnbz_05", "人境庐诗草", "黄遵宪 著"),
    "bnbz_06": _scan_spec("bnbz_06", "尝试集", "胡适 著"),
    "bnbz_07": _scan_spec("bnbz_07", "女神", "郭沫若 著"),
    "bnbz_08": _scan_spec("bnbz_08", "沉沦", "郁达夫 著"),
    "bnbz_09": _scan_spec("bnbz_09", "呐喊", "鲁迅 著"),
    "bnbz_10": _scan_spec("bnbz_10", "繁星", "冰心 著"),
    "bnbz_11": _scan_spec("bnbz_11", "南社丛选", "胡朴安 选录"),
    "bnbz_12": _scan_spec("bnbz_12", "雨天的书", "周作人 著"),
    "bnbz_13": _scan_spec("bnbz_13", "志摩的诗", "徐志摩 著"),
    "bnbz_14": _scan_spec("bnbz_14", "寄小读者", "冰心 著"),
    "bnbz_15": _scan_spec("bnbz_15", "彷徨", "鲁迅 著"),
    "bnbz_16": _scan_spec("bnbz_16", "野草", "鲁迅 著"),
    "bnbz_17": _scan_spec("bnbz_17", "死水", "闻一多 著"),
    "bnbz_18": _scan_spec("bnbz_18", "背影", "朱自清 著"),
    "bnbz_19": _scan_spec("bnbz_19", "在黑暗中", "丁玲 著"),
    "bnbz_20": _scan_spec("bnbz_20", "倪焕之", "叶圣陶 著"),
    "bnbz_21": _scan_spec("bnbz_21", "啼笑因缘", "张恨水 著"),
    "bnbz_22": _scan_spec("bnbz_22", "缘缘堂随笔", "丰子恺 著"),
    "bnbz_23": _scan_spec("bnbz_23", "新月诗选", "陈梦家 编"),
    "bnbz_24": _scan_spec("bnbz_24", "鲁迅杂感选集", "鲁迅 著"),
    "bnbz_25": _scan_spec("bnbz_25", "望舒草", "戴望舒 著"),
    "bnbz_26": _scan_spec("bnbz_26", "烙印", "臧克家 著"),
    "bnbz_27": _scan_spec("bnbz_27", "子夜", "茅盾 著"),
    "bnbz_28": _scan_spec("bnbz_28", "家", "巴金 著"),
    "bnbz_29": _scan_spec("bnbz_29", "边城", "沈从文 著"),
    "bnbz_30": _scan_spec("bnbz_30", "南行记", "艾芜 著"),
    "bnbz_31": _scan_spec("bnbz_31", "死水微澜", "李劼人 著"),
    "bnbz_32": _scan_spec("bnbz_32", "大堰河", "艾青 著"),
    "bnbz_33": _scan_spec("bnbz_33", "湘行散记", "沈从文 著"),
    "bnbz_34": _scan_spec("bnbz_34", "画梦录", "何其芳 著"),
    "bnbz_35": _scan_spec("bnbz_35", "上海屋檐下", "夏衍 著"),
    "bnbz_36": _scan_spec("bnbz_36", "萍踪忆语", "韬奋 著"),
    "bnbz_37": _scan_spec("bnbz_37", "包身工", "夏衍 著"),
    "bnbz_38": _scan_spec("bnbz_38", "骆驼祥子", "老舍 著"),
    "bnbz_39": _scan_spec("bnbz_39", "黄河大合唱", "光未然 著"),
    "bnbz_40": _scan_spec("bnbz_40", "呼兰河传", "萧红 著"),
    "bnbz_41": _scan_spec("bnbz_41", "屈原", "郭沫若 著"),
    "bnbz_42": _scan_spec("bnbz_42", "十四行集", "冯至 著"),
    "bnbz_43": _scan_spec("bnbz_43", "给战斗者", "田间 著"),
    "bnbz_44": _scan_spec("bnbz_44", "速写三篇", "张天翼 著"),
    "bnbz_45": _scan_spec("bnbz_45", "小二黑结婚", "赵树理 著"),
    "bnbz_46": _scan_spec("bnbz_46", "传奇", "张爱玲 著"),
    "bnbz_47": _scan_spec("bnbz_47", "小城风波", "沙汀 著"),
    "bnbz_48": _scan_spec("bnbz_48", "风雪夜归人", "吴祖光 著"),
    "bnbz_49": _scan_spec("bnbz_49", "白毛女", "贺敬之、丁毅 著"),
    "bnbz_50": _scan_spec("bnbz_50", "穆旦诗集（1939—1945）", "穆旦 著"),
    "bnbz_51": _scan_spec("bnbz_51", "财主底儿女们", "路翎 著"),
    "bnbz_52": _scan_spec("bnbz_52", "果园城记", "师陀 著"),
    "bnbz_53": _scan_spec("bnbz_53", "王贵与李香香", "李季 著"),
    "bnbz_54": _scan_spec("bnbz_54", "解放区短篇创作选", "丁玲、孔厥 等著，周扬 编"),
    "bnbz_55": _scan_spec("bnbz_55", "围城", "钱钟书 著"),
    "bnbz_56": _scan_spec("bnbz_56", "人生采访", "萧乾 著"),
    "bnbz_57": _scan_spec("bnbz_57", "雅舍小品", "梁实秋 著"),
    "bnbz_58": _scan_spec("bnbz_58", "曹禺剧本选", "曹禺 著"),
    "bnbz_59": _scan_spec("bnbz_59", "保卫延安", "杜鹏程 著"),
    "bnbz_60": _scan_spec("bnbz_60", "阿诗玛：撒尼民间叙事长诗", "云南人民文工团圭山工作组 搜集整理"),
    "bnbz_61": _scan_spec("bnbz_61", "红旗谱", "梁斌 著"),
    "bnbz_62": _scan_spec("bnbz_62", "茶馆", "老舍 著"),
    "bnbz_63": _scan_spec("bnbz_63", "关汉卿", "田汉 著"),
    "bnbz_64": _scan_spec("bnbz_64", "青春之歌", "杨沫 著"),
    "bnbz_65": _scan_spec("bnbz_65", "白洋淀纪事", "孙犁 著"),
    "bnbz_66": _scan_spec("bnbz_66", "城南旧事", "林海音 著"),
    "bnbz_67": _scan_spec("bnbz_67", "创业史", "柳青 著"),
    "bnbz_68": _scan_spec("bnbz_68", "红岩", "罗广斌、杨益言 著"),
    "bnbz_69": _scan_spec("bnbz_69", "燕山夜话", "马南邨 著"),
    "bnbz_70": _scan_spec("bnbz_70", "毛泽东诗词选", "毛泽东 著"),
    "bnbz_71_1": _scan_spec("bnbz_71_1", "李自成·第一卷", "姚雪垠 著"),
    "bnbz_71_2": _scan_spec("bnbz_71_2", "李自成·第二卷", "姚雪垠 著"),
    "bnbz_71_3": _scan_spec("bnbz_71_3", "李自成·第三卷", "姚雪垠 著"),
    "bnbz_71_4": _scan_spec("bnbz_71_4", "李自成·第四卷", "姚雪垠 著"),
    "bnbz_71_5": _scan_spec("bnbz_71_5", "李自成·第五卷", "姚雪垠 著"),
    "bnbz_71_6": _scan_spec("bnbz_71_6", "李自成·第六卷", "姚雪垠 著"),
    "bnbz_71_7": _scan_spec("bnbz_71_7", "李自成·第七卷", "姚雪垠 著"),
    "bnbz_73": _scan_spec("bnbz_73", "台北人", "白先勇 著"),
    "bnbz_74": _scan_spec("bnbz_74", "家变", "王文兴 著"),
    "bnbz_75": _scan_spec("bnbz_75", "将军族", "陈映真 著"),
    "bnbz_76": _scan_spec("bnbz_76", "郭小川诗选", "郭小川 著"),
    "bnbz_77": _scan_spec("bnbz_77", "哥德巴赫猜想", "徐迟 著"),
    "bnbz_78": _scan_spec("bnbz_78", "百合花", "茹志鹃 著"),
    "bnbz_79": _scan_spec("bnbz_79", "四世同堂", "老舍 著"),
    "bnbz_80": _scan_spec("bnbz_80", "重放的鲜花", "王蒙 等 著"),
    "bnbz_81": _scan_spec("bnbz_81", "随想录", "巴金 著"),
    "bnbz_82": _scan_spec("bnbz_82", "傅雷家书", "傅雷、朱梅馥 著"),
    "bnbz_83": _scan_spec("bnbz_83", "干校六记", "杨绛 著"),
    "bnbz_84": _scan_spec("bnbz_84", "芙蓉镇", "古华 著"),
    "bnbz_85": _scan_spec("bnbz_85", "白色花：二十人集", "绿原、牛汉 编"),
    "bnbz_86": _scan_spec("bnbz_86", "九叶集", "辛笛、陈敬容、杜运燮、杭约赫、郑敏、唐祈、唐湜、袁可嘉、穆旦 著"),
    "bnbz_87": _scan_spec("bnbz_87", "汪曾祺短篇小说选", "汪曾祺 著"),
    "bnbz_88": _scan_spec("bnbz_88", "棋王", "阿城 著"),
    "bnbz_89": _scan_spec("bnbz_89", "北方的河", "张承志 著"),
    "bnbz_90": _scan_spec("bnbz_90", "男人的一半是女人", "张贤亮 著"),
    "bnbz_91": _scan_spec("bnbz_91", "活动变人形", "王蒙 著"),
    "bnbz_92": _scan_spec("bnbz_92", "平凡的世界", "路遥 著"),
    "bnbz_93": _scan_spec("bnbz_93", "红高粱家族", "莫言 著"),
    "bnbz_94": _scan_spec("bnbz_94", "古船", "张炜 著"),
    "bnbz_95": _scan_spec("bnbz_95", "余光中诗选", "余光中 著，刘登翰、陈圣生 选编"),
    "bnbz_96": _scan_spec("bnbz_96", "南渡记", "宗璞 著"),
    "bnbz_97": _scan_spec("bnbz_97", "蒲桥集", "汪曾祺 著"),
    "bnbz_98": _scan_spec("bnbz_98", "白鹿原", "陈忠实 著"),
    "bnbz_99": _scan_spec("bnbz_99", "舒婷的诗", "舒婷 著"),
    "bnbz_100": _scan_spec("bnbz_100", "尘埃落定", "阿来 著"),
    "wilde_11": _scan_spec("wilde_11", "道连·格雷的画像", "［爱尔兰］奥斯卡·王尔德（Oscar Wilde） 著，黄源深 译"),
    "wilde_10": _scan_spec("wilde_10", "走向绝对：王尔德、里尔克、茨维塔耶娃", "［法］茨维坦·托多罗夫（Tzvetan Todorov） 著，朱静 译"),
    "wilde_09": _scan_spec("wilde_09", "谎言的衰落：王尔德艺术批评文选", "［英］奥斯卡·王尔德（Oscar Wilde） 著，萧易 译"),
    "wilde_08": _scan_spec("wilde_08", "笔杆子、画笔和毒药", "［英］奥斯卡·王尔德（Oscar Wilde） 著，杨东霞、罗汉 等译，唐濛 编"),
    "wilde_07": _scan_spec("wilde_07", "理想丈夫与不可儿戏：王尔德的两出喜剧", "［英］奥斯卡·王尔德（Oscar Wilde） 著，余光中 译"),
    "wilde_06": _scan_spec("wilde_06", "王尔德读书随笔", "［英］奥斯卡·王尔德（Oscar Wilde） 著，张介明 译"),
    "wilde_05": _scan_spec("wilde_05", "王尔德诗选", "［英］奥斯卡·王尔德（Oscar Wilde） 著，袁宪军 译"),
    "wilde_04": _scan_spec("wilde_04", "王尔德作品集", "［爱尔兰］奥斯卡·王尔德（Oscar Wilde） 著，黄源深 等译"),
    "wilde_03": _scan_spec("wilde_03", "狱中记", "［英］奥斯卡·王尔德（Oscar Wilde） 著，孙宜学 译"),
    "wilde_02": _scan_spec("wilde_02", "灵魂的毁灭", "［英］奥斯卡·王尔德（Oscar Wilde） 著，姜允麟 译"),
    "wilde_01": _scan_spec("wilde_01", "奥斯卡·王尔德传：顺流，逆流", "［美］理查德·艾尔曼（Richard Ellmann） 著，萧易 译"),
    "moliere_14": _scan_spec("moliere_14", "莫里哀戏剧全集（第4卷）", "［法］莫里哀（Molière） 著，肖熹光 译"),
    "moliere_13": _scan_spec("moliere_13", "莫里哀戏剧全集（第3卷）", "［法］莫里哀（Molière） 著，肖熹光 译"),
    "moliere_12": _scan_spec("moliere_12", "莫里哀戏剧全集（第2卷）", "［法］莫里哀（Molière） 著，肖熹光 译"),
    "moliere_11": _scan_spec("moliere_11", "莫里哀戏剧全集（第1卷）", "［法］莫里哀（Molière） 著，肖熹光 译"),
    "moliere_10": _scan_spec("moliere_10", "莫里哀喜剧选（中）", "［法］莫里哀（Molière） 著，赵少侯、王了一 等译"),
    "moliere_09": _scan_spec("moliere_09", "莫里哀喜剧选（下）", "［法］莫里哀（Molière） 著，赵少侯、王了一 等译"),
    "moliere_08": _scan_spec("moliere_08", "莫里哀喜剧选（上）", "［法］莫里哀（Molière） 著，赵少侯、王了一 等译"),
    "moliere_07": _scan_spec("moliere_07", "莫里哀喜剧选", "［法］莫里哀（Molière） 著，赵少侯 等译"),
    "moliere_06": _scan_spec("moliere_06", "莫里哀喜剧全集 第4卷", "［法］莫里哀（Molière） 著，李健吾 译"),
    "moliere_05": _scan_spec("moliere_05", "莫里哀喜剧全集 第3卷", "［法］莫里哀（Molière） 著，李健吾 译"),
    "moliere_04": _scan_spec("moliere_04", "莫里哀喜剧全集 第2卷", "［法］莫里哀（Molière） 著，李健吾 译"),
    "moliere_03": _scan_spec("moliere_03", "莫里哀喜剧全集 第1卷", "［法］莫里哀（Molière） 著，李健吾 译"),
    "moliere_02": _scan_spec("moliere_02", "伪君子：莫里哀戏剧经典", "［法］莫里哀（Molière） 著，李玉民 译"),
    "moliere_01": _scan_spec("moliere_01", "伪君子（青少年必读本）", "［法］莫里哀（Molière） 著，谈戈 改写"),
    "maupassant_36": _scan_spec("maupassant_36", "隆多里姐妹", "［法］莫泊桑（Guy de Maupassant） 著，赵少侯 译"),
    "maupassant_35": _scan_spec("maupassant_35", "菲菲小姐", "［法］莫泊桑（Guy de Maupassant） 著，赵少侯 译"),
    "maupassant_34": _scan_spec("maupassant_34", "莫泊桑短篇小说选", "［法］莫泊桑（Guy de Maupassant） 著，柳鸣九 译"),
    "maupassant_33": _scan_spec("maupassant_33", "莫泊桑短篇小说全集 第4卷", "［法］莫泊桑（Guy de Maupassant） 著，李青崖 译"),
    "maupassant_32": _scan_spec("maupassant_32", "莫泊桑短篇小说全集 第3卷", "［法］莫泊桑（Guy de Maupassant） 著，李青崖 译"),
    "maupassant_31": _scan_spec("maupassant_31", "莫泊桑短篇小说全集 第2卷", "［法］莫泊桑（Guy de Maupassant） 著，李青崖 译"),
    "maupassant_30": _scan_spec("maupassant_30", "莫泊桑短篇小说全集 第1卷", "［法］莫泊桑（Guy de Maupassant） 著，李青崖 译"),
    "maupassant_29": _scan_spec("maupassant_29", "莫泊桑小说全集 第9卷：中短篇小说（1886.10—1891.1）", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳 主编，邵济源、赵克非、严胜男、刘自强、桂裕芳 译"),
    "maupassant_28": _scan_spec("maupassant_28", "莫泊桑小说全集 第8卷：中短篇小说（1885.1—1886.10）", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳 主编，王庭荣、刘自强、严胜男 译"),
    "maupassant_27": _scan_spec("maupassant_27", "莫泊桑小说全集 第7卷：中短篇小说（1884.4—1884.12）", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳 主编，王庭荣、王宜平、王尚民、桂裕芳、王肖民 译"),
    "maupassant_26": _scan_spec("maupassant_26", "莫泊桑小说全集 第6卷：中短篇小说（1883.6—1884.3）", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳 主编，顾嘉琛、万美君、康勤 译"),
    "maupassant_25": _scan_spec("maupassant_25", "莫泊桑小说全集 第5卷：中短篇小说（1882.3—1883.5）", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳 主编，万美君、康勤、孙伟红、刘莉、由权、杨国政、段映红 译"),
    "maupassant_24": _scan_spec("maupassant_24", "莫泊桑小说全集 第4卷：中短篇小说（1875—1882.3）", "［法］莫泊桑（Guy de Maupassant） 著，顾微微、李玉民、黄曙、刘莉、魏柯玲 等译"),
    "maupassant_23": _scan_spec("maupassant_23", "莫泊桑小说全集 第3卷：胜过死亡、我们的心、三钟经", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳 译"),
    "maupassant_22": _scan_spec("maupassant_22", "莫泊桑小说全集 第2卷：长篇小说", "［法］莫泊桑（Guy de Maupassant） 著，蔡鸿滨、桂裕芳、万美君 译"),
    "maupassant_21": _scan_spec("maupassant_21", "莫泊桑小说全集 第1卷：长篇小说", "［法］莫泊桑（Guy de Maupassant） 著，桂裕芳、袁树仁 译"),
    "maupassant_20": _scan_spec("maupassant_20", "羊脂球", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、郝运、赵少侯 译"),
    "maupassant_19": _scan_spec("maupassant_19", "米隆老爹", "［法］莫泊桑（Guy de Maupassant） 著，郝运、赵少侯、王振孙 译"),
    "maupassant_18": _scan_spec("maupassant_18", "米斯蒂", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、郝运 译"),
    "maupassant_17": _scan_spec("maupassant_17", "空有玉貌", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、赵少侯、郝运 译"),
    "maupassant_16": _scan_spec("maupassant_16", "白天和黑夜的故事", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙、赵少侯 译"),
    "maupassant_15": _scan_spec("maupassant_15", "漂亮朋友", "［法］莫泊桑（Guy de Maupassant） 著，张冠尧 译"),
    "maupassant_14": _scan_spec("maupassant_14", "泰利埃公馆", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙 译"),
    "maupassant_13": _scan_spec("maupassant_13", "月光", "［法］莫泊桑（Guy de Maupassant） 著，赵少侯、郝运、王振孙 译"),
    "maupassant_12": _scan_spec("maupassant_12", "新婚旅行", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙 译"),
    "maupassant_11": _scan_spec("maupassant_11", "巴黎——市民的星期日", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙 译"),
    "maupassant_10": _scan_spec("maupassant_10", "巴朗先生", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、郝运 译"),
    "maupassant_09": _scan_spec("maupassant_09", "左手", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、郝运 译"),
    "maupassant_08": _scan_spec("maupassant_08", "山鹬的故事", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙、赵少侯 译"),
    "maupassant_07": _scan_spec("maupassant_07", "小萝克", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、郝运 译"),
    "maupassant_06": _scan_spec("maupassant_06", "密斯哈丽特", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙、赵少侯 译"),
    "maupassant_05": _scan_spec("maupassant_05", "奥尔拉", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙、赵少侯 译"),
    "maupassant_04": _scan_spec("maupassant_04", "图瓦", "［法］莫泊桑（Guy de Maupassant） 著，赵少侯、郝运、王振孙 译"),
    "maupassant_03": _scan_spec("maupassant_03", "伊薇特", "［法］莫泊桑（Guy de Maupassant） 著，王振孙、郝运、赵少侯 译"),
    "maupassant_02": _scan_spec("maupassant_02", "于松太太的贞洁少男", "［法］莫泊桑（Guy de Maupassant） 著，郝运、王振孙 译"),
    "maupassant_01": _scan_spec("maupassant_01", "一生", "［法］莫泊桑（Guy de Maupassant） 著，盛澄华 译"),
    "maugham_20": _scan_spec("maugham_20", "贵族夫人的梦——毛姆戏剧选", "［英］毛姆（William Somerset Maugham） 著，李珏、俞亢咏、李济 译"),
    "maugham_19": _scan_spec("maugham_19", "西班牙主题变奏", "［英］毛姆（William Somerset Maugham） 著，李晓愚 译"),
    "maugham_18": _scan_spec("maugham_18", "英国间谍阿兴登", "［英］毛姆（William Somerset Maugham） 著，俞亢咏 译"),
    "maugham_17": _scan_spec("maugham_17", "毛姆随想录", "［英］毛姆（William Somerset Maugham） 著，俞亢咏 译"),
    "maugham_16": _scan_spec("maugham_16", "毛姆读书随笔", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，郑小琦 译"),
    "maugham_15": _scan_spec("maugham_15", "毛姆读书随想录", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，刘文荣 译"),
    "maugham_14": _scan_spec("maugham_14", "毛姆读书心得", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，刘文荣 译"),
    "maugham_13": _scan_spec("maugham_13", "毛姆短篇小说集", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，冯亦代 等 译"),
    "maugham_12": _scan_spec("maugham_12", "毛姆传：毛姆的私密生活", "［英］赛琳娜·黑斯廷斯（Selina Hastings） 著，赵文伟 译"),
    "maugham_11": _scan_spec("maugham_11", "总结", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，孙戈 译"),
    "maugham_10": _scan_spec("maugham_10", "巨匠与杰作", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，李锋 译"),
    "maugham_09": _scan_spec("maugham_09", "寻欢作乐（章含之、洪晃译）", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，章含之、洪晃 译，陈琳 校"),
    "maugham_08": _scan_spec("maugham_08", "寻欢作乐（李珏译）", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，李珏 译"),
    "maugham_07": _scan_spec("maugham_07", "天作之合：毛姆短篇小说选", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，佟孝功 等 译"),
    "maugham_06": _scan_spec("maugham_06", "在中国屏风上", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，陈寿庚 译"),
    "maugham_05": _scan_spec("maugham_05", "刀锋", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，周煦良 译"),
    "maugham_04": _scan_spec("maugham_04", "兰贝斯的丽莎·别墅之夜", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，俞亢咏 译"),
    "maugham_03": _scan_spec("maugham_03", "作家笔记", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，陈星 译"),
    "maugham_02": _scan_spec("maugham_02", "人性的枷锁", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著，张增健、倪俊、张柏然 译"),
    "maugham_01": _scan_spec("maugham_01", "书与你", "［英］威廉·萨默塞特·毛姆（William Somerset Maugham） 著"),
    "gogol_13": _scan_spec("gogol_13", "生活中的果戈理", "［俄］魏列萨耶夫（Vikenty Veresaev） 著，周启超、吴晓都 译"),
    "gogol_12": _scan_spec("gogol_12", "果戈理选集 第二卷：彼得堡故事、钦差大臣、婚事", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，满涛 译"),
    "gogol_11": _scan_spec("gogol_11", "果戈理选集 第一卷：狄康卡近乡夜话、密尔格拉得", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，满涛 译"),
    "gogol_10": _scan_spec("gogol_10", "果戈理评论集", "袁晚禾、陈殿兴 编选"),
    "gogol_09": _scan_spec("gogol_09", "果戈理散文选", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，刘季星 译"),
    "gogol_08": _scan_spec("gogol_08", "果戈理全集 第7卷：与友人书简选", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，吴国璋 译"),
    "gogol_07": _scan_spec("gogol_07", "果戈理全集 第6卷：文论书简", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，冯玉律、冯春、吴国璋 译"),
    "gogol_06": _scan_spec("gogol_06", "果戈理全集 第5卷：戏剧作品", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，刘逢祺 译"),
    "gogol_05": _scan_spec("gogol_05", "果戈理全集 第4卷：死魂灵", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，郑海凌 译"),
    "gogol_04": _scan_spec("gogol_04", "果戈理全集 第3卷：彼得堡故事", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，徐振亚 译"),
    "gogol_03": _scan_spec("gogol_03", "果戈理全集 第2卷：密尔格拉得", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，陈恩冬、冯玉律 译"),
    "gogol_02": _scan_spec("gogol_02", "果戈理全集 第1卷：狄康卡近乡夜话", "［俄］尼古拉·果戈理（Nikolai Gogol） 著，何茂正 译"),
    "gogol_01": _scan_spec("gogol_01", "果戈理传", "［苏］伊·佐洛图斯基（Igor Zolotussky） 著，刘伦振、曾正平、杜嘉蓁 译"),
    "ertonghua_11": _scan_spec("ertonghua_11", "玛莎和大黑熊", "［俄］阿·托尔斯泰（Aleksey Tolstoy）等 著，杨骅、姚龙宝 等 译"),
    "ertonghua_10": _scan_spec("ertonghua_10", "托尔斯泰童话集", "［俄］列夫·托尔斯泰（Leo Tolstoy） 著，吴承均 译，余之介 校阅"),
    "ertonghua_09": _scan_spec("ertonghua_09", "狐狸太太和猫先生", "［俄］涅恰耶夫（Nechaev）等 著，侯华甫、傅石球 等 译"),
    "ertonghua_08": _scan_spec("ertonghua_08", "猎手和斑鸠姑娘", "［俄］阿·托尔斯泰（Aleksey Tolstoy）等 著，张秋瑾、吴健平 等 译"),
    "ertonghua_07": _scan_spec("ertonghua_07", "了不起的伊凡", "［俄］普拉东诺夫（Andrei Platonov）等 著，翁文达、瞿奚 等 译"),
    "ertonghua_06": _scan_spec("ertonghua_06", "青蛙公主", "［俄］亚·尼·阿法纳西耶夫（Aleksandr Afanasyev） 搜集整理，潘稼民 译"),
    "ertonghua_05": _scan_spec("ertonghua_05", "小红花", "［俄］阿·托尔斯泰（Aleksey Tolstoy）等 著，陈自新、朱志顺 等 译"),
    "ertonghua_04": _scan_spec("ertonghua_04", "鲁斯兰与柳德米拉", "［俄］亚历山大·谢尔盖耶奇·普希金（Alexander Pushkin） 著，余振 译"),
    "ertonghua_03": _scan_spec("ertonghua_03", "蛤蟆与玫瑰", "［俄］弗·迦尔洵（Vsevolod Garshin）等 著，黄成来、金留春 等 译"),
    "ertonghua_02": _scan_spec("ertonghua_02", "农夫和将军的故事", "［俄］萨尔蒂科夫-谢德林（Saltykov-Shchedrin） 著，张孟恢 译"),
    "ertonghua_01": _scan_spec("ertonghua_01", "普希金童话诗　小驼马", "［俄］亚历山大·普希金（Alexander Pushkin）、彼得·叶尔肖夫（Pyotr Yershov） 著，任溶溶 译"),
    "dumas_26": _scan_spec("dumas_26", "黑郁金香", "［法］大仲马（Alexandre Dumas） 著，郝运 译"),
    "dumas_25": _scan_spec("dumas_25", "风雨术士——巴尔萨莫男爵", "［法］大仲马（Alexandre Dumas） 著，高临 译"),
    "dumas_24": _scan_spec("dumas_24", "阿芒得骑士", "［法］大仲马（Alexandre Dumas） 著，李爽秋、金常政、丁履桂、郑瑶 译"),
    "dumas_23": _scan_spec("dumas_23", "阿斯加尼奥", "［法］大仲马（Alexandre Dumas） 著，韩沪麟 译"),
    "dumas_22": _scan_spec("dumas_22", "蒙梭罗夫人", "［法］大仲马（Alexandre Dumas） 著，陈祚敏 译"),
    "dumas_21": _scan_spec("dumas_21", "红屋骑士", "［法］大仲马（Alexandre Dumas） 著，罗玉君 译"),
    "dumas_20": _scan_spec("dumas_20", "玛戈王后", "［法］大仲马（Alexandre Dumas） 著，郝运、朱角、陈乐 译"),
    "dumas_19": _scan_spec("dumas_19", "王后的项链", "［法］大仲马（Alexandre Dumas） 著，王振孙、韩沪麟 译"),
    "dumas_18": _scan_spec("dumas_18", "浪荡天才——大仲马回忆录", "［法］大仲马（Alexandre Dumas） 著，白英瑞 编译"),
    "dumas_17": _scan_spec("dumas_17", "暴君末日", "［法］大仲马（Alexandre Dumas） 著，全小虎 译"),
    "dumas_16": _scan_spec("dumas_16", "昂热·皮都", "［法］大仲马（Alexandre Dumas） 著，叶尊、吴丹丽 译"),
    "dumas_15": _scan_spec("dumas_15", "恶狼司令", "［法］大仲马（Alexandre Dumas） 著，陈训明 译"),
    "dumas_14": _scan_spec("dumas_14", "布拉热洛纳子爵（中）", "［法］大仲马（Alexandre Dumas） 著，郝运、汪振 译"),
    "dumas_13": _scan_spec("dumas_13", "布拉热洛纳子爵（下）", "［法］大仲马（Alexandre Dumas） 著，陈乐、郝运 译"),
    "dumas_12": _scan_spec("dumas_12", "布拉热洛纳子爵（上）", "［法］大仲马（Alexandre Dumas） 著，谭玉培、吴丹丽 译"),
    "dumas_11": _scan_spec("dumas_11", "基督山伯爵", "［法］大仲马（Alexandre Dumas） 著，韩沪麟、周克希 译"),
    "dumas_10": _scan_spec("dumas_10", "四十五卫士", "［法］大仲马（Alexandre Dumas） 著，郝运、周克希 等译"),
    "dumas_09": _scan_spec("dumas_09", "双雄记", "［法］大仲马（Alexandre Dumas） 著，王振孙 译"),
    "dumas_08": _scan_spec("dumas_08", "加里波迪回忆录", "［法］亚历山大·大仲马（Alexandre Dumas） 编，［英］R. S. 加尼特（R. S. Garnett） 英译，黄鸿钊、邓自强、陈锌、罗家琅 译"),
    "dumas_07": _scan_spec("dumas_07", "侠隐记", "［法］大仲马（Alexandre Dumas） 著，伍光建（君朔） 译"),
    "dumas_06": _scan_spec("dumas_06", "侠盗罗宾汉", "［法］大仲马（Alexandre Dumas） 著，乔娟 译"),
    "dumas_05": _scan_spec("dumas_05", "二十年后（下）", "［法］大仲马（Alexandre Dumas） 著，傅辛 译"),
    "dumas_04": _scan_spec("dumas_04", "二十年后（上）", "［法］大仲马（Alexandre Dumas） 著，傅辛 译"),
    "dumas_03": _scan_spec("dumas_03", "三剑客", "［法］大仲马（Alexandre Dumas） 著，王伏萍 译"),
    "dumas_02": _scan_spec("dumas_02", "三个火枪手（下）", "［法］大仲马（Alexandre Dumas） 著，李青崖 译"),
    "dumas_01": _scan_spec("dumas_01", "三个火枪手（上）", "［法］大仲马（Alexandre Dumas） 著，李青崖 译"),
    "dickens_26": _scan_spec("dickens_26", "雾都孤儿", "［英］查尔斯·狄更斯（Charles Dickens） 著，黄雨石 译"),
    "dickens_25": _scan_spec("dickens_25", "远大前程（主万、叶尊译）", "［英］查尔斯·狄更斯（Charles Dickens） 著，主万、叶尊 译"),
    "dickens_24": _scan_spec("dickens_24", "大卫·考坡菲", "［英］查尔斯·狄更斯（Charles Dickens） 著，董秋斯 译"),
    "dickens_23": _scan_spec("dickens_23", "董贝父子", "［英］查尔斯·狄更斯（Charles Dickens） 著，祝庆英 译"),
    "dickens_22": _scan_spec("dickens_22", "马丁·瞿述伟（下）", "［英］查尔斯·狄更斯（Charles Dickens） 著，叶维之 译"),
    "dickens_21": _scan_spec("dickens_21", "马丁·瞿述伟（上）", "［英］查尔斯·狄更斯（Charles Dickens） 著，叶维之 译"),
    "dickens_20": _scan_spec("dickens_20", "巴纳比·鲁吉", "［英］查尔斯·狄更斯（Charles Dickens） 著，高清正 译"),
    "dickens_19": _scan_spec("dickens_19", "老古玩店", "［英］查尔斯·狄更斯（Charles Dickens） 著，许君远 译"),
    "dickens_18": _scan_spec("dickens_18", "尼古拉斯·尼克尔贝", "［英］查尔斯·狄更斯（Charles Dickens） 著，杜南星、徐文绮 译，王辛笛 校"),
    "dickens_17": _scan_spec("dickens_17", "奥立弗·退斯特", "［英］查尔斯·狄更斯（Charles Dickens） 著，荣如德 译"),
    "dickens_16": _scan_spec("dickens_16", "匹克威克外传", "［英］查尔斯·狄更斯（Charles Dickens） 著，蒋天佐 译"),
    "dickens_15": _scan_spec("dickens_15", "博兹特写集", "［英］查尔斯·狄更斯（Charles Dickens） 著，陈漪、西海 译"),
    "dickens_14": _scan_spec("dickens_14", "狄更斯中短篇小说选", "［英］查尔斯·狄更斯（Charles Dickens） 著，项星耀 译"),
    "dickens_13": _scan_spec("dickens_13", "游美札记", "［英］查尔斯·狄更斯（Charles Dickens） 著，张谷若 译"),
    "dickens_12": _scan_spec("dickens_12", "意大利风光", "［英］查尔斯·狄更斯（Charles Dickens） 著，金绍禹 译"),
    "dickens_11": _scan_spec("dickens_11", "圣诞故事集", "［英］查尔斯·狄更斯（Charles Dickens） 著，汪倜然、金绍禹、邹绿芷、邹晓建、戴侃、高殿森 译"),
    "dickens_10": _scan_spec("dickens_10", "德鲁德疑案", "［英］查尔斯·狄更斯（Charles Dickens） 著，项星耀 译"),
    "dickens_09": _scan_spec("dickens_09", "我们共同的朋友（下）", "［英］查尔斯·狄更斯（Charles Dickens） 著，智量 译"),
    "dickens_08": _scan_spec("dickens_08", "我们共同的朋友（上）", "［英］查尔斯·狄更斯（Charles Dickens） 著，智量 译"),
    "dickens_07": _scan_spec("dickens_07", "远大前程（王科一译）", "［英］查尔斯·狄更斯（Charles Dickens） 著，王科一 译"),
    "dickens_06": _scan_spec("dickens_06", "双城记", "［英］查尔斯·狄更斯（Charles Dickens） 著，石永礼、赵文娟 译"),
    "dickens_05": _scan_spec("dickens_05", "小杜丽", "［英］查尔斯·狄更斯（Charles Dickens） 著，金绍禹 译"),
    "dickens_04": _scan_spec("dickens_04", "艰难时世", "［英］查尔斯·狄更斯（Charles Dickens） 著，全增嘏、胡文淑 译"),
    "dickens_03": _scan_spec("dickens_03", "荒凉山庄", "［英］查尔斯·狄更斯（Charles Dickens） 著，黄邦杰、陈少衡、张自谋 译"),
    "dickens_02": _scan_spec("dickens_02", "大卫·科波菲尔（上）", "［英］查尔斯·狄更斯（Charles Dickens） 著，庄绎传 译"),
    "dickens_01": _scan_spec("dickens_01", "圣诞颂歌", "［英］查尔斯·狄更斯（Charles Dickens） 著，吴钧陶、郭少波 等译"),
    "ershishijideshu": _scan_spec("ershishijideshu", "20世纪的书", "［美］查尔斯·麦格拉斯（Charles McGrath） 编，朱孟勋 等译"),
    "ershishijizhongguowenxuezuopinxuan": _scan_spec("ershishijizhongguowenxuezuopinxuan", "20世纪中国文学作品选", "李平 编"),
    "ershishijinvzuojiasanwen": _scan_spec("ershishijinvzuojiasanwen", "20世纪中国女作家散文精选", "吾人 编"),
    "n2010": _scan_spec("n2010", "2010：太空漫游", "［英］阿瑟·克拉克（Arthur C. Clarke） 著，张启阳 译"),
    "n1999": _scan_spec("n1999", "1999年：不战而胜", "［美］理查德·尼克松（Richard Nixon） 著，王观声、郭健、李建英、徐亚男、冯小兰、吴方方 译"),
    "n1950": _scan_spec("n1950", "1950年代的中国", "吴景平、徐思彦 主编"),
    "n1934": _scan_spec("n1934", "1934：沉寂之年", "李继锋 主编"),
    "n1928": _scan_spec("n1928", "1928：革命文学", "旷新年 著"),
    "n1900": _scan_spec("n1900", "1900年：中国尴尬", "马勇 著"),
    "n1688": _scan_spec("n1688", "1688年的全球史", "［美］小约翰·威尔斯（John E. Wills Jr.） 著，赵辉王月端 译"),
    "n1453": _scan_spec("n1453", "1453：君士坦丁堡的陷落", "［英］斯蒂文·朗西曼（Steven Runciman） 著，马千 译"),
    "bolaniao_2666": _scan_spec("bolaniao_2666", "2666", "［智利］罗贝托·波拉尼奥（Roberto Bolaño） 著，赵德明 译"),
    "luxunzuopinji": {**_scan_spec("luxunzuopinji", "鲁迅作品集", "鲁迅 著"),
                      "original_footer": "据人民文学出版社 1981 年版《鲁迅全集》的扫描件识别整理（部分据 2001 年版对校），注释为该版所有，尚未逐字校对。"},
    "sartrewenji": {**_scan_spec("sartrewenji", "萨特（Jean-Paul Sartre）", "［法］让-保尔·萨特 著"),
                    "original_footer": "据人民文学出版社 2005 年版《萨特文集》（沈志明、艾珉 主编）及生活·读书·新知三联书店、上海译文出版社等版本的扫描件识别整理，译注为各版所有，尚未逐字校对。"},
    "mishimazuopinji": {**_scan_spec("mishimazuopinji", "三岛由纪夫（Yukio Mishima）", "［日］三岛由纪夫 著"),
                        "original_footer": "据多种中文译本的扫描件识别整理（上海译文、中国文联、作家出版社等版本，各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "kawabatayasunarizuopinji": {**_scan_spec("kawabatayasunarizuopinji", "川端康成（Yasunari Kawabata）", "［日］川端康成 著"),
                                 "original_footer": "据中国社会科学出版社、广西师范大学出版社《川端康成文集》（叶渭渠 主编，1996—2001）及中国广播电视出版社《川端康成散文》等中文译本的扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "jiechuanlongzhijiezuopinji": {**_scan_spec("jiechuanlongzhijiezuopinji", "芥川龙之介（Ryūnosuke Akutagawa）", "［日］芥川龙之介 著"),
                                   "original_footer": "据山东文艺出版社《芥川龙之介全集》（高慧勤、魏大海 主编，五卷，2005）的扫描件识别整理（各篇译者不同，见来源说明），译注为该版所有，尚未逐字校对。"},
    "taizaizhizuopinji": {**_scan_spec("taizaizhizuopinji", "太宰治（Osamu Dazai）", "［日］太宰治 著"),
                          "original_footer": "据上海译文、四川文艺、江苏凤凰文艺、人民文学等多种中文译本的扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "wangxiaobozuopinji": {**_scan_spec("wangxiaobozuopinji", "王小波作品集", "王小波 著"),
                           "original_footer": "据云南人民出版社《王小波全集》（九卷）的扫描件识别整理，尚未逐字校对。"},
    "maerkesizuopinji": {**_scan_spec("maerkesizuopinji", "马尔克斯（Gabriel García Márquez）", "［哥伦比亚］加西亚·马尔克斯 著"),
                         "original_footer": "据本人收藏的中文译本扫描件识别整理（范晔、杨玲、伊信、朱景冬、陶玉平、林叶青、魏然、杨威、李静等译），尚未逐字校对。"},
    "bolangtesanjiemei": {**_scan_spec("bolangtesanjiemei", "勃朗特三姐妹", "［英］夏洛蒂·勃朗特、艾米莉·勃朗特、安妮·勃朗特 著"),
                          "original_footer": "据本人收藏的中文译本扫描件识别整理（祝庆英、曹庸、吴钧陶、刘云波、杨苡、裘因、莲可西海、姚锦镕、张德明、吴笛、刘新民、杨静远、孔小炯等译），尚未逐字校对。"},
    "kafuka": {**_scan_spec("kafuka", "卡夫卡（Franz Kafka）", "［奥］弗兰茨·卡夫卡 著"),
               "original_footer": "据河北教育出版社《卡夫卡全集》（叶廷芳 主编，十卷，1996）的扫描件识别整理（各卷、各篇译者不同，见来源说明），译注为该版所有，尚未逐字校对。"},
    "mingzhumingyi": {**_scan_spec("mingzhumingyi", "名著名译插图本", "人民文学出版社 编"),
                      "original_footer": "据人民文学出版社“名著名译插图本”丛书的扫描件识别整理（各册译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "renwenyushehui": {**_scan_spec("renwenyushehui", "人文与社会译丛", "刘东 主编"), "own_toc": True,
                       "original_footer": "据译林出版社“人文与社会译丛”的扫描件识别整理（各册译者见原书版权页），译注为各版所有，尚未逐字校对。"},
    "yuhuazuopinji": {**_scan_spec("yuhuazuopinji", "余华作品集", "余华 著"),
                      "original_footer": "据本人收藏的纸本扫描件识别整理，尚未逐字校对。"},
    "moyanzuopinji": {**_scan_spec("moyanzuopinji", "莫言作品集", "莫言 著"),
                      "original_footer": "据作家出版社《生死疲劳》、人民文学出版社《晚熟的人》、浙江文艺出版社“莫言作品全编”演讲集等的扫描件识别整理，尚未逐字校对。"},
    "bofuwazuopinji": {**_scan_spec("bofuwazuopinji", "波伏娃（Simone de Beauvoir）", "［法］西蒙娜·德·波伏娃 著"),
                       "original_footer": "据安徽文艺出版社《女客》（周以光 译，1994）、中国书籍出版社《他人的血》（葛雷、齐彦芬 译，1999）与《第二性》（全译本，陶铁柱 译）、外国文学出版社《人都是要死的》（马振骋 译，1985）、深圳出版社《她弥留之际》（赵璞 译）及《向萨特告别：永别的仪式》（黄忠晶 译）的扫描件识别整理，译注为各版所有，尚未逐字校对。"},
    "higashinozuopinji": {**_scan_spec("higashinozuopinji", "东野圭吾（Keigo Higashino）", "［日］东野圭吾 著"),
                          "original_footer": "据南海出版公司、北京十月文艺出版社等多种中文译本的扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "murakamizuopinji": {**_scan_spec("murakamizuopinji", "村上春树（Haruki Murakami）", "［日］村上春树 著"),
                         "original_footer": "据上海译文出版社、南海出版公司、北京十月文艺出版社等多种中文译本的扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "daoqitengcunzuopinji": {**_scan_spec("daoqitengcunzuopinji", "岛崎藤村（Tōson Shimazaki）", "［日］岛崎藤村 著"),
                             "original_footer": "据人民文学出版社、福建人民出版社、江苏人民出版社、河北教育出版社、百花文艺出版社的中文译本扫描件识别整理（各册译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "anbugongfangzuopinji": {**_scan_spec("anbugongfangzuopinji", "安部公房（Kōbō Abe）", "［日］安部公房 著"),
                             "original_footer": "据珠海出版社《安部公房文集》、作家出版社、台北书华出版事业有限公司的中文译本及社会科学文献出版社研究专著扫描件识别整理（各篇译者不同，见来源说明），注释为各版所有，尚未逐字校对。"},
    "linfumeizizuopinji": {**_scan_spec("linfumeizizuopinji", "林芙美子（Fumiko Hayashi）", "［日］林芙美子 著"),
        "original_footer": "据复旦大学出版社“林芙美子小说集”中文译本扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "senouwaizuopinji": {**_scan_spec("senouwaizuopinji", "森鸥外（Ogai Mori）", "［日］森鸥外 著"),
        "original_footer": "据北京燕山出版社《森鸥外精选集》、浙江文艺出版社《舞姬》扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "yongjinghefengzuopinji": {**_scan_spec("yongjinghefengzuopinji", "永井荷风（Kafū Nagai）", "［日］永井荷风 著"),
        "original_footer": "据上海译文出版社、南京大学出版社、四川文艺出版社、百花文艺出版社、作家出版社、河北教育出版社等中文译本扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "tianshanhuadaizuopinji": {**_scan_spec("tianshanhuadaizuopinji", "田山花袋（Katai Tayama）", "［日］田山花袋 著"),
        "original_footer": "据江苏人民出版社、四川文艺出版社的中文译本扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "dubianchunyizuopinji": {**_scan_spec("dubianchunyizuopinji", "渡边淳一（Junichi Watanabe）", "［日］渡边淳一 著"),
        "original_footer": "据青岛出版社、作家出版社、文汇出版社、上海人民出版社、文化艺术出版社等多种中文译本的扫描件与电子版整理（各书译者不同，部分无版权页，见来源说明），译注为各版所有，尚未逐字校对。"},
    "natsumesosekizuopinji": {**_scan_spec("natsumesosekizuopinji", "夏目漱石（Natsume Sōseki）", "［日］夏目漱石 著"),
                              "original_footer": "据上海译文出版社、人民文学出版社、华东师范大学出版社等多种中文译本的扫描件识别整理（各篇译者不同，见来源说明），译注为各版所有，尚未逐字校对。"},
    "yisuoyanyu": _scan_spec("yisuoyanyu", "一蓑烟雨任平生", "王充闾 著"),
    "zhenshisongmeiling": _scan_spec("zhenshisongmeiling", "美丽与哀愁——一个真实的宋美龄", "［台湾］王丰 著"),
    "yideyuchao": _scan_spec("yideyuchao", "一得余抄", "欧阳予倩 著"),
    "yiyegudiantong": _scan_spec("yiyegudiantong", "一夜变成古典通", "郭志浩 编著"),
    "yipianhongye": _scan_spec("yipianhongye", "一片红叶", "石评梅 著"),
    "baiyimeng": _scan_spec("baiyimeng", "一个白日梦", "闻一多 著"),
    "yidaicirenliqingzhao": _scan_spec("yidaicirenliqingzhao", "一代词人李清照", "前进、李宗益 主编"),
    "yishengqishi": _scan_spec("yishengqishi", "一生的启示：100个圣经故事", "郭成 主编"),
    "qiguochunqiu": {**_scan_spec("qiguochunqiu", "七国春秋平话", "佚名 著"), "original_footer": "标点、注释、题解为整理时所加（编者自撰，仅供辅助阅读，以原文为准）；文字据书籍扫描件识别整理，尚未逐字校对。"},
    "sanguorenwusanlun": _scan_spec("sanguorenwusanlun", "三国人物散论", "方诗铭 著"),
    "sanguoshihua": _scan_spec("sanguoshihua", "三国史话", "吕思勉 著"),
    "yuguofan": _scan_spec("yuguofan", "《红楼梦》、《西游记》与其他：余国藩论学文选", "余国藩 著　李奭学 编译"),
    "lixiangguoshixue": _scan_spec("lixiangguoshixue", "《理想国》的诗学研究", "王柯平 著"),
    "sanrenxing": {**_scan_spec("sanrenxing", "三人行：鲁迅、许广平与朱安", "曾智中 著"), "sub_vertical": True},
    "jinsebiji": _scan_spec("jinsebiji", "《金色笔记》阅读提示与背景材料", "陈才宇 著"),
    "yigerentiaowu": _scan_spec("yigerentiaowu", "一个人跳舞：西方文人的独身", "青黛 著"),
    "yigerencunzhuang": _scan_spec("yigerencunzhuang", "一个人的村庄", "刘亮程 著"),
    "qingfuriji": _scan_spec("qingfuriji", "一个情妇的日记", "庐隐 著"),
    "yiriyitan": _scan_spec("yiriyitan", "一日一谈", "马相伯 著"),
    "zgwenxueshi": _scan_spec("zgwenxueshi", "中国文学史", "胡云翼 著"),
    "yitouzhu": _scan_spec("yitouzhu", "一头想要被吃掉的猪", "［英］朱利安·巴吉尼 著　张容南　杨志华 译"),
    "moshengnvren": _scan_spec("moshengnvren", "一个陌生女人的来信", "［奥］斯台芬·茨威格 著　张玉书 译"),
    "feiwuyishujia": _scan_spec("feiwuyishujia", "一个废物艺术家的自白", "［美］菲利普·迪克 著　范小青 译"),
    "zgsixiangshijiangao": _scan_spec("zgsixiangshijiangao", "中国思想史讲稿", "方旭东　朱承 编写"),
    "luandouzhilian": _scan_spec("luandouzhilian", "乱都之恋", "张我军 作"),
    "ershiwushikuaidu": {**_scan_spec("ershiwushikuaidu", "二十五史快读", "周德钧 主编"), "original_footer": "白话据原书译述逐句整理；文字据书籍扫描件识别整理，尚未逐字校对。"},
    "zgjdsshiwujiang": _scan_spec("zgjdsshiwujiang", "中国近代史十五讲", "朱英 著"),
    "dwzj_30": _scan_spec("dwzj_30", "光绪传", "孙孝恩　丁琪 著"),
    "dwzj_29": _scan_spec("dwzj_29", "雍正传", "冯尔康 著"),
    "dwzj_28": _scan_spec("dwzj_28", "乾隆传", "唐文基 罗庆泗 著"),
    "dwzj_27": _scan_spec("dwzj_27", "康熙传", "蒋兆成 王日根 著"),
    "dwzj_26": _scan_spec("dwzj_26", "清太祖传", "周远廉 著"),
    "dwzj_25": _scan_spec("dwzj_25", "崇祯传", "樊树志 著"),
    "dwzj_24": _scan_spec("dwzj_24", "万历传", "樊树志 著"),
    "dwzj_23": _scan_spec("dwzj_23", "明世宗传", "卜键 著"),
    "dwzj_22": _scan_spec("dwzj_22", "明成祖传", "晁中辰 著"),
    "dwzj_21": _scan_spec("dwzj_21", "嘉靖传", "胡凡 著"),
    "dwzj_20": _scan_spec("dwzj_20", "朱元璋传", "吴晗 著"),
    "dwzj_19": _scan_spec("dwzj_19", "忽必烈传", "李治安 著"),
    "dwzj_18": _scan_spec("dwzj_18", "成吉思汗传", "朱耀廷 著"),
    "dwzj_17": _scan_spec("dwzj_17", "宋太祖传", "王育济 范学辉 著"),
    "dwzj_16": _scan_spec("dwzj_16", "唐宪宗传", "李天石 著"),
    "dwzj_15": _scan_spec("dwzj_15", "唐玄宗传", "许道勋 赵克尧 著"),
    "dwzj_14": _scan_spec("dwzj_14", "武则天传", "雷家骥 著"),
    "dwzj_13": _scan_spec("dwzj_13", "唐太宗传", "赵克尧 许道勋 著"),
    "dwzj_12": _scan_spec("dwzj_12", "唐高祖传", "牛致功 著"),
    "dwzj_11": _scan_spec("dwzj_11", "隋炀帝传", "袁刚 著"),
    "dwzj_10": _scan_spec("dwzj_10", "隋文帝传", "韩升 著"),
    "dwzj_09": _scan_spec("dwzj_09", "晋武帝传", "朱子彦 著"),
    "dwzj_08": _scan_spec("dwzj_08", "孙权传", "张作耀 著"),
    "dwzj_07": _scan_spec("dwzj_07", "刘备传", "张作耀 著"),
    "dwzj_06": _scan_spec("dwzj_06", "曹操传", "张作耀 著"),
    "dwzj_05": _scan_spec("dwzj_05", "刘秀传", "黄留珠 著"),
    "dwzj_04": _scan_spec("dwzj_04", "王莽传", "孟祥才 著"),
    "dwzj_03": _scan_spec("dwzj_03", "汉宣帝传", "李峰 闫喜琴 著"),
    "dwzj_02": _scan_spec("dwzj_02", "汉武帝传", "杨生民 著"),
    "dwzj_01": _scan_spec("dwzj_01", "秦始皇传", "张分田 著"),
    "sudongpoxinzhuan": _scan_spec("sudongpoxinzhuan", "苏东坡新传", "李一冰 著"),
    "sudongpozhuan": _scan_spec("sudongpozhuan", "苏东坡传", "林语堂 著　张振玉 译"),
    "qilimazhaluo": _scan_spec("qilimazhaluo", "乞力马扎罗的雪", "［美］海明威 著；汤永宽 译"),
    "zw100_97": _scan_spec("zw100_97", "冈底斯的诱惑", "马原 著"),
    "zw100_89": _scan_spec("zw100_89", "尹县长", "陈若曦 著"),
    "zw100_88": _scan_spec("zw100_88", "古都", "朱天心 著"),
    "zw100_66": _scan_spec("zw100_66", "二月", "柔石 著　杨东标 选编"),
    "zw100_100_1": _scan_spec("zw100_100_1", "雍正皇帝·第一卷 九王夺嫡", "二月河 著"),
    "zw100_99": _scan_spec("zw100_99", "北极风情画·塔里的女人", "无名氏 著"),
    "zw100_98": _scan_spec("zw100_98", "林斤澜小说经典", "林斤澜 著"),
    "zw100_96": _scan_spec("zw100_96", "活着", "余华 著"),
    "zw100_94": _scan_spec("zw100_94", "蓝血人", "卫斯理（倪匡） 著"),
    "zw100_93": _scan_spec("zw100_93", "将军底头", "施蛰存 著"),
    "zw100_91": _scan_spec("zw100_91", "喜宝", "亦舒 著"),
    "zw100_90": _scan_spec("zw100_90", "四喜忧国", "张大春 著"),
    "zw100_87": _scan_spec("zw100_87", "白发魔女传", "梁羽生 著"),
    "zw100_86": _scan_spec("zw100_86", "沉默之岛", "苏伟贞 著"),
    "zw100_85": _scan_spec("zw100_85", "窗外", "琼瑶 著"),
    "zw100_84": _scan_spec("zw100_84", "楚留香传奇", "古龙 著"),
    "zw100_83": _scan_spec("zw100_83", "杀夫", "李昂 著"),
    "zw100_82": _scan_spec("zw100_82", "霸王别姬", "李碧华 著"),
    "zw100_81": _scan_spec("zw100_81", "妻妾成群", "苏童 著"),
    "zw100_80": _scan_spec("zw100_80", "赖索", "黄凡 著"),
    "zw100_79": _scan_spec("zw100_79", "弃夫潜逃：战时北平底层妇女的生活与犯罪(1937—1949)", "［美］马钊 著　孔祥文 译"),
    "zw100_78": _scan_spec("zw100_78", "狗日的粮食", "刘恒 著"),
    "zw100_77": _scan_spec("zw100_77", "黄金时代", "王小波 著"),
    "zw100_76": _scan_spec("zw100_76", "人啊，人！", "戴厚英 著"),
    "zw100_74": _scan_spec("zw100_74", "沉重的翅膀", "张洁 著"),
    "zw100_73": _scan_spec("zw100_73", "未央歌", "鹿桥 著"),
    "zw100_72": _scan_spec("zw100_72", "酒徒", "刘以鬯 著"),
    "zw100_69": _scan_spec("zw100_69", "地之子", "台静农 著"),
    "zw100_67": _scan_spec("zw100_67", "风萧萧", "徐訏 著"),
    "zw100_65": _scan_spec("zw100_65", "蓝与黑", "王蓝 著"),
    "zw100_64": _scan_spec("zw100_64", "桑青与桃红", "聂华苓 著"),
    "zw100_63": _scan_spec("zw100_63", "春桃", "许地山 著"),
    "zw100_61": _scan_spec("zw100_61", "京华烟云", "林语堂 著"),
    "zw100_60_3": _scan_spec("zw100_60_3", "香港三部曲·之三 寂寞云园", "［台湾］施叔青 著"),
    "zw100_60_2": _scan_spec("zw100_60_2", "香港三部曲·之二 遍山洋紫荆", "［台湾］施叔青 著"),
    "zw100_60_1": _scan_spec("zw100_60_1", "香港三部曲·之一 她名叫蝴蝶", "施叔青 著"),
    "zw100_59": _scan_spec("zw100_59", "玉梨魂·雪鸿泪史", "徐枕亚 著"),
    "zw100_58": _scan_spec("zw100_58", "组织部来了个年轻人", "王蒙 著"),
    "zw100_57": _scan_spec("zw100_57", "浮躁", "贾平凹 著"),
    "zw100_56": _scan_spec("zw100_56", "又见棕榈，又见棕榈", "于梨华 著"),
    "zw100_55_9": _scan_spec("zw100_55_9", "蜀山剑侠传·第九卷", "还珠楼主 著"),
    "zw100_55_8": _scan_spec("zw100_55_8", "蜀山剑侠传·第八卷", "还珠楼主 著"),
    "zw100_55_7": _scan_spec("zw100_55_7", "蜀山剑侠传·第七卷", "还珠楼主 著"),
    "zw100_55_6": _scan_spec("zw100_55_6", "蜀山剑侠传·第六卷", "还珠楼主 著"),
    "zw100_55_5": _scan_spec("zw100_55_5", "蜀山剑侠传·第五卷", "还珠楼主 著"),
    "zw100_55_4": _scan_spec("zw100_55_4", "蜀山剑侠传·第四卷", "还珠楼主 著"),
    "zw100_55_3": _scan_spec("zw100_55_3", "蜀山剑侠传·第三卷", "还珠楼主 著"),
    "zw100_55_2": _scan_spec("zw100_55_2", "蜀山剑侠传·第二卷", "还珠楼主 著"),
    "zw100_55_10": _scan_spec("zw100_55_10", "蜀山剑侠传·第十卷", "还珠楼主 著"),
    "zw100_55_1": _scan_spec("zw100_55_1", "蜀山剑侠传·第一卷", "还珠楼主 著"),
    "zw100_54": _scan_spec("zw100_54", "世纪末的华丽", "朱天文 著"),
    "zw100_53": _scan_spec("zw100_53", "铁浆", "朱西甯 著"),
    "zw100_52": _scan_spec("zw100_52", "受戒", "汪曾祺 著"),
    "zw100_51": _scan_spec("zw100_51", "我城", "西西 著"),
    "zw100_50": _scan_spec("zw100_50", "荷花淀", "孙犁 著"),
    "zw100_49": _scan_spec("zw100_49", "旋风", "姜贵 著"),
    "zw100_48": _scan_spec("zw100_48", "洗澡", "杨绛 著"),
    "zw100_47_3": _scan_spec("zw100_47_3", "台湾人三部曲·第三部 插天山之歌", "钟肇政 著"),
    "zw100_47_2": _scan_spec("zw100_47_2", "台湾人三部曲·第二部 沧溟行", "钟肇政 著"),
    "zw100_47_1": _scan_spec("zw100_47_1", "台湾人三部曲·第一部 沉沦", "钟肇政 著"),
    "zw100_46": _scan_spec("zw100_46", "星星·月亮·太阳", "徐速 著"),
    "zw100_45": _scan_spec("zw100_45", "旧址", "李锐 著"),
    "zw100_44": _scan_spec("zw100_44", "南北极·公墓", "穆时英 著"),
    "zw100_43": _scan_spec("zw100_43", "艳阳天", "浩然 著"),
    "zw100_42": _scan_spec("zw100_42", "狂风沙", "司马中原 著"),
    "zw100_41": _scan_spec("zw100_41", "黄祸", "王力雄 著"),
    "zw100_40": _scan_spec("zw100_40", "吉陵春秋", "李永平 著"),
    "zw100_39": _scan_spec("zw100_39", "长恨歌", "王安忆 著"),
    "zw100_37": _scan_spec("zw100_37", "原乡人", "钟理和 著"),
    "zw100_36_3": _scan_spec("zw100_36_3", "曾国藩·下", "唐浩明 著"),
    "zw100_36_2": _scan_spec("zw100_36_2", "曾国藩·中", "唐浩明 著"),
    "zw100_36_1": _scan_spec("zw100_36_1", "曾国藩·上", "唐浩明 著"),
    "zw100_35": _scan_spec("zw100_35", "异域", "柏杨 著"),
    "zw100_34": _scan_spec("zw100_34", "碧血黄花 嫁妆一牛车", "丁善玺、王祯和 编剧"),
    "zw100_33": _scan_spec("zw100_33", "惹事", "赖和 著"),
    "zw100_31": _scan_spec("zw100_31", "鹿鼎记", "金庸 著"),
    "zw100_30": _scan_spec("zw100_30", "莎菲女士的日记", "丁玲 著"),
    "zw100_29": _scan_spec("zw100_29", "射雕英雄传", "金庸 著"),
    "zw100_28": _scan_spec("zw100_28", "儿子的大玩偶", "黄春明 著"),
    "zw100_26_3": _scan_spec("zw100_26_3", "胡雪岩·第三册", "高阳 著"),
    "zw100_26_2": _scan_spec("zw100_26_2", "胡雪岩·第二册", "高阳 著"),
    "zw100_26_1": _scan_spec("zw100_26_1", "胡雪岩·第一册", "高阳 著"),
    "zw100_24": _scan_spec("zw100_24", "半生缘", "张爱玲 著"),
    "zw100_23": _scan_spec("zw100_23", "亚细亚的孤儿", "吴浊流 著"),
    "zw100_22": _scan_spec("zw100_22", "马桥词典", "韩少功 著"),
    "zw100_11": _scan_spec("zw100_11", "寒夜", "巴金 著"),
    "zw100_100_3": _scan_spec("zw100_100_3", "雍正皇帝·第三卷 恨水东逝", "二月河 著"),
    "zw100_100_2": _scan_spec("zw100_100_2", "雍正皇帝·第二卷 雕弓天狼", "二月河 著"),
    "zw100_70": _scan_spec("zw100_70", "城南旧事", "林海音 著"),
    "zw100_71": _scan_spec("zw100_71", "古船", "张炜 著"),
    "zw100_75": _scan_spec("zw100_75", "果园城记", "师陀 著"),
    "qsyy_qianhan": _scan_spec("qsyy_qianhan", "前汉历史演义全书", "蔡东藩 著"),
    "qsyy_houhan": _scan_spec("qsyy_houhan", "后汉历史演义全书", "蔡东藩 著"),
    "qsyy_liangjin": _scan_spec("qsyy_liangjin", "两晋历史演义全书", "蔡东藩 著"),
    "qsyy_nanbeichao": _scan_spec("qsyy_nanbeichao", "南北朝历史演义全书", "蔡东藩 著"),
    "qsyy_tang": _scan_spec("qsyy_tang", "唐代历史演义全书", "蔡东藩 著"),
    "qsyy_wudai": _scan_spec("qsyy_wudai", "五代历史演义全书", "蔡东藩 著"),
    "qsyy_song": _scan_spec("qsyy_song", "宋代历史演义全书", "蔡东藩 著"),
    "qsyy_yuan": _scan_spec("qsyy_yuan", "元代历史演义全书", "蔡东藩 著"),
    "qsyy_ming": _scan_spec("qsyy_ming", "明代历史演义全书", "蔡东藩 著"),
    "qsyy_qing": _scan_spec("qsyy_qing", "清代历史演义全书", "蔡东藩 著"),
    "qsyy_minguo": _scan_spec("qsyy_minguo", "民国历史演义全书", "蔡东藩 著"),
    "qsyy_han_gy": _scan_spec("qsyy_han_gy", "汉代宫廷艳史", "徐哲身 著"),
    "qsyy_sui_gw": _scan_spec("qsyy_sui_gw", "隋代宫闱史", "张恂子 著"),
    "qsyy_tang_gy": _scan_spec("qsyy_tang_gy", "唐代宫廷艳史", "许啸天 著"),
    "qsyy_ming_gw": _scan_spec("qsyy_ming_gw", "明代宫闱史", "许啸天 著"),
    "qsyy_qing_gy": _scan_spec("qsyy_qing_gy", "清代宫廷艳史", "许啸天 著"),
    "qsyy_qing_ms": _scan_spec("qsyy_qing_ms", "清朝秘史", "陆士谔 著"),
    "zhxd_01": _annotated_scan_spec("zhxd_01", "中华现代学术名著丛书（第一辑）·马氏文通", "马建忠 著"),
    "zhxd_02": _annotated_scan_spec("zhxd_02", "中华现代学术名著丛书（第一辑）·国故论衡", "章太炎 著"),
    "zhxd_03": _annotated_scan_spec("zhxd_03", "中华现代学术名著丛书（第一辑）·王国维文学论著三种", "王国维 著"),
    "zhxd_04": _annotated_scan_spec("zhxd_04", "中华现代学术名著丛书（第一辑）·吴梅词曲论著四种", "吴梅 著，郭英德 编"),
    "zhxd_05": _annotated_scan_spec("zhxd_05", "中华现代学术名著丛书（第一辑）·中国中古文学史 汉魏六朝专家文研究", "刘师培 著"),
    "zhxd_06": _annotated_scan_spec("zhxd_06", "中华现代学术名著丛书（第一辑）·中国文学批评史", "郭绍虞 著"),
    "zhxd_07": _annotated_scan_spec("zhxd_07", "中华现代学术名著丛书（第一辑）·甲骨文字释林", "于省吾 著"),
    "zhxd_08": _annotated_scan_spec("zhxd_08", "中华现代学术名著丛书（第一辑）·中国俗文学史", "郑振铎 著"),
    "zhxd_09": _annotated_scan_spec("zhxd_09", "中华现代学术名著丛书（第一辑）·汉语语音史", "王力 著"),
    "zhxd_10": _annotated_scan_spec("zhxd_10", "中华现代学术名著丛书（第一辑）·红楼梦辨", "俞平伯 著"),
    "zhxd_11": _annotated_scan_spec("zhxd_11", "中华现代学术名著丛书（第一辑）·中国韵文史", "龙榆生 著"),
    "zhxd_12": _annotated_scan_spec("zhxd_12", "中华现代学术名著丛书（第一辑）·汉魏六朝诗论丛", "余冠英 著"),
    "zhxd_13": _annotated_scan_spec("zhxd_13", "中华现代学术名著丛书（第一辑）·台湾通史", "连横 著"),
    "zhxd_14": _annotated_scan_spec("zhxd_14", "中华现代学术名著丛书（第一辑）·秦汉史", "吕思勉 著"),
    "zhxd_15": _annotated_scan_spec("zhxd_15", "中华现代学术名著丛书（第一辑）·中国史学史", "金毓黻 著"),
    "zhxd_16": _annotated_scan_spec("zhxd_16", "中华现代学术名著丛书（第一辑）·史学要论", "李守常 著"),
    "zhxd_17": _annotated_scan_spec("zhxd_17", "中华现代学术名著丛书（第一辑）·中国通史简编", "范文澜 著"),
    "zhxd_18": _annotated_scan_spec("zhxd_18", "中华现代学术名著丛书（第一辑）·国史大纲", "钱穆 著"),
    "zhxd_19": _annotated_scan_spec("zhxd_19", "中华现代学术名著丛书（第一辑）·中国史纲（第一、二卷）", "翦伯赞 著"),
    "zhxd_20": _annotated_scan_spec("zhxd_20", "中华现代学术名著丛书（第一辑）·春秋史", "童书业 著"),
    "zhxd_21": _annotated_scan_spec("zhxd_21", "中华现代学术名著丛书（第一辑）·魏晋南北朝史论丛", "唐长孺 著"),
    "zhxd_22": _annotated_scan_spec("zhxd_22", "中华现代学术名著丛书（第一辑）·明清社会经济史论文集", "傅衣凌 著"),
    "zhxd_23": _annotated_scan_spec("zhxd_23", "中华现代学术名著丛书（第一辑）·西夏史稿", "吴天墀 著"),
    "zhxd_24": _annotated_scan_spec("zhxd_24", "中华现代学术名著丛书（第一辑）·中国伦理学史（外一种）", "蔡元培 著"),
    "zhxd_25": _annotated_scan_spec("zhxd_25", "中华现代学术名著丛书（第一辑）·新唯识论", "熊十力 著"),
    "zhxd_26": _annotated_scan_spec("zhxd_26", "中华现代学术名著丛书（第一辑）·东西文化及其哲学", "梁漱溟 著"),
    "zhxd_27": _annotated_scan_spec("zhxd_27", "中华现代学术名著丛书（第一辑）·科学与玄学", "罗志希 著"),
    "zhxd_28": _annotated_scan_spec("zhxd_28", "中华现代学术名著丛书（第一辑）·中国艺术精神", "徐复观 著"),
    "zhxd_29": _annotated_scan_spec("zhxd_29", "中华现代学术名著丛书（第一辑）·论逻辑经验主义", "洪谦 著"),
    "zhxd_30": _annotated_scan_spec("zhxd_30", "中华现代学术名著丛书（第一辑）·九朝律考", "程树德 著"),
    "zhxd_31": _annotated_scan_spec("zhxd_31", "中华现代学术名著丛书（第一辑）·比较宪法", "王世杰、钱端升 著"),
    "zhxd_32": _annotated_scan_spec("zhxd_32", "中华现代学术名著丛书（第一辑）·中国法律与中国社会", "瞿同祖 著"),
    "zhxd_33": _annotated_scan_spec("zhxd_33", "中华现代学术名著丛书（第一辑）·中国民治论", "鲍明钤 著 周馥昌 译"),
    "zhxd_34": _annotated_scan_spec("zhxd_34", "中华现代学术名著丛书（第一辑）·中国官僚政治研究", "王亚南 著"),
    "zhxd_35": _annotated_scan_spec("zhxd_35", "中华现代学术名著丛书（第一辑）·通货新论", "马寅初 著"),
    "zhxd_36": _annotated_scan_spec("zhxd_36", "中华现代学术名著丛书（第一辑）·中国经济思想史", "唐庆增 著"),
    "zhxd_37": _annotated_scan_spec("zhxd_37", "中华现代学术名著丛书（第一辑）·中国厘金史", "罗玉东 著"),
    "zhxd_38": _annotated_scan_spec("zhxd_38", "中华现代学术名著丛书（第一辑）·北平生活费之分析", "陶孟和 著"),
    "zhxd_39": _annotated_scan_spec("zhxd_39", "中华现代学术名著丛书（第一辑）·论社会学中国化", "吴文藻 著"),
    "zhxd_40": _annotated_scan_spec("zhxd_40", "中华现代学术名著丛书（第一辑）·第四种国家的出路", "吴景超 著"),
    "zhxd2_01": _annotated_scan_spec("zhxd2_01", "中华现代学术名著丛书（第二辑）·目录学发微，古书通例", "余嘉锡 著"),
    "zhxd2_02": _annotated_scan_spec("zhxd2_02", "中华现代学术名著丛书（第二辑）·积微居小学金石论丛", "杨树达 著"),
    "zhxd2_03": _annotated_scan_spec("zhxd2_03", "中华现代学术名著丛书（第二辑）·现代中国文学史（外一种：明代文学）", "钱基博 著"),
    "zhxd2_04": _annotated_scan_spec("zhxd2_04", "中华现代学术名著丛书（第二辑）·等韵源流", "赵荫棠 著"),
    "zhxd2_05": _annotated_scan_spec("zhxd2_05", "中华现代学术名著丛书（第二辑）·诗言志辨，经典常谈", "朱自清 著"),
    "zhxd2_06": _annotated_scan_spec("zhxd2_06", "中华现代学术名著丛书（第二辑）·话本小说概论", "胡士莹 著"),
    "zhxd2_07": _annotated_scan_spec("zhxd2_07", "中华现代学术名著丛书（第二辑）·司马迁之人格与风格　道教徒的诗人李白及其痛苦", "李长之 著"),
    "zhxd2_08": _annotated_scan_spec("zhxd2_08", "中华现代学术名著丛书（第二辑）·明清史讲义", "孟森 著"),
    "zhxd2_09": _annotated_scan_spec("zhxd2_09", "中华现代学术名著丛书（第二辑）·国史要义", "柳诒征 著"),
    "zhxd2_10": _annotated_scan_spec("zhxd2_10", "中华现代学术名著丛书（第二辑）·中国南洋交通史", "冯承钧 著"),
    "zhxd2_11": _annotated_scan_spec("zhxd2_11", "中华现代学术名著丛书（第二辑）·通史新义", "何炳松 著"),
    "zhxd2_12": _annotated_scan_spec("zhxd2_12", "中华现代学术名著丛书（第二辑）·魏晋清谈思想初论", "贺昌群 著"),
    "zhxd2_13": _annotated_scan_spec("zhxd2_13", "中华现代学术名著丛书（第二辑）·中国救荒史", "邓云特 著"),
    "zhxd2_14": _annotated_scan_spec("zhxd2_14", "中华现代学术名著丛书（第二辑）·认识论", "张东荪 著"),
    "zhxd2_15": _annotated_scan_spec("zhxd2_15", "中华现代学术名著丛书（第二辑）·科学方法论　科学概论", "王星拱 著"),
    "zhxd2_16": _annotated_scan_spec("zhxd2_16", "中华现代学术名著丛书（第二辑）·中国哲学史大纲", "胡适 著"),
    "zhxd2_17": _annotated_scan_spec("zhxd2_17", "中华现代学术名著丛书（第二辑）·知识论", "金岳霖 著"),
    "zhxd2_18": _annotated_scan_spec("zhxd2_18", "中华现代学术名著丛书（第二辑）·法相唯识学", "太虚 著"),
    "zhxd2_19": _annotated_scan_spec("zhxd2_19", "中华现代学术名著丛书（第二辑）·论希腊哲学", "陈康 著"),
    "zhxd2_20": _annotated_scan_spec("zhxd2_20", "中华现代学术名著丛书（第二辑）·康德的知识学", "齐良骥 著"),
    "zhxd2_21": _annotated_scan_spec("zhxd2_21", "中华现代学术名著丛书（第二辑）·中国文化的展望", "殷海光 著"),
    "zhxd2_22": _annotated_scan_spec("zhxd2_22", "中华现代学术名著丛书（第二辑）·中国道教史", "傅勤家 著"),
    "zhxd2_23": _annotated_scan_spec("zhxd2_23", "中华现代学术名著丛书（第二辑）·监狱学", "孙雄 编著"),
    "zhxd2_24": _annotated_scan_spec("zhxd2_24", "中华现代学术名著丛书（第二辑）·中国法制史概要", "陈顾远 著"),
    "zhxd2_25": _annotated_scan_spec("zhxd2_25", "中华现代学术名著丛书（第二辑）·新政治学大纲", "邓初民 著"),
    "zhxd2_26": _annotated_scan_spec("zhxd2_26", "中华现代学术名著丛书（第二辑）·财政学", "何廉、李锐 著"),
    "zhxd2_27": _annotated_scan_spec("zhxd2_27", "中华现代学术名著丛书（第二辑）·中国之棉纺织业", "方显廷 著"),
    "zhxd2_28": _annotated_scan_spec("zhxd2_28", "中华现代学术名著丛书（第二辑）·中国田制史", "万国鼎 著"),
    "zhxd2_29": _annotated_scan_spec("zhxd2_29", "中华现代学术名著丛书（第二辑）·南洋华侨与闽粤社会", "陈达 著"),
    "zhxd2_30": _annotated_scan_spec("zhxd2_30", "中华现代学术名著丛书（第二辑）·文化人类学", "林惠祥 著"),
    "zhxd3_01": _annotated_scan_spec("zhxd3_01", "中华现代学术名著丛书（第三辑）·中国小说史略（外一种：汉文学史纲要）", "鲁迅 著"),
    "zhxd3_02": _annotated_scan_spec("zhxd3_02", "中华现代学术名著丛书（第三辑）·现代吴语的研究", "赵元任 著"),
    "zhxd3_03": _annotated_scan_spec("zhxd3_03", "中华现代学术名著丛书（第三辑）·古典新义", "闻一多 著"),
    "zhxd3_04": _annotated_scan_spec("zhxd3_04", "中华现代学术名著丛书（第三辑）·谈艺录", "钱钟书 著"),
    "zhxd3_05": _annotated_scan_spec("zhxd3_05", "中华现代学术名著丛书（第三辑）·唐诗综论", "林庚 著"),
    "zhxd3_06": _annotated_scan_spec("zhxd3_06", "中华现代学术名著丛书（第三辑）·中古文学史论", "王瑶 著"),
    "zhxd3_07": _annotated_scan_spec("zhxd3_07", "中华现代学术名著丛书（第三辑）·中国近三百年学术史", "梁启超 著"),
    "zhxd3_08": _annotated_scan_spec("zhxd3_08", "中华现代学术名著丛书（第三辑）·通鉴胡注表微", "陈垣 著"),
    "zhxd3_09": _annotated_scan_spec("zhxd3_09", "中华现代学术名著丛书（第三辑）·隋唐制度渊源略论稿，唐代政治史述论稿", "陈寅恪 著"),
    "zhxd3_10": _annotated_scan_spec("zhxd3_10", "中华现代学术名著丛书（第三辑）·中国古代社会研究", "郭沫若 著"),
    "zhxd3_11": _annotated_scan_spec("zhxd3_11", "中华现代学术名著丛书（第三辑）·古史辨自序", "顾颉刚 著"),
    "zhxd3_12": _annotated_scan_spec("zhxd3_12", "中华现代学术名著丛书（第三辑）·安阳", "李济 著"),
    "zhxd3_13": _annotated_scan_spec("zhxd3_13", "中华现代学术名著丛书（第三辑）·绿营兵志", "罗尔纲 著"),
    "zhxd3_14": _annotated_scan_spec("zhxd3_14", "中华现代学术名著丛书（第三辑）·东汉的豪族", "杨联陞 著"),
    "zhxd3_15": _annotated_scan_spec("zhxd3_15", "中华现代学术名著丛书（第三辑）·佛道散论", "蒙文通 著"),
    "zhxd3_16": _annotated_scan_spec("zhxd3_16", "中华现代学术名著丛书（第三辑）·中国哲学史", "冯友兰 著"),
    "zhxd3_17": _annotated_scan_spec("zhxd3_17", "中华现代学术名著丛书（第三辑）·艺境", "宗白华 著"),
    "zhxd3_18": _annotated_scan_spec("zhxd3_18", "中华现代学术名著丛书（第三辑）·西方美学史", "朱光潜 著"),
    "zhxd3_19": _annotated_scan_spec("zhxd3_19", "中华现代学术名著丛书（第三辑）·近代唯心论简释", "贺麟 著"),
    "zhxd3_20": _annotated_scan_spec("zhxd3_20", "中华现代学术名著丛书（第三辑）·康德学述", "郑昕 著"),
    "zhxd3_21": _annotated_scan_spec("zhxd3_21", "中华现代学术名著丛书（第三辑）·历代刑法考", "沈家本 著"),
    "zhxd3_22": _annotated_scan_spec("zhxd3_22", "中华现代学术名著丛书（第三辑）·中国商事法", "刘朗泉 著"),
    "zhxd3_23": _annotated_scan_spec("zhxd3_23", "中华现代学术名著丛书（第三辑）·中国近百年政治史", "李剑农 著"),
    "zhxd3_24": _annotated_scan_spec("zhxd3_24", "中华现代学术名著丛书（第三辑）·中国政治思想史", "萧公权 著"),
    "zhxd3_25": _annotated_scan_spec("zhxd3_25", "中华现代学术名著丛书（第三辑）·中国国民所得（一九三三年）（外一种：国民所得概论）", "巫宝三 著"),
    "zhxd3_26": _annotated_scan_spec("zhxd3_26", "中华现代学术名著丛书（第三辑）·中国棉纺织史稿", "严中平 著"),
    "zhxd3_27": _annotated_scan_spec("zhxd3_27", "中华现代学术名著丛书（第三辑）·当代中国社会学", "孙本文 著"),
    "zhxd3_28": _annotated_scan_spec("zhxd3_28", "中华现代学术名著丛书（第三辑）·乡土中国，生育制度，乡土重建", "费孝通 著"),
    "zhxd3_29": _annotated_scan_spec("zhxd3_29", "中华现代学术名著丛书（第三辑）·滕固美术史论著三种", "滕固 著，沈宁 编"),
    "zhxd4_01": _annotated_scan_spec("zhxd4_01", "中华现代学术名著丛书（第四辑）·中国旧小说考证", "胡适 著，李小龙 编"),
    "zhxd4_02": _annotated_scan_spec("zhxd4_02", "中华现代学术名著丛书（第四辑）·文心雕龙札记", "黄侃 著"),
    "zhxd4_03": _annotated_scan_spec("zhxd4_03", "中华现代学术名著丛书（第四辑）·卢前曲学论著三种", "卢前 著，苗怀明 整理"),
    "zhxd4_04": _annotated_scan_spec("zhxd4_04", "中华现代学术名著丛书（第四辑）·孟姜女故事研究及其他", "顾颉刚 著，王煦华 编"),
    "zhxd4_05": _annotated_scan_spec("zhxd4_05", "中华现代学术名著丛书（第四辑）·唐五代西北方音", "罗常培 著"),
    "zhxd4_06": _annotated_scan_spec("zhxd4_06", "中华现代学术名著丛书（第四辑）·中国目录学史", "姚名达 著"),
    "zhxd4_07": _annotated_scan_spec("zhxd4_07", "中华现代学术名著丛书（第四辑）·校雠学", "向宗鲁 著"),
    "zhxd4_08": _annotated_scan_spec("zhxd4_08", "中华现代学术名著丛书（第四辑）·中国文法要略", "吕叔湘 著"),
    "zhxd4_09": _annotated_scan_spec("zhxd4_09", "中华现代学术名著丛书（第四辑）·清史探微", "郑天挺 著"),
    "zhxd4_10": _annotated_scan_spec("zhxd4_10", "中华现代学术名著丛书（第四辑）·中国文化史", "陈登原 著"),
    "zhxd4_11": _annotated_scan_spec("zhxd4_11", "中华现代学术名著丛书（第四辑）·中国文化与中国的兵", "雷海宗 著"),
    "zhxd4_12": _annotated_scan_spec("zhxd4_12", "中华现代学术名著丛书（第四辑）·佛学研究十八篇", "梁启超 著"),
    "zhxd4_13": _annotated_scan_spec("zhxd4_13", "中华现代学术名著丛书（第四辑）·中国景教", "朱谦之 著"),
    "zhxd4_14": _annotated_scan_spec("zhxd4_14", "中华现代学术名著丛书（第四辑）·德国古典美学", "蒋孔阳 著"),
    "zhxd4_15": _annotated_scan_spec("zhxd4_15", "中华现代学术名著丛书（第四辑）·神学四讲", "赵紫宸 著"),
    "zhxd4_16": _annotated_scan_spec("zhxd4_16", "中华现代学术名著丛书（第四辑）·法律哲学导论", "居正 著"),
    "zhxd4_17": _annotated_scan_spec("zhxd4_17", "中华现代学术名著丛书（第四辑）·民国司法志", "汪楫宝 著"),
    "zhxd4_18": _annotated_scan_spec("zhxd4_18", "中华现代学术名著丛书（第四辑）·国际法大纲", "周鲠生 著"),
    "zhxd4_19": _annotated_scan_spec("zhxd4_19", "中华现代学术名著丛书（第四辑）·罗马法原论", "周枏 著"),
    "zhxd4_20": _annotated_scan_spec("zhxd4_20", "中华现代学术名著丛书（第四辑）·马克思的政治思想", "吴恩裕 著"),
    "zhxd4_21": _annotated_scan_spec("zhxd4_21", "中华现代学术名著丛书（第四辑）·欧美各国现行宪法析要", "龚钺 著"),
    "zhxd4_22": _annotated_scan_spec("zhxd4_22", "中华现代学术名著丛书（第四辑）·经济史：历史观与方法论", "吴承明 著"),
    "zhxd4_23": _annotated_scan_spec("zhxd4_23", "中华现代学术名著丛书（第四辑）·从古典经济学派到马克思：若干主要学说发展论略", "陈岱孙 著"),
    "zhxd4_24": _annotated_scan_spec("zhxd4_24", "中华现代学术名著丛书（第四辑）·中国历史上的基本经济区", "冀朝鼎 著，朱诗鳌 译"),
    "zhxd4_25": _annotated_scan_spec("zhxd4_25", "中华现代学术名著丛书（第四辑）·中国教育改造", "陶行知 著"),
    "zhxd4_26": _annotated_scan_spec("zhxd4_26", "中华现代学术名著丛书（第四辑）·平民教育与乡村建设运动", "晏阳初 著，宋恩荣 编"),
    "zhxd4_27": _annotated_scan_spec("zhxd4_27", "中华现代学术名著丛书（第四辑）·中国教育制度沿革史", "郭秉文 著，储朝晖 译"),
    "zhxd5_01": _annotated_scan_spec("zhxd5_01", "中华现代学术名著丛书（第五辑）·乡村建设理论", "梁漱溟 著"),
    "zhxd5_02": _annotated_scan_spec("zhxd5_02", "中华现代学术名著丛书（第五辑）·中国婚姻史", "陈顾远 著"),
    "zhxd5_03": _annotated_scan_spec("zhxd5_03", "中华现代学术名著丛书（第五辑）·论道", "金岳霖 著"),
    "zhxd5_04": _annotated_scan_spec("zhxd5_04", "中华现代学术名著丛书（第五辑）·基督教与中国文化", "吴雷川 著"),
    "zhxd5_05": _annotated_scan_spec("zhxd5_05", "中华现代学术名著丛书（第五辑）·幼稚园教材研究，幼稚教育新论", "张雪门 著"),
    "zhxd5_06": _annotated_scan_spec("zhxd5_06", "中华现代学术名著丛书（第五辑）·唐代进士行卷与文学，古诗考索", "程千帆 著"),
    "zhxd5_07": _annotated_scan_spec("zhxd5_07", "中华现代学术名著丛书（第五辑）·南朝文学与北朝文学研究", "曹道衡 著"),
    "zhxd5_08": _annotated_scan_spec("zhxd5_08", "中华现代学术名著丛书（第五辑）·寄簃文存", "沈家本 著"),
    "zhxd5_09": _annotated_scan_spec("zhxd5_09", "中华现代学术名著丛书（第五辑）·先秦政治思想史", "梁启超 著"),
    "zhxd5_10": _annotated_scan_spec("zhxd5_10", "中华现代学术名著丛书（第五辑）·近代中国留学史，近代中国教育思想史", "舒新城 编著"),
    "zhxd5_11": _annotated_scan_spec("zhxd5_11", "中华现代学术名著丛书（第五辑）·中国妇女生活史", "陈东原 著"),
    "zhxd5_12": _annotated_scan_spec("zhxd5_12", "中华现代学术名著丛书（第五辑）·隋唐史", "岑仲勉 著"),
    "zhxd5_13": _annotated_scan_spec("zhxd5_13", "中华现代学术名著丛书（第五辑）·道教史", "许地山 著"),
    "zhxd5_14": _annotated_scan_spec("zhxd5_14", "中华现代学术名著丛书（第五辑）·中国天主教传教史概论", "徐宗泽 著"),
    "zhxd5_15": _annotated_scan_spec("zhxd5_15", "中华现代学术名著丛书（第五辑）·中国史学通论", "朱希祖 著；周文玖 选编"),
    "zhxd5_16": _annotated_scan_spec("zhxd5_16", "中华现代学术名著丛书（第五辑）·孔门理财学", "陈焕章 著　韩华 译"),
    "zhxd5_17": _annotated_scan_spec("zhxd5_17", "中华现代学术名著丛书（第五辑）·中国经济原论", "王亚南 著"),
    "zhxd5_18": _annotated_scan_spec("zhxd5_18", "中华现代学术名著丛书（第五辑）·上海工业化研究", "刘大钧 著"),
    "zhxd5_19": _annotated_scan_spec("zhxd5_19", "中华现代学术名著丛书（第五辑）·中国法律在东亚诸国之影响", "杨鸿烈 著"),
    "zhxd5_20": _annotated_scan_spec("zhxd5_20", "中华现代学术名著丛书（第五辑）·金翼：中国家族制度的社会学研究", "林耀华（Yueh-hwa Lin） 著，庄孔韶、林宗成 译"),
    "zhxd5_21": _annotated_scan_spec("zhxd5_21", "中华现代学术名著丛书（第五辑）·上古音研究", "李方桂 著"),
    "zhxd5_22": _annotated_scan_spec("zhxd5_22", "中华现代学术名著丛书（第五辑）·训诂学概论", "齐佩瑢 著"),
    "zhxd5_23": _annotated_scan_spec("zhxd5_23", "中华现代学术名著丛书（第五辑）·词史", "刘毓盘 著"),
    "zhxd5_24": _annotated_scan_spec("zhxd5_24", "中华现代学术名著丛书（第五辑）·元白诗笺证稿", "陈寅恪 著"),
    "zhxd5_25": _annotated_scan_spec("zhxd5_25", "中华现代学术名著丛书（第五辑）·从诗到曲", "郑骞 著，曾永义 编"),
    "zhxd5_26": _annotated_scan_spec("zhxd5_26", "中华现代学术名著丛书（第五辑）·文化与人生", "贺麟 著"),
    "zhxd5_27": _annotated_scan_spec("zhxd5_27", "中华现代学术名著丛书（第五辑）·中国地理学史（先秦至明代）", "王成组 著"),
    "zhxd6_01": _annotated_scan_spec("zhxd6_01", "中华现代学术名著丛书（第六辑）·中国教育财政之改进：关于其重建中主要问题的事实分析", "陈友松 著　方辉盛等 译"),
    "zhxd6_02": _annotated_scan_spec("zhxd6_02", "中华现代学术名著丛书（第六辑）·等不等观杂录", "杨文会 著"),
    "zhxd6_03": _annotated_scan_spec("zhxd6_03", "中华现代学术名著丛书（第六辑）·中国封建社会", "瞿同祖 著"),
    "zhxd6_04": _annotated_scan_spec("zhxd6_04", "中华现代学术名著丛书（第六辑）·宋元明讲唱文学", "叶德均 著"),
    "zhxd6_05": _annotated_scan_spec("zhxd6_05", "中华现代学术名著丛书（第六辑）·法律教育", "孙晓楼 著　王健 校订"),
    "zhxd6_06": _annotated_scan_spec("zhxd6_06", "中华现代学术名著丛书（第六辑）·中国宗教思想史大纲", "王治心 著　赵建功 校订"),
    "zhxd6_07": _annotated_scan_spec("zhxd6_07", "中华现代学术名著丛书（第六辑）·中国伶人血缘之研究，明清两代嘉兴的望族", "潘光旦 著"),
    "zhxd6_08": _annotated_scan_spec("zhxd6_08", "中华现代学术名著丛书（第六辑）·社会主义经济论稿", "孙冶方 著"),
    "zhxd6_09": _annotated_scan_spec("zhxd6_09", "中华现代学术名著丛书（第六辑）·中国史纲", "张荫麟 著；徐规 校；周文玖 补编"),
    "zhxd6_10": _annotated_scan_spec("zhxd6_10", "中华现代学术名著丛书（第六辑）·理学纲要", "吕思勉 著"),
    "zhxd6_11": _annotated_scan_spec("zhxd6_11", "中华现代学术名著丛书（第六辑）·齐如山国剧论丛", "齐如山 著"),
    "zhxd6_12": _annotated_scan_spec("zhxd6_12", "中华现代学术名著丛书（第六辑）·藏族宗教史之实地研究", "李安宅 著"),
    "zhxd6_13": _annotated_scan_spec("zhxd6_13", "中华现代学术名著丛书（第六辑）·先秦文学，中国文学史讲义", "游国恩 著"),
    "zhxd6_14": _annotated_scan_spec("zhxd6_14", "中华现代学术名著丛书（第六辑）·晚照楼论文集", "马茂元 著"),
    "zhxd6_15": _annotated_scan_spec("zhxd6_15", "中华现代学术名著丛书（第六辑）·中国文学发展史", "刘大杰 著"),
    "zhxd6_16": _annotated_scan_spec("zhxd6_16", "中华现代学术名著丛书（第六辑）·岳飞传", "邓广铭 著"),
    "zhxd6_17": _annotated_scan_spec("zhxd6_17", "中华现代学术名著丛书（第六辑）·中国乡约制度", "杨开道 著"),
    "zhxd6_18": _annotated_scan_spec("zhxd6_18", "中华现代学术名著丛书（第六辑）·古器物中的古代文化制度", "徐中舒 著；徐亮工 编"),
    "zhxd6_19": _annotated_scan_spec("zhxd6_19", "中华现代学术名著丛书（第六辑）·中国文学批评史", "罗根泽 著"),
    "zhxd6_20": _annotated_scan_spec("zhxd6_20", "中华现代学术名著丛书（第六辑）·中国社会之史的分析（外一种：婚姻与家族）", "陶希圣 著"),
    "zhxd6_21": _annotated_scan_spec("zhxd6_21", "中华现代学术名著丛书（第六辑）·变态心理学派别", "朱光潜 著"),
    "zhxd6_22": _annotated_scan_spec("zhxd6_22", "中华现代学术名著丛书（第六辑）·墨学源流", "方授楚 著"),
    "zhxd6_23": _annotated_scan_spec("zhxd6_23", "中华现代学术名著丛书（第六辑）·西域史地考古论集", "黄文弼 著，黄烈 编"),
    "zhxd6_24": _annotated_scan_spec("zhxd6_24", "中华现代学术名著丛书（第六辑）·欧化东渐史", "张星烺 著"),
    "zhxd6_25": _annotated_scan_spec("zhxd6_25", "中华现代学术名著丛书（第六辑）·中国佛教史", "蒋维乔 著"),
    "zhxd6_26": _annotated_scan_spec("zhxd6_26", "中华现代学术名著丛书（第六辑）·胡惟庸党案考", "吴晗 著"),
    "zhxd6_27": _annotated_scan_spec("zhxd6_27", "中华现代学术名著丛书（第六辑）·两汉经学今古文平议", "钱穆 著"),
    "zhxd6_28": _annotated_scan_spec("zhxd6_28", "中华现代学术名著丛书（第六辑）·欧阳竟无内外学", "欧阳竟无 著"),
    "zhxd6_29": _annotated_scan_spec("zhxd6_29", "中华现代学术名著丛书（第六辑）·古代神话与民族", "丁山 著"),
    "zhxd6_30": _annotated_scan_spec("zhxd6_30", "中华现代学术名著丛书（第六辑）·旧石器时代之艺术", "裴文中 著"),
    "zhxd6_31": _annotated_scan_spec("zhxd6_31", "中华现代学术名著丛书（第六辑）·财政学总论", "陈启修 著"),
    "zhxd6_32": _annotated_scan_spec("zhxd6_32", "中华现代学术名著丛书（第六辑）·汉魏两晋南北朝佛教史", "汤用彤 著"),
    "zhxd6_33": _annotated_scan_spec("zhxd6_33", "中华现代学术名著丛书（第六辑）·汉书窥管", "杨树达 著"),
    "zhxd6_34": _annotated_scan_spec("zhxd6_34", "中华现代学术名著丛书（第六辑）·中国哲学大纲", "张岱年 著"),
    "zhxd6_35": _annotated_scan_spec("zhxd6_35", "中华现代学术名著丛书（第六辑）·唐代长安与西域文明", "向达 著"),
    "zhxd6_36": _annotated_scan_spec("zhxd6_36", "中华现代学术名著丛书（第六辑）·先秦诸子系年", "钱穆 著"),
    "zhxd6_37": _annotated_scan_spec("zhxd6_37", "中华现代学术名著丛书（第六辑）·小屯、龙山与仰韶", "梁思永 著"),
    "zhxd6_38": _annotated_scan_spec("zhxd6_38", "中华现代学术名著丛书（第六辑）·中国疆域沿革史", "顾颉刚、史念海 著"),
    "nbls_1": {**_scan_spec("nbls_1", "那不勒斯四部曲·我的天才女友", "［意］埃莱娜·费兰特 著，陈英 译"), "sub_vertical": True},
    "nbls_2": {**_scan_spec("nbls_2", "那不勒斯四部曲·新名字的故事", "［意］埃莱娜·费兰特 著，陈英 译"), "sub_vertical": True},
    "nbls_3": {**_scan_spec("nbls_3", "那不勒斯四部曲·离开的，留下的", "［意］埃莱娜·费兰特 著，陈英 译"), "sub_vertical": True},
    "nbls_4": {**_scan_spec("nbls_4", "那不勒斯四部曲·失踪的孩子", "［意］埃莱娜·费兰特 著，陈英 译"), "sub_vertical": True},
    "sxs_zhou": _scan_spec("sxs_zhou", "3小时读懂周朝", "姜若木 编著"),
    "sxs_qin": _scan_spec("sxs_qin", "3小时读懂秦朝", "姜若木 编著"),
    "sxs_han": _scan_spec("sxs_han", "3小时读懂汉朝", "姜若木 编著"),
    "sxs_sanguo": _scan_spec("sxs_sanguo", "3小时读懂三国", "姜若木 编著"),
    "sxs_jin": _scan_spec("sxs_jin", "3小时读懂晋朝", "姜若木 编著"),
    "sxs_nanbeichao": _scan_spec("sxs_nanbeichao", "3小时读懂南北朝", "姜若木 编著"),
    "sxs_tang": _scan_spec("sxs_tang", "3小时读懂唐朝", "姜若木 编著"),
    "sxs_song": _scan_spec("sxs_song", "3小时读懂宋朝", "姜若木 编著"),
    "sxs_yuan": _scan_spec("sxs_yuan", "3小时读懂元朝", "姜若木 编著"),
    "sxs_ming": _scan_spec("sxs_ming", "3小时读懂明朝", "姜若木 编著"),
    "sxs_qing": _scan_spec("sxs_qing", "3小时读懂清朝", "姜若木 编著"),
    "sjdp_zhongguo": _scan_spec("sjdp_zhongguo", "世界短篇小说精品文库·中国卷", "柳鸣九 主编，杨义 编选"),
    "sjdp_riben": _scan_spec("sjdp_riben", "世界短篇小说精品文库·日本卷", "柳鸣九 主编，高慧勤 编选"),
    "sjdp_yindu": _scan_spec("sjdp_yindu", "世界短篇小说精品文库·印度卷", "柳鸣九 主编，周志宽 编选"),
    "sjdp_alabo": _scan_spec("sjdp_alabo", "世界短篇小说精品文库·阿拉伯卷", "柳鸣九 主编，郅溥浩 编选"),
    "sjdp_eluosi": _scan_spec("sjdp_eluosi", "世界短篇小说精品文库·俄罗斯卷（上）", "柳鸣九 主编，钱善行 编选"),
    "sjdp_dongou": _scan_spec("sjdp_dongou", "世界短篇小说精品文库·东欧卷", "柳鸣九 主编，张振辉、陈九瑛 编选"),
    "sjdp_deyu": _scan_spec("sjdp_deyu", "世界短篇小说精品文库·德语国家卷", "柳鸣九 主编，韩耀成 编选"),
    "sjdp_faguo": _scan_spec("sjdp_faguo", "世界短篇小说精品文库·法国卷（上）", "柳鸣九 主编，柳鸣九 编选"),
    "sjdp_yidali": _scan_spec("sjdp_yidali", "世界短篇小说精品文库·意大利卷", "柳鸣九 主编，吕同六 编选"),
    "sjdp_xibanya": _scan_spec("sjdp_xibanya", "世界短篇小说精品文库·西班牙卷", "柳鸣九 主编，许铎 编选"),
    "sjdp_yingguo": _scan_spec("sjdp_yingguo", "世界短篇小说精品文库·英国卷", "柳鸣九 主编，朱虹 编选"),
    "sjdp_meijia": _scan_spec("sjdp_meijia", "世界短篇小说精品文库·美国、加拿大卷", "柳鸣九 主编，刘象愚 编选"),
    "sjdp_lamei": _scan_spec("sjdp_lamei", "世界短篇小说精品文库·拉美卷", "柳鸣九 主编，陈众议 编选"),
    "sjdp_aoxin": _scan_spec("sjdp_aoxin", "世界短篇小说精品文库·澳大利亚、新西兰卷", "柳鸣九 主编，朱炯强 沈正明 编选"),
    "zgzx_xianqin": _scan_spec("zgzx_xianqin", "中国历代哲学文选·先秦编", "中国科学院哲学研究所中国哲学史组、北京大学哲学系中国哲学史教研室 编"),
    "zgzx_lianghan": _scan_spec("zgzx_lianghan", "中国历代哲学文选·两汉隋唐编", "中国科学院哲学研究所中国哲学史组、北京大学哲学系中国哲学史教研室 编"),
    "zgzx_songyuanming": _scan_spec("zgzx_songyuanming", "中国历代哲学文选·宋元明编", "中国科学院哲学研究所中国哲学史组、北京大学哲学系中国哲学史教研室 编"),
    "zgzx_qing": _scan_spec("zgzx_qing", "中国历代哲学文选·清代近代编", "中国科学院哲学研究所中国哲学史组、北京大学哲学系中国哲学史教研室 编"),
    "zglw_1": _scan_spec("zglw_1", "中国历代文论选·第一册", "郭绍虞 主编"),
    "zglw_2": _scan_spec("zglw_2", "中国历代文论选·第二册", "郭绍虞 主编"),
    "zglw_3": _scan_spec("zglw_3", "中国历代文论选·第三册", "郭绍虞 主编"),
    "zglw_4": _scan_spec("zglw_4", "中国历代文论选·第四册", "郭绍虞 主编"),
    "zgxd_hushi": _scan_spec("zgxd_hushi", "中国现代作家选集·胡适", "易竹贤 编"),
    "zgxd_bingxin": _scan_spec("zgxd_bingxin", "中国现代作家选集·冰心", "冰心 著，卓如 编"),
    "zgxd_wangtongzhao": _scan_spec("zgxd_wangtongzhao", "中国现代作家选集·王统照", "冯光廉 刘增人 编"),
    "zgxd_yupingbo": _scan_spec("zgxd_yupingbo", "中国现代作家选集·俞平伯", "乐齐 编"),
    "zgxd_zhuziqing": _scan_spec("zgxd_zhuziqing", "中国现代作家选集·朱自清", "朱自清 著，朱乔森 编"),
    "zgxd_yeshengtao": _scan_spec("zgxd_yeshengtao", "中国现代作家选集·叶圣陶", "叶圣陶 著，叶至善 编"),
    "zgxd_luyin": _scan_spec("zgxd_luyin", "中国现代作家选集·庐隐", "庐隐 著，肖凤 编"),
    "zgxd_zhuxiang": _scan_spec("zgxd_zhuxiang", "中国现代作家选集·朱湘", "朱湘 著，孙玉石 编"),
    "zgxd_maodun": _scan_spec("zgxd_maodun", "中国现代作家选集·茅盾", "茅盾 著，庄钟庆 编"),
    "zgxd_dingling": _scan_spec("zgxd_dingling", "中国现代作家选集·丁玲", "丁玲 著，杨桂欣 编"),
    "zgxd_daiwangshu": _scan_spec("zgxd_daiwangshu", "中国现代作家选集·戴望舒", "戴望舒 著，施蛰存、应国靖、盛美娣 编"),
    "zgxd_bianzhilin": _scan_spec("zgxd_bianzhilin", "中国现代作家选集·卞之琳", "张曼仪 编"),
    "zgxd_aiqing": _scan_spec("zgxd_aiqing", "中国现代作家选集·艾青", "艾青 著　高瑛 编"),
    "zgxd_shating": _scan_spec("zgxd_shating", "中国现代作家选集·沙汀", "沙汀 著 张大明 编"),
    "zgxd_aiwu": _scan_spec("zgxd_aiwu", "中国现代作家选集·艾芜", "艾芜 著 胡德培 编"),
    "zgxd_xiaohong": _scan_spec("zgxd_xiaohong", "中国现代作家选集·萧红", "萧红 著，王述、盛绮云 编"),
    "zgxd_xiaoqian": _scan_spec("zgxd_xiaoqian", "中国现代作家选集·萧乾", "萧乾 编"),
    "zgxd_keling": _scan_spec("zgxd_keling", "中国现代作家选集·柯灵", "柯灵 著，王继权、姚国华 编"),
    "zgxs_jiangguangci": _scan_spec("zgxs_jiangguangci", "蒋光慈小说经典", "蒋光慈 著"),
    "zgxs_huyepin": _scan_spec("zgxs_huyepin", "胡也频小说经典", "胡也频 著"),
    "zgxs_yezi": _scan_spec("zgxs_yezi", "叶紫小说经典", "叶紫 著"),
    "zgxs_shipingmei": _scan_spec("zgxs_shipingmei", "中国现代小说经典文库·石评梅、冯铿卷", "石评梅、冯铿 著"),
    "zgxs_liunaou": _scan_spec("zgxs_liunaou", "中国现代小说经典文库·刘呐鸥、章衣萍卷", "刘呐鸥、章衣萍 著"),
    "zgxs_mushiying": _scan_spec("zgxs_mushiying", "穆时英小说经典", "穆时英 著"),
    "zgxs_tenggu": _scan_spec("zgxs_tenggu", "滕固小说经典", "滕固 著"),
    "zgsw_luxun": _scan_spec("zgsw_luxun", "中国现代散文经典文库·鲁迅卷", "鲁迅 著"),
    "zgsw_qianxuantong": _scan_spec("zgsw_qianxuantong", "中国现代散文经典文库·钱玄同卷", "钱玄同 著"),
    "zgsw_yudafu": _scan_spec("zgsw_yudafu", "中国现代散文经典文库·郁达夫散文经典", "郁达夫 著"),
    "zgsw_xuzhimo": _scan_spec("zgsw_xuzhimo", "中国现代散文经典文库·徐志摩卷", "徐志摩 著"),
    "zgsw_lishutong": _scan_spec("zgsw_lishutong", "中国现代散文经典文库·李叔同、章衣萍卷", "章衣萍、李叔同 著"),
    "zgsw_shipingmei": _scan_spec("zgsw_shipingmei", "中国现代散文经典文库·石评梅卷", "石评梅 著"),
    "zgsw_liangyuchun": _scan_spec("zgsw_liangyuchun", "中国现代散文经典文库·梁遇春卷", "梁遇春 著"),
    "zgsw_zoutaofen": _scan_spec("zgsw_zoutaofen", "中国现代散文经典文库·邹韬奋卷", "邹韬奋 著"),
    "zgsw_yezi": _scan_spec("zgsw_yezi", "中国现代散文经典文库·叶紫卷", "叶紫 著"),
    "zzp_zuihou": _scan_spec("zzp_zuihou", "最后的幸福（张资平情爱作品系列）", "张资平 著"),
    "ybsd_1": _scan_spec("ybsd_1", "俄罗斯白银时代文学史·第1卷", "俄罗斯科学院高尔基世界文学研究所 集体编写，谷羽、王亚民等 译"),
    "ybsd_2": _scan_spec("ybsd_2", "俄罗斯白银时代文学史·第2卷", "俄罗斯科学院高尔基世界文学研究所 集体编写；谷羽、王亚民 等译"),
    "ybsd_3": _scan_spec("ybsd_3", "俄罗斯白银时代文学史·第3卷", "［俄］弗·凯尔德士 主编　谷羽 等 译"),
    "ybsd_4": _scan_spec("ybsd_4", "俄罗斯白银时代文学史·第4卷", "俄罗斯科学院高尔基世界文学研究所 集体编写，谷羽、王亚民等 译"),
    "tlcj_1": _scan_spec("tlcj_1", "托洛茨基：先知三部曲·第一卷 武装的先知", "［波］伊萨克·多伊彻 著，王国龙 等译"),
    "tlcj_2": _scan_spec("tlcj_2", "托洛茨基：先知三部曲·第二卷 被解除武装的先知", "［波］伊萨克·多伊彻 著，周任辛 译"),
    "tlcj_3": _scan_spec("tlcj_3", "托洛茨基：先知三部曲·第三卷 流亡的先知", "伊萨克·多伊彻 著，施用勤、张冰、刘虎 译"),
    "zzp_hongwu": _scan_spec("zzp_hongwu", "红雾（张资平情爱作品系列）", "张资平 著"),
    "zzp_changtu": _scan_spec("zzp_changtu", "长途（张资平情爱作品系列）", "张资平 著"),
    "zzp_qingchun": _scan_spec("zzp_qingchun", "青春的悲哀（张资平情爱作品系列）", "张资平 著"),
    "zzp_heilian": _scan_spec("zzp_heilian", "黑恋（张资平情爱作品系列）", "张资平 著"),
    "xdmj_bian": {**_scan_spec("xdmj_bian", "现代名家名作全集·许地山小说全集", "许地山 著"), "sub_vertical": True},
    "xdmj_xiaohong": _scan_spec("xdmj_xiaohong", "现代名家名作全集·萧红小说全集", "萧红 著"),
    "xdmj_xiaopin": _scan_spec("xdmj_xiaopin", "现代名家名作全集·徐志摩绝妙小品文", "徐志摩 著，中国作家协会创作研究部 选编"),
    "mjsw_libai": _scan_spec("mjsw_libai", "中国古代名家诗文集·李白集", "李白 著"),
    "mjsw_dufu": _scan_spec("mjsw_dufu", "中国古代名家诗文集·杜甫集", "杜甫 著"),
    "mjsw_hanyu": _scan_spec("mjsw_hanyu", "中国古代名家诗文集·韩愈集", "韩愈 著"),
    "mjsw_liuzongyuan": _scan_spec("mjsw_liuzongyuan", "中国古代名家诗文集·柳宗元集", "柳宗元 著"),
    "mjsw_baijuyi": _scan_spec("mjsw_baijuyi", "中国古代名家诗文集·白居易集", "白居易 著"),
    "mjsw_dumu": _scan_spec("mjsw_dumu", "中国古代名家诗文集·杜牧集", "杜牧 著"),
    "mjsw_ouyangxiu": _scan_spec("mjsw_ouyangxiu", "中国古代名家诗文集·欧阳修集", "欧阳修 著"),
    "mjsw_sushi": _scan_spec("mjsw_sushi", "中国古代名家诗文集·苏轼集", "苏轼 著"),
    "ltlq_v2": _scan_spec("ltlq_v2", "从亚里士多德到奥古斯丁", "［美］大卫·福莱 主编，冯俊等 译"),
    "ltlq_v3": _scan_spec("ltlq_v3", "中世纪哲学", "［英］约翰·马仁邦 主编，孙毅等 译"),
    "ltlq_v4": _scan_spec("ltlq_v4", "文艺复兴和17世纪理性主义", "［英］G.H.R.帕金森 主编，田平等 译"),
    "ltlq_v5": _scan_spec("ltlq_v5", "英国哲学和启蒙时代", "［英］斯图亚特·布朗 主编，高新民等 译"),
    "ltlq_v6": _scan_spec("ltlq_v6", "德国唯心主义时代", "［美］罗伯特·C·所罗门、凯特林·M·希金斯 主编，储昭华等 译"),
    "ltlq_v7": _scan_spec("ltlq_v7", "19世纪哲学", "［新加坡］C.L.腾 主编，刘永红等 译"),
    "ltlq_v8": _scan_spec("ltlq_v8", "20世纪大陆哲学", "［爱尔兰］理查德·柯尔内 主编，鲍建竹等 译"),
    "ltlq_v9": _scan_spec("ltlq_v9", "20世纪科学、逻辑和数学哲学", "［加］斯图亚特·G·杉克尔 主编，江怡等 译"),
    "ltlq_v10": _scan_spec("ltlq_v10", "20世纪意义、知识和价值哲学", "［加］约翰·V·康菲尔德 主编，江怡等 译"),
    "pusonglingchuanqi": _scan_spec("pusonglingchuanqi", "蒲松龄传奇", "熊文祥 著"),
    "libaishixuan": _annotated_scan_spec("libaishixuan", "李白诗选", "薛天纬 选注"),
    "songcisanbaishoujianzhu": _annotated_scan_spec("songcisanbaishoujianzhu", "宋词三百首笺注", "唐圭璋 笺注"),
    "sushishicixuan": _annotated_scan_spec("sushishicixuan", "苏轼诗词选", "陈迩冬 选注"),
    "tangsongcijianshi": _annotated_scan_spec("tangsongcijianshi", "唐宋词简释", "唐圭璋 选释"),
    "jinyuanmingqingcixuan": _annotated_scan_spec("jinyuanmingqingcixuan", "金元明清词选", "夏承焘、张璋 编选"),
    "songshixuanzhu": _annotated_scan_spec("songshixuanzhu", "宋诗选注", "钱锺书 选注"),
    "yuanzhenshiwenxuan": _annotated_scan_spec("yuanzhenshiwenxuan", "元稹诗文选", "杨军、文笙、吕燕芳 选注"),
    "xinqijicixuan": _annotated_scan_spec("xinqijicixuan", "辛弃疾词选", "朱德才 选注"),
    "wangweishixuan": _annotated_scan_spec("wangweishixuan", "王维诗选", "陈铁民 选注"),
    "yuefushixuan": _annotated_scan_spec("yuefushixuan", "乐府诗选", "曹道衡 选注"),
    "yuanrenzajuxuan": _annotated_scan_spec("yuanrenzajuxuan", "元人杂剧选", "顾学颉 选注"),
    "hanyushixuan": _annotated_scan_spec("hanyushixuan", "韩愈诗选", "陈迩冬 选注"),
    "dufushixuanzhu": _annotated_scan_spec("dufushixuanzhu", "杜甫诗选注（增补本）", "萧涤非 选注，萧光干、萧海川 辑补"),
    "shijixuan": _annotated_scan_spec("shijixuan", "史记选", "王伯祥 选注"),
    "liuyongcixuanzhu": _annotated_scan_spec("liuyongcixuanzhu", "柳永词选注", "张惠民、张进 选注"),
    "zgguxijuxuan": _annotated_scan_spec("zgguxijuxuan", "中国古代戏剧选", "宁希元、宁恢 选注"),
    "gongzizhenxuanji": _annotated_scan_spec("gongzizhenxuanji", "龚自珍选集", "孙钦善 选注"),
    "qiujinxuanji": _annotated_scan_spec("qiujinxuanji", "秋瑾选集（增订本）", "［清］秋瑾 著；郭延礼、郭蓁 选注"),
    "chutangsijieshixuan": _annotated_scan_spec("chutangsijieshixuan", "初唐四杰诗选", "倪木兴 选注"),
    "guanhanqingxuanji": _annotated_scan_spec("guanhanqingxuanji", "关汉卿选集（修订版）", "康保成、李树玲 选注"),
    "dufushixuan": _annotated_scan_spec("dufushixuan", "杜甫诗选", "山东大学中文系古典文学教研室 选注，袁世硕等 修订"),
    "tangwenxuan": _annotated_scan_spec("tangwenxuan", "唐文选", "李浩 选，阎琦、李浩、李芳民 注释"),
    "erqiannianjian": _scan_spec("erqiannianjian", "二千年间", "胡绳 著"),
    "fojiaoshijieguan": _scan_spec("fojiaoshijieguan", "佛教世界观", "明贤法师 著"),
    "gebenhagen_qingchen": _scan_spec("gebenhagen_qingchen", "清晨", "［丹麦］托芙·迪特莱弗森 著 刘奕奕 译"),
    "gebenhagen_mingliang": _scan_spec("gebenhagen_mingliang", "所有明亮的梦", "［丹麦］托芙·迪特莱弗森 著 刘奕奕 译"),
    "gebenhagen_baizhou": _scan_spec("gebenhagen_baizhou", "白昼坠落", "［丹麦］托芙·迪特莱弗森 著 刘奕奕 译"),
    "huashu_lingmu": _scan_spec("huashu_lingmu", "献给爱与子宫的花束", "［日］铃木凉美 著　蕾克 译"),
    "jiushixin": _scan_spec("jiushixin", "九诗心：暗夜里的文学启明", "黄晓丹 著"),
    "lingtingsahala": _scan_spec("lingtingsahala", "聆听撒哈拉的歌声：三毛传", "田梦 著"),
    "lwgrkfzzl": _scan_spec("lwgrkfzzl", "论我国人口发展战略", "梁中堂 著"),
    "makewaerduo": _scan_spec("makewaerduo", "马可瓦尔多", "［意］伊塔洛·卡尔维诺 著　马小漠 译"),
    "mayinchukao": _scan_spec("mayinchukao", "马寅初考", "梁中堂 著"),
    "mingrenzhuan": _scan_spec("mingrenzhuan", "名人传", "［法］罗曼·罗兰 著　陈筱卿 译"),
    "muriyaoguang": _scan_spec("muriyaoguang", "暮日耀光：张居正与明代中后期政局", "韦庆远 著"),
    "renkousuzhi": _scan_spec("renkousuzhi", "人口素质论", "梁中堂 等著"),
    "renkouxue": _scan_spec("renkouxue", "人口学", "梁中堂 著"),
    "sanmaozhuan_lxg": _scan_spec("sanmaozhuan_lxg", "三毛传：带着丰满的自己去流浪", "林小光 著"),
    "xiaobang": _scan_spec("xiaobang", "肖邦：生平与时代", "［英］艾伦·沃克 著　胡韵迪 译"),
    "yujianmozhate": _scan_spec("yujianmozhate", "遇见莫扎特：从神童到大师的音乐人生", "［英］保罗·约翰逊 著 成铨 译"),
    "zgrkwt": _scan_spec("zgrkwt", "中国人口问题的“热点”——人口理论、发展战略和生育政策", "梁中堂 著"),
    "zgshenhua_shang": _scan_spec("zgshenhua_shang", "东北、西南族群创世神话及其文化", "王孝廉 著"),
    "zgshenhua_xia": _scan_spec("zgshenhua_xia", "中原民族的神话与信仰", "王孝廉 著"),
    "zuochongyoutu": _scan_spec("zuochongyoutu", "左冲右突：现代政治激流中的中国知识分子", "许纪霖 著"),
}
# 首页卡片上的书籍简介：只写书本身。
BOOK_INTRO = {
    "wangguodiwang": "李祖德主编，黄山书社1993年出版。选编夏桀至清宣统帝溥仪共二十一位亡国之君，各立一传，写其即位、失政与覆亡的经过，是《中国历代开国帝王传》的姊妹篇。",
    "kaiguodiwang": "李祖德主编，黄山书社1987年出版。选编从大禹、夏启到皇太极共二十八位开国帝王，分章述其出身、创业、建制与得失，并附前言。",
    "lihongzhang": "梁启超著，中国城市出版社2010年出版的现代汉语全译本（“20世纪四大传记”之一）。评述李鸿章平定太平天国与捻军、办洋务、甲午战败、外交与晚年，兼论其人其时。",
    "zhangjuzheng": "朱东润著，1943年写成，百花文艺出版社2000年版（“二十世纪四大传记丛书”）。以张居正出身、入仕、内阁斗争、推行新政到身后被清算为线索，写明代中后期政局。",
    "hongloumengyan": "张爱玲著，哈尔滨出版社2003年版（“张爱玲典藏全集”）。考据《红楼梦》版本与八十回后情节的论集，含自序、《红楼梦》未完、插曲及“初详”至“五详”。",
    "lidaidiwangzhuanji": "中华书局“中国历史小丛书”合订本，1990年出版。收秦始皇至康熙帝共十三位古代帝王的传记，每篇另有作者，通俗叙述其生平、业绩与历史作用。",
    "datangli_shaonianyou": "张大春长篇小说《大唐李白》第一卷：写李白少年时在蜀中昌明、大匡山从赵蕤受业，结交僧道、游历成都的经历。",
    "datangli_fenghuangtai": "长篇小说《大唐李白》第二卷：李白出蜀后漫游荆楚、江南，与孟浩然、崔宗之、司马承祯等人在金陵凤凰台一带交游唱和，附黄念欣评论。",
    "datangli_jiangjinjiu": "张大春长篇小说《大唐李白》第三卷：李白沿江漫游广陵、安州，与高适、段七娘、月娘等人纠葛于诗酒、江湖与家国之间，附廖伟棠《李白的天下意、无情游》。",
    "ltlq_v1": "《劳特利奇哲学史》十卷本第一卷，十二章分论古希腊城邦文化、前苏格拉底诸派、智者、希腊数学、苏格拉底与柏拉图，附年表与名词解释。",
    "mrys_01": "“中国名人轶事丛书”之一，以正史为骨架、野史为血肉，用十八章故事演述秦始皇从出生、统一六国到病逝沙丘、秦亡的经历。",
    "mrys_02": "“中国名人轶事丛书”之二，以十八篇故事演述包拯（包青天）巡按各地，凭智谋与神异线索平反冤狱、惩办奸恶的断案传说。",
    "mrys_03": "“中国名人轶事丛书”之三。以正史杂说与黄州一带民间传说，讲述苏东坡的才情趣事与宦海浮沉，共六章。",
    "mrys_04": "以传奇笔法写禅宗初祖菩提达摩自天竺香至国三王子出家，到东渡中土、嵩山面壁、传法慧可、只履西归的生平轶事。",
    "mrys_06": "传记体小说，以明清易代为背景，写明宗室后裔朱耷（八大山人）从甲申之变、流亡避祸、出家为僧、改而为道，到弃道还俗、以画寄怀的一生。",
    "mrys_07": "“中国名人轶事丛书”之七，以隆庆驾崩、张居正辅佐幼主万历推行新政为主线，用十八章故事演述这位明代首辅的宦海风云，至其逝后遭清算。",
    "mrys_08": "“中国名人轶事丛书”之八。以传奇笔法写唐代诗人李贺从昌谷降生、少年成名，到应举受阻、长安落魄、入昭义军幕、病归早逝的一生，穿插其诗作。",
    "mrys_09": "以明代才子唐寅（伯虎）的经历为线索写成的传记小说，从赴钱塘、考状元下狱，到为友纾难、装疯脱身，终至自号六如、悟真，共十章。",
    "mrys_10": "以传奇笔法讲述清末名臣张之洞的轶事：会试夺魁、提督学政、两广封疆、筹款办厂、兴学督鄂，直至垂老病殁。",
    "mrys_11": "据香溪一带关于王昭君的民间传说连缀而成的传奇，共二十九章，写昭君从宝坪村入选、出塞和亲，到受封宁胡阏氏的经历。",
    "mrys_12": "吴洪激据民间传说撰写的郑板桥任范县、潍县知县时的十桩判案故事，自《初审石头案》至《宽判杀人案》，书末附郑板桥年谱。",
    "mrys_13": "台湾毕珍所著竹林七贤传记故事，分十章，依次叙写刘伶、嵇康、王戎、阮籍、阮咸、向秀、山涛及山简、嵇绍等后人的轶事。",
    "mrys_14": "鄢家声所著长篇历史故事，分二十四章，写范仲淹戍边、推行庆历新政，与夏竦等守旧势力的斗争，及其子范纯祐与夏碧英的情事，终于《岳阳楼记》。",
    "mrys_15": "“中国名人轶事丛书”之十五，传记文学体裁，以蔡京党祸与靖康之变为背景，十五章演述李清照从嫁入赵家、青州金石生涯到南渡漂泊、晚年编集《漱玉集》的一生。",
    "mrys_16": "以民间传说与史籍杂说为据，叙述明末清初文学批评家金圣叹从少年才名、批点《水浒》到哭庙案遇难的传奇一生。",
    "mrys_17": "陈文道采集整理的孟浩然传说故事五十八篇，写其自幼聪慧、行侠仗义、惩恶济贫、漫游京华及与诗友交游，书末附孟浩然年表。",
    "mrys_18": "“中国名人轶事丛书”之十八，以十五章故事演述南宋诗人陆游自少年爱诗、沈园惊鸿、从军南郑，到屡遭罢黜、晚年归居山阴的一生。",
    "mrys_19": "“中国名人轶事丛书”之十九。以《封神演义》为主要蓝本，糅进民间传说，从飞熊降世、中年悟道写到八十遇文王、金台拜将、辅周灭商，分二十八节讲述姜子牙的传奇一生。",
    "mrys_20": "以吴越之争为背景，围绕西施入吴、助越灭吴及其结局，编撰的长篇轶事故事，共十五章，各以一句古诗词为题。",
    "bnbz_00": "人民文学出版社1999年编，为“百年百种优秀中国文学图书”评选入选的一百种图书各写作者简介、写作背景、内容与版本概要，附评选委员会名单及推荐书目。",
    "bnbz_01": "晚清谴责小说，现存六十回。以串联式结构描写清末从中央到地方各级官吏的钻营、贪赃、倾轧与丑态，是晚清官场的群像。作者李宝嘉，号南亭亭长。",
    "bnbz_02": "清末章回小说，借状元金雯青与名妓傅彩云的故事，写同治至甲午、维新前后三十年的官场士林与时局。现存三十五回，宇文校注。",
    "bnbz_03": "清末谴责小说。以“九死一生”二十年间的见闻为线索，写官场、商场、洋场中种种怪现状，共一百零八回。",
    "bnbz_04": "清末章回体小说，二十回，附《二集》九回。写江湖郎中老残游历山东，见闻酷吏民瘼与黄河水患，兼谈世道人心。",
    "bnbz_05": "晚清诗人黄遵宪的诗集，十一卷，收同治至光绪末年所作古今体诗；附《日本杂事诗》及传、墓志铭、年谱、诗话，钱仲联笺注（笺注本此处只收正文）。",
    "bnbz_06": "胡适的白话诗集（增订四版），收《尝试集》三编、附录《去国集》，另附初版、再版所删诗作及钱玄同序、作者自序。",
    "bnbz_07": "郭沫若的新诗集，1921年初版，分三辑，收序诗、三部诗剧《女神之再生》《湘累》《棠棣之花》及《凤凰涅槃》《天狗》等六十首诗。",
    "bnbz_08": "郁达夫早期短篇小说集，收《沉沦》《南迁》《银灰色的死》三篇，写留日青年的孤独、性苦闷与漂泊，卷首有作者自序。",
    "bnbz_09": "鲁迅的第一部短篇小说集，收《狂人日记》《孔乙己》《药》《阿Q正传》《故乡》《社戏》等十四篇，另有自序。",
    "bnbz_10": "冰心的小诗集，收《繁星》一百六十四首，附录《春水》一百八十二首及《迎神曲》《晚祷》《纸船》等三十一篇诗作，多为短章。",
    "bnbz_11": "近代革命文学团体南社的诗文词选集，胡朴安从社刊前二十一集中选录文、诗、词三类，按作者编排，反映辛亥革命前后的爱国民主思想与时代情绪。",
    "bnbz_12": "周作人1925年出版的散文集，收《苦雨》《鸟声》《喝茶》《济南道中》等小品，谈生活之艺术、神话、性道德与民族文化，附汪仲贤《十五年前的回忆》。",
    "bnbz_13": "徐志摩第一部诗集，收《这是一个懦怯的世界》《沙扬娜拉十八首》《雪花的快乐》《康桥再会罢》等五十六首，兼有爱情、自然与人生写照之作。",
    "bnbz_14": "冰心写给少年儿童的书信体散文集，收1923至1926年留美途中与养病期间的二十九篇通讯及《山中杂记》，另补录1958—1959年《再寄小读者》、1978—1980年《三寄小读者》。",
    "bnbz_15": "鲁迅的第二部小说集，收1924至1925年所作《祝福》《在酒楼上》《肥皂》《孤独者》《伤逝》《离婚》等短篇十一篇，写辛亥前后知识者与乡镇民众的生活。",
    "bnbz_16": "鲁迅的散文诗集，收1924至1926年所作《秋夜》《影的告别》《复仇》《过客》《这样的战士》等二十三篇及题辞，抒写作者内心的苦闷与抗争。",
    "bnbz_17": "闻一多的诗集，收入《死水》全集诗作及补录，并附早期《红烛》集中的《红烛》《二月庐》《黄鸟》《红豆》诸辑，含《口供》《死水》《红烛》《红豆》等名篇。",
    "bnbz_18": "朱自清散文、诗歌选集，分抒情、游记、议论、诗歌四篇，收《背影》《荷塘月色》《匆匆》《桨声灯影里的秦淮河》及诗作《毁灭》等。",
    "bnbz_19": "丁玲早期短篇小说集，收《梦珂》《莎菲女士的日记》《暑假中》《阿毛姑娘》《最后一页》，写五四之后觉醒女性的苦闷与出路。",
    "bnbz_20": "长篇小说。写小学教员倪焕之从辛亥革命前后到大革命失败的理想追求、教育实践、爱情婚姻与幻灭，反映知识分子的时代历程。",
    "bnbz_21": "张恨水章回体长篇小说，写青年学生樊家树与鼓书艺人沈凤喜、侠女关秀姑、富家女何丽娜的情感纠葛，并附作者序跋、创作谈及续集十回。",
    "bnbz_22": "丰子恺的散文集，收《渐》《儿女》《从孩子得到的启示》《忆儿时》等二十一篇及附录《告缘缘堂在天之灵》，谈人生、艺术与儿童的天真，兼记旧事。",
    "bnbz_23": "陈梦家 1931 年编选的新月派诗歌合集，收徐志摩、闻一多、饶孟侃、孙大雨、朱湘等十八位诗人的诗作，前有编者序言。",
    "bnbz_24": "鲁迅杂文选集，瞿秋白（何凝）编选并作长篇序言，收1918至1932年间《热风》《坟》《华盖集》等七部杂感集中的篇章。",
    "bnbz_25": "诗人戴望舒1933年自编的第二部诗集，收《我的记忆》至《乐园鸟》四十一首现代诗，前有杜衡序，末附诗论零札十七则。",
    "bnbz_26": "臧克家早期诗集，收《难民》《老马》《炭鬼》《生活》等二十二首，取材农民、劳工与底层人生，卷首有闻一多序；附录《罪恶的黑手》诗集。",
    "bnbz_27": "长篇小说。以一九三〇年春夏的上海为背景，写民族资本家吴荪甫在买办资本、外国势力与工潮、农村破产的夹击下由图强走向失败的经过。",
    "bnbz_28": "长篇小说，“激流三部曲”第一部。以成都高公馆为背景，写觉新、觉民、觉慧三兄弟及梅、鸣凤等人在封建大家庭中的爱情、挣扎与反抗。",
    "bnbz_29": "中篇小说。以二十年代湘西边境小镇茶峒为背景，写摆渡老人与孙女翠翠的生活，及翠翠与船总两个儿子之间未能圆满的爱情。",
    "bnbz_30": "艾芜短篇小说集，收《人生哲学的一课》《山峡中》《松岭上》等八篇，写作者早年漂泊滇缅边境时所见的流浪者、马帮、山民与异乡人的生活。",
    "bnbz_31": "长篇小说，以清末甲午至庚子年间成都近郊天回镇为背景，写蔡大嫂（邓幺姑）与罗歪嘴、顾天成等人的爱恨纠葛，及教案风潮下的乡镇世态。",
    "bnbz_32": "艾青早期诗集，收《大堰河——我的褓姆》《芦笛》《马赛》《巴黎》等，附录收诗集《北方》的序及《雪落在中国的土地上》《我爱这土地》等诗。",
    "bnbz_33": "沈从文1934年返乡途中沿沅水所写的散文集，记桃源、鸭窠围、箱子岩、辰溪等沿河风物，及水手、军官、旧友的故事。",
    "bnbz_34": "何其芳早期散文集，收《墓》《秋海棠》《独语》《梦后》《炉边夜话》等篇，文笔瑰丽，多写梦境与寂寞心绪，另附《梦中道路》等篇。",
    "bnbz_35": "三幕话剧，写1937年上海黄梅时节一栋弄堂房子里五户小市民的悲欢；附录收四幕话剧《芳草天涯》，写抗战后期桂林、柳州的知识分子生活。",
    "bnbz_36": "邹韬奋记述1935年赴美考察见闻的政论随笔集，涉及华尔街、劳工运动、黑人问题、新闻事业、青年与农民运动等，共三十六篇。",
    "bnbz_37": "夏衍的报告文学，写上海杨树浦日商纱厂“包身工”制度下女工的非人处境；另收《包身工》余话及作者回忆文字数篇。",
    "bnbz_38": "长篇小说。旧北平洋车夫祥子三起三落，买车、丢车、娶虎妞、失去小福子，终在城市底层的压榨下沦为行尸走肉。",
    "bnbz_39": "光未然的诗集，收《黄河大合唱》八首歌词、《三门峡大合唱》《五月的鲜花》《红树林之歌》《屈原》等诗作，附作者及冼星海关于《黄河》创作的文章。",
    "bnbz_40": "萧红的长篇小说，以回忆笔触写东北小城呼兰河的风土人情、市井民俗，以及祖父、后园、团圆媳妇、有二伯、冯歪嘴子等人事。",
    "bnbz_41": "五幕历史剧。以战国楚怀王时屈原遭谗被逐、南后郑袖与张仪合谋卖国为背景，写屈原与侍女婵娟的遭遇和雷电颂的悲愤，作于1942年。",
    "bnbz_42": "冯至诗集，收组诗《十四行二十七首》，另补录1921—1933年的早期抒情诗与叙事诗《吹箫人的故事》《帷幔》《蚕马》等。",
    "bnbz_43": "田间的抗战诗集，收长诗《给战斗者》及街头诗、小叙事诗《祝山》《她底歌》等，并附作者小引与创作谈。",
    "bnbz_44": "张天翼抗战时期的短篇小说集，收《谭九先生的工作》《华威先生》《“新生”》三篇讽刺小说，附录早期短篇《包氏父子》。",
    "bnbz_45": "赵树理小说集，收《小二黑结婚》《李有才板话》《孟祥英翻身》《地板》《福贵》五篇，写抗日根据地农村的婚姻、斗争与翻身。",
    "bnbz_46": "张爱玲小说集，1944年初版、1946年增订，收《金锁记》《倾城之恋》《红玫瑰与白玫瑰》等中短篇小说十五篇，并附散文《中国的日夜》及作者序跋。",
    "bnbz_47": "沙汀抗战时期的短篇小说集，收《防空》《联保主任的消遣》《在其香居茶馆里》《公道》《三斗小麦》《没有演出的戏》《小城风波》七篇，描写川西北小城的世态。",
    "bnbz_48": "吴祖光创作于1942年的四幕话剧（含序幕、尾声）。以名伶魏莲生与姨太太玉春的相恋与出逃，写旧时代戏子的命运与世态炎凉。",
    "bnbz_49": "歌剧文学剧本，延安鲁迅艺术文学院集体创作，贺敬之、丁毅执笔，五幕，写佃农杨白劳被逼死、女儿喜儿逃入深山变成“白毛女”，后获解放；附作者文论。",
    "bnbz_50": "穆旦（查良铮）1945年自印的第一部诗集，收1939至1945年间所作六十余首，附王佐良《一个中国诗人》。",
    "bnbz_51": "长篇小说。以苏州蒋家兄妹姐弟的命运为线，写1930至40年代知识青年在战争与社会动荡中的追求、幻灭与精神搏斗。卷首有胡风序与作者题记。",
    "bnbz_52": "短篇小说集，收《果园城》《“鬼爷”》《葛天民》《桃红》等十七篇，以假想的中原小城“果园城”为背景，写其中小人物的命运。",
    "bnbz_53": "李季以陕北信天游体写成的长篇叙事诗，讲述三边农民王贵与李香香在地主崔二爷压迫下，借红军游击队之力翻身并结为夫妻；附录收叙事诗《菊花石》。",
    "bnbz_54": "周扬1946年编选的解放区小说与报告文学集，分两辑收丁玲、孔厥、康濯、孙犁、吴伯箫、周而复等二十余位作者的短篇作品，反映抗战与农村改革中的生活与斗争。",
    "bnbz_55": "长篇小说。留学归国的方鸿渐在上海、三闾大学与婚姻之间辗转，写抗战初期一批知识分子的处境，以讽刺见长。",
    "bnbz_56": "萧乾1930年代至1940年代的旅行采访特写集，分国外、国内两部，记欧洲战场、英伦、南洋及国内各地的所见所闻。",
    "bnbz_57": "梁实秋的散文集，收《雅舍小品》正续及三集、四集共一百三十余篇，写人情世态与日常琐事，文笔冲淡幽默，兼有文史掌故。",
    "bnbz_58": "曹禺早期三部多幕话剧《雷雨》《日出》《北京人》合集，附作者1977年所写后记。",
    "bnbz_59": "长篇小说。以1947年西北野战军在陕北的青化砭、蟠龙镇、沙家店等战役为主线，描写保卫延安的战争，并附冯雪峰评论及作者后记。",
    "bnbz_60": "彝族撒尼人的民间叙事长诗，讲述美丽能干的阿诗玛被恶霸热布巴拉家抢婚，哥哥阿黑前往营救，终在归途中失去妹妹，阿诗玛化为回声。重新整理本，附李广田序。",
    "bnbz_61": "长篇小说，写冀中平原锁井镇朱、严两家农民在地主冯家压迫下的反抗，及大革命前后二师学潮、高蠡暴动中的觉醒与斗争。书末附作者《漫谈〈红旗谱〉的创作》。",
    "bnbz_62": "老舍三幕话剧，借北京裕泰茶馆半个世纪里的人来人往，写清末、民初、抗战胜利后三个时代的社会变迁；附录收《龙须沟》及幕前快板。",
    "bnbz_63": "田汉创作的十二场历史话剧，写元代剧作家关汉卿因写《窦娥冤》触怒权贵、与朱帘秀等艺人共赴患难，终被逐出大都。书末附郭沫若与作者往来书信。",
    "bnbz_64": "长篇小说。写20世纪30年代北平女学生林道静从个人反抗走向投身革命的成长历程，背景为九一八后至一二·九学生运动，作者杨沫自1951年起写作。",
    "bnbz_65": "孙犁的小说、散文集，收《荷花淀》《芦花荡》《钟》等抗战至建国初期的短篇小说，及《游击区生活一星期》等通讯、散文、日记，描写冀中抗日根据地与白洋淀一带的人民生活。",
    "bnbz_66": "林海音的自传体短篇小说集，由《惠安馆传奇》《我们看海去》《兰姨娘》《驴打滚儿》《爸爸的花儿落了》五篇组成，以小女孩英子的眼光回忆二十年代北京城南的童年。",
    "bnbz_67": "长篇小说，写1950年代初陕西渭河南岸蛤蟆滩村农民梁生宝带领互助组、办起农业社的故事，展现农村合作化运动中各阶层的矛盾与变迁。",
    "bnbz_68": "长篇小说。以1948年至1949年重庆解放前夕的地下斗争和渣滓洞、白公馆集中营中的狱中斗争为题材，塑造了江姐、许云峰、成岗等革命者形象。",
    "bnbz_69": "邓拓以马南邨为笔名在《北京晚报》“燕山夜话”专栏所写杂文结集，分五集，共一百五十余篇，谈古论今，涉及读书治学、历史掌故、科学常识与生活见闻。",
    "bnbz_70": "收毛泽东1918至1965年所作诗词五十首，分正编、副编，每首附发表出处与编者注释，卷末附作者论诗书信三封。",
    "bnbz_71_1": "长篇历史小说《李自成》第一卷，写崇祯十一年前后明末农民战争：李自成潼关南原兵败后商洛潜伏，张献忠谷城受抚，明廷内外交困。",
    "bnbz_71_2": "长篇历史小说《李自成》第二卷，写崇祯十二至十三年李自成困守商洛山、粉碎官军进剿，及杨嗣昌督师围剿张献忠的故事。",
    "bnbz_71_3": "长篇历史小说《李自成》第三卷。写崇祯十三年冬至次年春，李自成入豫、李岩红娘子起义、攻破洛阳杀福王，及崇祯朝廷的内外交困。",
    "bnbz_71_4": "长篇历史小说《李自成》第四卷，写崇祯十四年李自成再攻开封，同时写洪承畴松锦战役兵败降清及明清、农民军三方角力。",
    "bnbz_71_5": "长篇历史小说《李自成》第五卷，写崇祯十四、十五年李自成围攻开封、朱仙镇之战、袁时中叛变与慧梅之死等。",
    "bnbz_71_6": "长篇历史小说《李自成》第六卷，写大顺军攻入北京、崇祯自缢、李自成登极前后至东征吴三桂的史事。",
    "bnbz_71_7": "长篇历史小说《李自成》第七卷，写1644年清军入关、山海关之战、大顺军撤出北京与西安、南退湖广，直至李自成殉难及余部抗清。",
    "bnbz_73": "白先勇的短篇小说集，收《永远的尹雪艳》《游园惊梦》《国葬》等十四篇，写随国民党迁台的各色人物的今昔沉浮；附欧阳子、夏志清、于梨华三篇评论。",
    "bnbz_74": "台湾现代派小说。范晔不堪忍受衰老的父亲，父亲离家出走后，他登报寻父，在寻找中回溯自己的成长与父子冲突，文字刻意求新。",
    "bnbz_75": "台湾作家陈映真的短篇小说集，收《我的弟弟康雄》《将军族》《唐倩的喜剧》《第一件差事》《夜行货车》《山路》《赵南栋》等十一篇，另附作者序言与写作年表。",
    "bnbz_76": "当代诗人郭小川的诗歌选集，收《女性的豪歌》《望星空》《团泊洼的秋天》等短诗，及《白雪的赞歌》《一个和八个》等长诗。",
    "bnbz_77": "报告文学集，收《向着二十一世纪》《石油头》《地质之光》《哥德巴赫猜想》等篇，写陈景润、李四光、蔡希陶、周培源等科学家与石油工人、画家的事迹，并附作者后记。",
    "bnbz_78": "茹志鹃短篇小说选集，收《关大妈》《百合花》《静静的产院》《回头卒》等十八篇，写战争年代与合作化时期的普通人，附作者后记。",
    "bnbz_79": "长篇小说，共一百段，分《惶惑》《偷生》《饥荒》三部。写抗战时期北平小羊圈胡同祁家四世同堂及邻里在日军占领下的遭遇与抉择。",
    "bnbz_80": "1979年编选的1956至1957年上半年“百花时期”小说、特写与诗歌合集，收刘宾雁、王蒙、陆文夫、宗璞、流沙河等十七位作者的二十篇作品。",
    "bnbz_81": "巴金晚年散文集，含《随想录》《探索集》《真话集》《病中集》《无题集》五集共一百五十篇，回顾“文革”，反思自我，倡导说真话。",
    "bnbz_82": "翻译家傅雷夫妇在1954至1966年间写给旅居海外的钢琴家儿子傅聪的家书选集，谈艺术、音乐、做人与家国，另附音乐笔记及访谈。",
    "bnbz_83": "杨绛回忆1969—1972年随学部下放河南干校的散文集，含“下放记别”等六记，另附《丙午丁未年纪事》和《从“掺沙子”到“流亡”》两篇补录。",
    "bnbz_84": "长篇小说。以湘南山镇芙蓉镇为背景，写米豆腐摊主胡玉音一家在1963至1979年间随政治运动沉浮的遭遇，兼及镇上众人的悲欢。",
    "bnbz_85": "“七月派”二十位诗人的诗选，收一百一十九首作品，多作于四十年代，各家前有作者小传，卷首有绿原所作序言。",
    "bnbz_86": "九位四十年代诗人的合集，每人选录十余至二十余首诗作，附作者小传与袁可嘉所作序言，展现“九叶”诗派的创作面貌。",
    "bnbz_87": "汪曾祺短篇小说自选集，收《复仇》《受戒》《大淖记事》《岁寒三友》等十六篇，写昆明联大旧事、高邮市井与塞外见闻，并附作者自序。",
    "bnbz_88": "阿城中篇小说集，收《棋王》《树王》《孩子王》及短篇系列“遍地风流”七篇，写知青在乡野的生活、棋艺与民间世相，附作者自序。",
    "bnbz_89": "张承志中短篇小说集，收《北方的河》《黑骏马》《西省暗杀考》《黄泥小屋》四篇，写知青一代的追寻、草原的离合与西北回民的历史。",
    "bnbz_90": "中篇小说，写右派知识分子章永璘在西北劳改农场与农妇黄香久相识、结婚，经历爱情与婚姻的波折。",
    "bnbz_91": "长篇小说。以留学归来的知识分子倪吾诚及其家庭为中心，写二十世纪前半叶新旧思想冲撞下的人生遭遇，另有续集交代人物后事。",
    "bnbz_92": "长篇小说，共六卷。写1975至1985年间陕北黄土高原农村与城乡之间，孙少安、孙少平兄弟及周围众多人物的奋斗与生活变迁。",
    "bnbz_93": "长篇小说。以“我”追述祖辈在山东高密东北乡的抗日与生活传奇，写爷爷余占鳌、奶奶戴凤莲等人的爱恨与厮杀，分五章。",
    "bnbz_94": "长篇小说。以胶东洼狸镇隋、赵、李三大家族和粉丝工业的兴衰为线索，写土改以来数十年的历史变迁与人物命运。",
    "bnbz_95": "台湾诗人余光中的诗歌选集，选收1949年至1998年间的作品，依大陆时期、台湾前期、香港时期、台湾后期编排，附选编者所撰评述与后记。",
    "bnbz_96": "长篇小说，《野葫芦引》第一卷。写七七事变前后北平明仑大学教授孟、凌等几家人的离乱与抉择，随校南渡的经过。",
    "bnbz_97": "汪曾祺的散文集，收游记、人物回忆、昆明旧事、故乡风物、草木饮食、文史杂谈和序跋等六十余篇，附自序与再版后记。",
    "bnbz_98": "长篇小说。以关中白鹿原上白、鹿两家三代人的恩怨纠葛为主线，写清末至一九四九年间原上的宗族生活与社会变迁。",
    "bnbz_99": "当代诗人舒婷的诗选，分三辑收入《会唱歌的鸢尾花》《双桅船》《秋思》中的抒情诗，含《致橡树》《神女峰》《惠安女子》等。",
    "bnbz_100": "长篇小说。以康巴藏区麦其土司家的“傻子”二少爷的视角，讲述土司制度在罂粟种植、家族争斗与时代变革中走向崩溃的故事。",
    "wilde_11": "王尔德唯一的长篇小说：青年道连·格雷拥有永不衰老的美貌，而画像替他承受岁月与罪恶。含译者前言、作者序及二十章正文。",
    "wilde_10": "托多罗夫论三位诗人：王尔德、里尔克与茨维塔耶娃，各自如何把生活与创作推向“绝对”。含译序、引言与三章人物论及终篇。",
    "wilde_09": "王尔德艺术批评文选：《谎言的衰落》《作为艺术家的批评家》《笔杆子、画笔和毒药》《面具的真理》《社会主义制度下人的灵魂》，附译者序与后记。",
    "wilde_08": "唐濛编选的王尔德文论图文集，收《美国印象》《惠斯勒先生的十点钟》《笔杆子、画笔和毒药》等七篇随笔与演讲，附序言和简明年谱。",
    "wilde_07": "王尔德的两部社会喜剧《理想丈夫》与《不可儿戏》的余光中译本，附译者的两篇译后记与一篇评论。",
    "wilde_06": "王尔德的书评与随笔集：评莎士比亚、狄更斯、惠特曼、济慈、叶芝等人的作品，兼谈艺术、服饰、美国印象，并收《来自深渊》节选。共五十七篇。",
    "wilde_05": "王尔德诗歌的中文选译：早期短诗、《斯芬克斯》《喀尔弥德斯》《里丁监狱的歌谣》等七十余篇，附前言与大量译注。",
    "wilde_04": "王尔德作品选：小说《道连·格雷的画像》，戏剧《温德米尔夫人的扇子》《莎乐美》等五部，论说文《自深深处》与长诗《雷丁监狱的歌》。",
    "wilde_03": "王尔德在雷丁监狱写给情人道格拉斯的长信《自深深处》，回顾二人交往与自己的堕落，反思苦难与艺术；含导读、序、附录和译后记。",
    "wilde_02": "王尔德《道连·格雷的画像》的另一中译本，书名译作《灵魂的毁灭》：美貌青年的画像替他承受岁月与罪恶。含译者前言和二十章正文。",
    "wilde_01": "艾尔曼所著王尔德传记，获普利策奖。从家世、牛津、伦敦到审判、狱中与流亡，细述王尔德的一生与作品，含大量书信与同时代人的记述。",
    "moliere_14": "莫里哀戏剧全集第四卷，收《布尔乔亚贵族》《斯卡潘的诡计》《女学究》《没病找病》等七部作品，末附《莫里哀在阴曹受审》。",
    "moliere_13": "莫里哀戏剧全集第三卷，收《牧歌喜剧》《西西里人》《吝啬人》《达尔蒂夫》《豪华的求婚者》等九部剧作及庆典记述。",
    "moliere_12": "莫里哀戏剧全集第二卷，收《妻子学校》《凡尔赛即兴》《唐璜》《愤世嫉俗者》《屈打行医》《梅丽塞特》等剧作及宫廷庆典记述。",
    "moliere_11": "莫里哀戏剧全集第一卷，收译序及《嫉妒的勒巴尔布耶》《可笑的女才子》《丈夫学校》《讨厌的人们》等九部早期剧作。",
    "moliere_10": "莫里哀喜剧选中册，收《唐璜》《恨世者》《打出来的医生》《伪君子》《悭吝人》《乔治·唐丹》六部喜剧。",
    "moliere_09": "莫里哀喜剧选下册，收《布索那克先生》《醉心贵族的小市民》《史嘉本的诡计》《女博士》《无病呻吟》五部喜剧。",
    "moliere_08": "人民文学出版社1959年版《莫里哀喜剧选》上册：序文及《冒失鬼》《情仇》《可笑的女才子》《斯卡纳赖尔》《丈夫学堂》《妇人学堂》《妇人学堂的批评》《强迫的婚姻》。",
    "moliere_07": "人民文学出版社世界文学名著文库本：前言，及《太太学堂》《唐璜》《恨世者》《伪君子》《悭吝人》《乔治·唐丹》《贵人迷》《司卡潘的诡计》八部喜剧。",
    "moliere_06": "李健吾译《莫里哀喜剧全集》第四卷：《德·浦尔叟雅克先生》《贵人迷》《司卡班的诡计》《艾斯喀尔巴雅斯伯爵夫人》《女学者》《没病找病》六部喜剧。",
    "moliere_05": "李健吾译《莫里哀喜剧全集》第三卷：《愤世嫉俗》《屈打成医》《西西里人或者画家的爱情》《昂分垂永》《乔治·当丹或者受气丈夫》《吝啬鬼》六部喜剧。",
    "moliere_04": "李健吾译《莫里哀喜剧全集》第二卷：《太太学堂》《太太学堂的批评》《凡尔赛宫即兴》《逼婚》《达尔杜弗或者骗子》《堂·璜或者石宴》《爱情是医生》七部喜剧。",
    "moliere_03": "李健吾译《莫里哀喜剧全集》第一卷：序、评价与年谱，及《小丑吃醋记》《冒失鬼》《可笑的女才子》《丈夫学堂》等八部喜剧。",
    "moliere_02": "莫里哀的《伪君子》《贵人迷》《恨世者》三部喜剧，各配主要人物表；《伪君子》附三篇陈情表与序言，书末有名家评论和莫里哀生平创作年表。",
    "moliere_01": "“世界文学名著青少年必读丛书”本，谈戈把莫里哀的《伪君子》《吝啬鬼》《醉心于贵族的小市民》《史嘉本的诡计》改写成故事体，附主要人物介绍与思考题。",
    "maupassant_36": "莫泊桑短篇小说集，收《隆多里姐妹》《老板娘》《小酒桶》《他？》等15篇。",
    "maupassant_35": "莫泊桑短篇小说集，收《菲菲小姐》《巴蒂斯特太太》《衰退》《玛罗卡》等18篇。",
    "maupassant_34": "莫泊桑短篇小说选集，收《月光》《在旅途上》《羊脂球》《我的叔叔于勒》等29篇，卷首有柳鸣九译序。",
    "maupassant_33": "李青崖译莫泊桑短篇小说全集第四卷，收《无益的容貌》《橄榄田》《蝇子姑娘》《溺死的人》等63篇，卷末有后记。",
    "maupassant_32": "李青崖译莫泊桑短篇小说全集第三卷，收《巴仑先生》《裴洛姆老板身上的怪物》《出售》《不知姓名的她》等63篇。",
    "maupassant_31": "李青崖译本莫泊桑短篇小说全集第2卷，收《密斯哈列蒂》《遗产》《洪多丽家的姐妹们》《俘虏》等66篇。",
    "maupassant_30": "李青崖译本莫泊桑短篇小说全集第1卷，含卷首序及《戴家楼》《保罗的女人》《蜚蜚小姐》《一个儿子》等61篇。",
    "maupassant_29": "莫泊桑1886年10月至1891年1月发表的中短篇小说54篇，含《奥尔拉》《于松太太的美德少年》《橄榄园》《谁知道？》等。",
    "maupassant_28": "莫泊桑1885年1月至1886年10月发表的中短篇小说44篇，含《帕朗先生》《小罗克》《山鹬》《珍珠小姐》等。",
    "maupassant_27": "莫泊桑1884年4月至12月发表的中短篇小说37篇，含中篇《遗产》《伊韦特》及《隆多利姊妹》《坟墓》等。",
    "maupassant_26": "莫泊桑1883年6月至1884年3月发表的中短篇小说62篇，含《我的叔叔于勒》《项链》《绳子》《初雪》等。",
    "maupassant_25": "莫泊桑1882年3月至1883年5月发表的中短篇小说77篇，含《菲菲小姐》《猪猡莫兰》《米隆老爹》《月光》等。",
    "maupassant_24": "莫泊桑1875年至1882年3月的中短篇小说，收《断手》《埃拉克利于斯·格洛博士》《在水上》《供应圣水的人》《拉雷中尉的婚礼》等33篇。",
    "maupassant_23": "收莫泊桑长篇《胜过死亡》《我们的心》和未完成作品《三钟经》（片断）。",
    "maupassant_22": "莫泊桑长篇小说两部：《温泉》（分两卷）与《彼埃尔和若望》，并收作者为后者所写的论小说序言《小说》。",
    "maupassant_21": "莫泊桑长篇小说两部：《一生》写少女让娜婚后的幻灭人生；《漂亮朋友》写青年杜洛华靠女人与报馆钻营发迹；另收全集序与生平年表。",
    "maupassant_20": "莫泊桑中短篇小说集，收《羊脂球》《从前》《在一个死人身边》《花房》《一场决斗》等17篇。",
    "maupassant_19": "莫泊桑中短篇小说集，收《米隆老爹》《在一个春天晚上》《瞎子》《点心》《牧童跳》等22篇。",
    "maupassant_18": "莫泊桑中短篇小说集，收《米斯蒂》《并不希罕的悲剧》《伊俄卡斯忒先生》《埃尔梅太太》《白与蓝》等20篇。",
    "maupassant_17": "莫泊桑中短篇小说集，收《空有玉貌》《橄榄园》《苍蝇》《淹死的人》《考验》等11篇。",
    "maupassant_16": "莫泊桑短篇小说集，收《博尼法斯老爹揭发的罪行》《父亲》《招认》等20篇。",
    "maupassant_15": "莫泊桑长篇小说，写退伍军人杜洛瓦凭借风度与女人的相助，在巴黎报界、政界步步发迹的经过，分两部共十八章。",
    "maupassant_14": "莫泊桑短篇小说集，收《泰利埃公馆》《公墓里的妓女》《在河上》等9篇。",
    "maupassant_13": "莫泊桑短篇小说集，收《月光》《一次政变》《狼》等17篇。",
    "maupassant_12": "莫泊桑短篇小说集，收《新婚旅行》《舆论》《一条狗的故事》等28篇。",
    "maupassant_11": "莫泊桑短篇小说集，收《巴黎——市民的星期日》《埃拉克利斯格洛斯博士》《吻》等7篇。",
    "maupassant_10": "莫泊桑短篇小说集，收《巴朗先生》《贝洛姆老板的虫子》《出售》等17篇。",
    "maupassant_09": "莫泊桑短篇小说集，收《阿萝玛》《奥托父子》《布瓦泰尔》等11篇。",
    "maupassant_08": "莫泊桑中短篇小说集，收《山鹬》《莫兰这只猪》《女疯子》《小步舞》《遗嘱》等17篇。",
    "maupassant_07": "莫泊桑中短篇小说集，收《小萝克》《失事船只》《隐居者》《珍珠小姐》《关于猫》等10篇。",
    "maupassant_06": "莫泊桑中短篇小说集，收《密斯哈丽特》《遗产》《德尼》《绳子》《我的叔叔于勒》等12篇。",
    "maupassant_05": "莫泊桑中短篇小说集，收日记体中篇《奥尔拉》及《爱情》《魔鬼》《三王来朝节》等13篇，另附《奥尔拉》初刊本。",
    "maupassant_04": "莫泊桑中短篇小说集，收《图瓦》《老朋友帕西昂斯》《二十九号病床》《俘虏》《怪胎之母》等18篇。",
    "maupassant_03": "莫泊桑中短篇小说集，收中篇《伊薇特》及《归来》《上校的见解》《散步》《看守》《贝尔特》等8篇。",
    "maupassant_02": "莫泊桑中短篇小说集，收《于松太太的贞洁少男》《一次挫折》《模特儿》《离婚》《报复》等14篇。",
    "maupassant_01": "莫泊桑的长篇小说，写诺曼底贵族少女让娜走出修道院后的婚姻、母爱与幻灭的一生；附艾珉的译本序。",
    "maugham_20": "毛姆戏剧四种：《恶性循环》《装聋作哑》《贵族夫人》《谢裴》，均为三幕喜剧，卷首有代序《毛姆和他的戏剧作品》。",
    "maugham_19": "毛姆以随笔写西班牙的风土、历史、文学与艺术，共十一章，卷首有毛尖所作序。",
    "maugham_18": "毛姆据自己在一战期间从事情报工作的经历写成的间谍小说，主人公阿兴登奉命前往欧洲各地执行秘密任务，各部分后附作者小评。",
    "maugham_17": "毛姆谈哲学、宗教、人生与文学的随笔集：上卷论人生哲学，下卷漫谈英国文学、欧洲大陆文学、美国文学和短篇小说创作。",
    "maugham_16": "毛姆谈读书、哲学、侦探小说、短篇小说与英国文学的随笔选集，含对伯克、康德、契诃夫、蒂乐生等人的评说，分八编。",
    "maugham_15": "毛姆谈读书与文学的随笔选集，分书与你、书与我、书与他三编，谈读书的乐趣、自己的读书经历，并评介《红与黑》《白鲸》等世界名著及其作者。",
    "maugham_14": "毛姆谈读书与世界文学名著的随笔选集，分怎样读书才有乐趣、怎样的人写出怎样的书、怎样的书值得一读、怎样思考就有怎样的人生四编。",
    "maugham_13": "收毛姆《雨》《路易丝》《午餐》《万事通》《蚂蚁与蚱蜢》等十四篇短篇小说，多取材于英国人在远东与欧洲的生活，数位译者合译。",
    "maugham_12": "英国传记作家依据毛姆的书信、日记与档案写成的传记，叙述其从少年时代到晚年的写作生涯、情感生活与隐秘的间谍经历。",
    "maugham_11": "毛姆晚年写下的写作与生活回忆录，七十七节谈文学、戏剧、哲学与宗教，也回顾自己的人生，书末自称为对往事的“总结”。",
    "maugham_10": "毛姆评介十部世界长篇小说名著及其作者的文集，从菲尔丁、奥斯汀到托尔斯泰，谈小说的艺术与各位巨匠的生平和作品。",
    "maugham_09": "毛姆的长篇小说，作家受托回忆已故文坛名宿及其第一任妻子的往事，借此讽刺英国文坛的虚伪与势利。",
    "maugham_08": "毛姆的长篇小说《寻欢作乐》（Cakes and Ale，又译《啼笑皆非》），借作家阿申登之口回忆已故文坛名人德里菲尔德及其妻子罗西的往事，讽刺英国文坛。",
    "maugham_07": "毛姆短篇小说选，收《女佣》《逃之夭夭》等四十四篇，由佟孝功、郑举福、宋静存等多位译者分译，书前有译者的话。",
    "maugham_06": "毛姆1919年出版的游记随笔集，写他在中国旅行时的见闻，由五十余篇短小的人物与风物速写组成，附译者前言与译注。",
    "maugham_05": "毛姆的长篇小说，叙述美国青年拉里在一战后放弃安逸生活，远走巴黎、印度寻求人生真谛，与伊莎贝尔、苏珊、索菲等旧友的命运交织。",
    "maugham_04": "毛姆两部中篇小说合集：《兰贝斯的丽莎》写伦敦贫民区少女的恋情与悲剧，《别墅之夜》写佛罗伦萨别墅里一个寡妇的一夜遭遇。",
    "maugham_03": "毛姆从1892年到1944年写下的创作笔记，记录读书、观察、构思与见闻，附前言，并附译注。",
    "maugham_02": "毛姆的半自传体长篇小说，写跛足孤儿菲利普从牧师家到巴黎学画、伦敦学医，在爱情、艺术与人生意义的追寻中摆脱种种“枷锁”。",
    "maugham_01": "毛姆谈读书与读世界文学名著的随笔集，序论之后逐篇评介英、美、法、俄、西班牙等国的作家与作品，附译注。",
    "gogol_13": "《果戈理全集》附卷。以书信、回忆与档案为据，按时间顺序叙述果戈理从家世、童年到病逝的一生，附有果戈理生平与创作年表。",
    "gogol_12": "果戈理选集第二卷，收《彼得堡故事》（涅瓦大街、鼻子、肖像、外套、马车、狂人日记、罗马）及剧本《钦差大臣》《婚事》。",
    "gogol_11": "果戈理选集第一卷：《狄康卡近乡夜话》两部八篇故事，《密尔格拉得》含《旧式地主》《塔拉斯·布尔巴》《维》等，附两篇译后记。",
    "gogol_10": "外国文学研究资料丛书之一，选译俄国文学界1829至1930年间评论果戈理及其作品的文章，含别林斯基、赫尔岑、车尔尼雪夫斯基、卢纳察尔斯基等人的评论。",
    "gogol_09": "外国名家散文丛书之一，选译果戈理的散文：集外散文、《小品集》、《与友人书简选》选译、书信选译，附别林斯基致果戈理的信及果戈理的回信。",
    "gogol_08": "果戈理晚年的书信体文集《与友人书简选》，含前言与三十二篇书简，另附注释。",
    "gogol_07": "果戈理的文论与书简：早期试作、论文随笔、《与友人书简选》中的论文、生前未发表的论文，以及六十八封书信和注释。",
    "gogol_06": "果戈理的戏剧作品集，收《钦差大臣》《婚事》《赌徒》《公务人员的早晨》《打官司》《下房》《戏剧散场》等，另有片断、附录与译序。",
    "gogol_05": "果戈理的长篇小说《死魂灵》，第一卷十一章，第二卷残稿四章及结尾部分残存的一章，附译序。",
    "gogol_04": "果戈理的彼得堡系列小说，收《涅瓦大街》《鼻子》《肖像》《外套》《狂人日记》和未完成的《罗马》（片断）。",
    "gogol_03": "果戈理的短篇小说集《密尔格拉得》，收《旧式地主》《塔拉斯·布尔巴》《维》和《伊凡·伊凡诺维奇和伊凡·尼基福罗维奇吵架的故事》四篇。",
    "gogol_02": "果戈理第一部小说集，分两部，收《索罗庆采集市》《五月的夜》《圣诞节前夜》《可怕的复仇》等乌克兰乡村故事，另有全集的中译本总序。",
    "gogol_01": "苏联作家佐洛图斯基所著果戈理传记，分六卷十八章，从童年、涅仁中学、彼得堡文坛写到旅居国外、《死魂灵》第二卷焚稿与逝世，附生平大事年表。",
    "ertonghua_11": "《俄罗斯童话集》之九，收阿法纳西耶夫、阿·托尔斯泰、布拉托夫、涅恰耶夫等整理改写的俄罗斯民间童话十九篇。",
    "ertonghua_10": "“儿童文学丛书”一种，大东书局1933年初版，收托尔斯泰的短篇童话与寓言八篇，如《幸福的人的衬衣》《兄弟和黄金》。",
    "ertonghua_09": "《俄罗斯童话集》之七，收涅恰耶夫、阿法纳西耶夫、巴若夫等整理改写的俄罗斯民间故事与童话十五篇。",
    "ertonghua_08": "《俄罗斯童话集》之六，收阿法纳西耶夫、阿·托尔斯泰、布拉托夫、普拉东诺夫等整理改写的俄罗斯民间童话二十篇。",
    "ertonghua_07": "《俄罗斯童话集》之五，收普拉东诺夫、阿·托尔斯泰、涅恰耶夫等整理改写的俄罗斯童话与民间故事；扫描件缺印张页码 53–87 页，实存七篇。",
    "ertonghua_06": "“俄罗斯民间故事精粹”之一，据阿法纳西耶夫搜集整理的《俄罗斯民间故事》译出二十九篇，含《青蛙公主》《三次迷藏》《梦兆》等。",
    "ertonghua_05": "《俄罗斯童话集》之三，收录《小红花》《雪姑娘》《小圆面包》《按梭鱼的吩咐》等俄罗斯民间童话与文学童话十九篇。",
    "ertonghua_04": "普希金的第一部长诗，据民间童话写成：基辅大公的女儿柳德米拉被魔法师掳走，勇士鲁斯兰历险营救。含献辞、开场白、六章与尾声。",
    "ertonghua_03": "《俄罗斯童话集》之十三，收迦尔洵《蛤蟆与玫瑰》、托尔斯泰等俄罗斯作家的文学童话与故事二十一篇。",
    "ertonghua_02": "《俄罗斯童话集》之十，收谢德林童话十二篇，以讽刺笔法写沙皇俄国的官僚、地主与农民。",
    "ertonghua_01": "“世界儿童文学丛书”一种：普希金的五篇童话诗，及叶尔肖夫的童话长诗《小驼马》，均为诗体，任溶溶据1958年版译出。",
    "dumas_26": "十七世纪荷兰，教父之子高乃里于斯因培育黑郁金香卷入政治风波，被投入监狱；狱卒之女萝莎暗中相助，并为郁金香大赛的奖金与情敌争斗。",
    "dumas_25": "十八世纪法国路易十五朝，神秘的术士巴尔萨莫出入宫廷、贵族与民间，围绕王室、权臣与一对兄妹的命运，牵出阴谋与爱情交织的长篇故事。",
    "dumas_24": "大仲马以路易十五摄政时期的法国为背景，写阿芒得骑士卷入反对摄政王的阴谋，以及他与布瓦老爹之女的爱情，分四部。",
    "dumas_23": "大仲马写十六世纪四十年代巴黎的长篇历史小说，围绕金银匠及其学徒阿斯加尼奥的爱情、宫廷纷争与冒险展开，分上、下两卷。",
    "dumas_22": "大仲马以十六世纪新旧教斗争为背景的历史小说，《玛戈王后》的续篇，写狄安娜与布西的爱情悲剧及亨利三世宫廷内的篡位阴谋。",
    "dumas_21": "大仲马以1793年法国大革命为背景的历史小说，写神秘的“红屋骑士”营救王后玛丽·安东尼特，及穆里斯与让维也芙的爱情。",
    "dumas_20": "大仲马历史小说，以1572年圣巴托罗缪之夜前后的法国宫廷为背景，写宗教战争、王室权谋与拉莫尔、科科纳等人的遭遇。",
    "dumas_19": "大仲马以路易十六时期的“王后项链”事件为背景写成的历史小说，涉及雅纳·德·拉莫特、罗昂红衣主教等人，共九十七章，前有内容提要和作者前言，附译后记。",
    "dumas_18": "白英瑞据大仲马回忆录编译的选本，从“豪门世家”的出身写到青年时代的戏剧创作与交游，共十七章，前有编译者的话和前言。",
    "dumas_17": "大仲马的历史小说，以公元一世纪的古罗马和希腊为背景，写暴君尼禄的末日，分十九章，附译后记。",
    "dumas_16": "大仲马“大革命三部曲”之一《昂热·皮都》，以农家少年昂热·皮都的经历，写一七八九年前后从巴黎到凡尔赛的大革命事件，分上、下卷。",
    "dumas_15": "大仲马的长篇小说，写鞋匠蒂博与魔鬼订约、成为统领狼群的“恶狼司令”的故事，含序幕和二十四章。",
    "dumas_14": "大仲马“达尔大尼央三部曲”第三部《布拉热洛纳子爵》的中册，收第九四章至第一七九章。",
    "dumas_13": "大仲马“达尔大尼央三部曲”第三部《布拉热洛纳子爵》的下册，收第一八〇章至第二六六章、尾声和译后记。",
    "dumas_12": "“三个火枪手”系列第三部的上册，写路易十四亲政前后，达尔大尼央、阿多斯、阿拉密斯与波尔朵斯重新聚首，卷入富凯与柯尔培尔的宫廷之争。",
    "dumas_11": "水手爱德蒙·唐泰斯被人陷害入狱，越狱后得宝藏，化名基督山伯爵，回到巴黎对仇人逐一复仇。",
    "dumas_10": "写亨利三世末年宫廷与天主教联盟的斗争，以及国王身边四十五名加斯科尼卫士与小丑希科的故事，属大仲马的瓦洛亚王朝系列。",
    "dumas_09": "小说以拿破仑发动雾月政变为历史背景，以旺代叛乱的真人真事为基础，写两个敌对营垒中的“英雄”罗朗与摩冈屡次交锋、斗智斗勇的过程。",
    "dumas_08": "大仲马据加里波迪口述手稿编订的回忆录，记其南美流亡、保卫罗马、阿尔卑斯山猎兵与解放西西里、那不勒斯的经历，附序言、导言与大仲马书信。",
    "dumas_07": "大仲马《三个火枪手》的伍光建旧译本，分六十八回，四卷。外省青年达特安入巴黎投身火枪手队，与阿托士、颇图斯、阿拉密结为好友，卷入王后与红衣主教的斗争。",
    "dumas_06": "改编自英国绿林传说的少年读物，写罗宾汉与温里奥相遇，在夏伍德森林劫富济贫、与恶领主周旋，直到理查德国王归来与罗宾汉之死，共十七章。",
    "dumas_05": "《二十年后》下册，写巴黎投石党之乱、四位火枪手在英国营救查理一世的经历，以及回到法国后的结局。",
    "dumas_04": "《三个火枪手》的续篇，写投石党之乱时期，达尔大尼央等四位老火枪手再度重聚，卷入法国宫廷与英国革命的风波。本册为上册。",
    "dumas_03": "大仲马的长篇历史小说《三个火枪手》，王伏萍译本。外省青年达达尼昂进巴黎投身国王火枪手队，与阿多斯、波尔托斯、阿拉密斯结为挚友，卷入王后与红衣主教的宫廷斗争。",
    "dumas_02": "大仲马长篇历史小说，李青崖译。加斯科尼青年达尔大尼央赴巴黎投身火枪队，与三位火枪手结为挚友，卷入宫廷阴谋。",
    "dumas_01": "大仲马长篇历史小说，李青崖译。加斯科尼青年达尔大尼央赴巴黎投身火枪队，与三位火枪手结为挚友，卷入宫廷阴谋。",
    "dickens_26": "狄更斯的长篇小说，写孤儿奥利弗·退斯特从济贫院出逃，流落伦敦，落入贼窝，又几经波折查明身世，全书五十三章。",
    "dickens_25": "狄更斯的长篇小说，写孤儿匹普因一笔神秘的资助走进伦敦上流社会，又在期望落空后看清人情与自身，全书五十九章。",
    "dickens_24": "狄更斯的自传性长篇小说，讲述大卫·考坡菲从遗腹子到成名作家的一生，历经继父虐待、伦敦做工、投奔姨婆、求学、爱情与婚姻，全书六十四章。",
    "dickens_23": "狄更斯长篇小说，写伦敦大商人董贝一心盼望儿子继承商号，冷落女儿，终至破产败落、父女和解。",
    "dickens_22": "狄更斯长篇小说《马丁·瞿述伟》下册（第二十六至五十四章），写马丁历尽磨难后回国，祖孙和解，伪君子的真面目被揭穿。",
    "dickens_21": "狄更斯长篇小说《马丁·瞿述伟》上册（第一至二十五章），写瞿述伟一家人的贪婪与算计，青年马丁被祖父逐出家门，远赴美国。",
    "dickens_20": "狄更斯历史小说，以一七八〇年伦敦反天主教的戈登暴动为背景，写傻子巴纳比卷入暴乱及几户人家的命运。",
    "dickens_19": "狄更斯长篇小说，写少女与外祖父因债务被放高利贷的奸商逼迫，离开古玩店流浪各地的遭遇。",
    "dickens_18": "狄更斯的长篇小说，写尼古拉斯·尼克尔贝在伯父算计下教书、演戏、供职商行的经历，共六十五章。",
    "dickens_17": "狄更斯的长篇小说，写孤儿奥立弗·退斯特在济贫院、棺材铺与伦敦贼窝之间的遭遇，共五十三章。",
    "dickens_16": "狄更斯的长篇小说，记匹克威克先生与会友周游英国、卷入诉讼的经历，共五十七章，附狄更斯简介与年表。",
    "dickens_15": "狄更斯早期的特写集，分“我们的教区”“场景特写”“人物”“故事”四辑，描写伦敦市井人物与生活。",
    "dickens_14": "狄更斯中短篇小说选，收《一个穷人谈专利权》《信号员》等十一篇与剧本体的《此路不通》，前有译本序。",
    "dickens_13": "狄更斯 1842 年访问美国后写成的游记，按行程写波士顿、纽约、费城、华盛顿、匹兹堡、辛辛那提、尼亚加拉等地的见闻，兼论奴隶制度，附译本序。",
    "dickens_12": "狄更斯 1844—1845 年旅居意大利后写成的游记，从法国取道热那亚、波伦亚、罗马、那不勒斯一路写来，记风物、旅店与人情，附译后记。",
    "dickens_11": "狄更斯的五篇圣诞故事合集：《圣诞欢歌》《古教堂的钟声》《炉边蟋蟀》《人生的战斗》《着魔的人》，附译者前记。",
    "dickens_10": "狄更斯未完成的最后一部长篇，写小镇修院城里唱诗班指挥约翰·贾斯珀与侄儿爱德温·德鲁德的失踪，全书仅成二十二章。",
    "dickens_09": "狄更斯晚期长篇的下册（第三、四部），写遗产与身份的谜底在伦敦各色人物的纠葛中逐步揭开，附作者跋。",
    "dickens_08": "狄更斯晚期长篇的上册（第一、二部），以泰晤士河上打捞浮尸和鲍芬先生继承垃圾堆遗产起笔，写伦敦各阶层围绕遗产与身份的交织。",
    "dickens_07": "狄更斯的成长小说，孤儿匹普由乡村铁匠学徒一夜成为受人资助的“绅士”，在伦敦的际遇与梦想幻灭之间走向成熟。",
    "dickens_06": "狄更斯的历史小说，以法国大革命前后的巴黎与伦敦为背景，写马奈特医生一家与诺曼底贵族厄弗里蒙德、卡尔顿的命运交织。",
    "dickens_05": "狄更斯的长篇小说，分上卷“贫困”、下卷“富有”，以马夏尔西债务人监狱里出生的小杜丽一家的遭遇，描写债务、官僚机构与金钱对人的支配；书前有译本序和作者原序。",
    "dickens_04": "狄更斯的长篇小说，分播种、收割、入仓三卷，以焦煤镇的功利主义教育与工厂主庞德贝为中心，批评维多利亚时代的事实崇拜；书前有《略论〈艰难时世〉》。",
    "dickens_03": "狄更斯的长篇小说，以大法官庭久拖不决的遗产诉讼为线索，交织艾丝特的自述与全知叙述，展现伦敦上流社会与底层社会，书前有朱虹的译本序。",
    "dickens_02": "狄更斯的自传性长篇小说上册，讲述大卫·科波菲尔从出生、寄人篱下到少年在伦敦做工，投奔姨婆并求学成长的经历，收第一至第二十九章。",
    "dickens_01": "狄更斯圣诞故事三篇：《常青树客栈》《不明其主的行李》和《圣诞颂歌》（吝啬鬼斯克鲁奇被三个圣诞精灵点化的故事），附编后记。",
    "ershishijideshu": "《纽约时报书评》百年精选：按年代编排1897至1997年的书评、访谈、来函与随笔，另收1972至1997年编辑选书及各年代文学轶闻。",
    "ershishijizhongguowenxuezuopinxuan": "按上、中、下三编分散文、诗歌、小说、戏剧各部分，选收鲁迅、周作人、冰心、曹禺、巴金、老舍、张爱玲，以及北岛、莫言、余华等现当代作家的作品或节选，每篇附阅读思考。",
    "ershishijinvzuojiasanwen": "收录冰心、陈衡哲、林徽因、杨绛、三毛、王安忆等数十位二十世纪中国女作家散文的选本；本稿仅录入扫描件前部十篇（冰心至庐隐）。",
    "n2010": "克拉克“太空漫游”系列第二部：人类飞船飞向木星，探查“发现”号的下落与那块神秘的黑色石板。",
    "n1999": "尼克松1988年著作，回顾二十世纪的冷战史，论述如何威慑、竞争与谈判以对付苏联，并分析中国、日本、欧洲、第三世界与美国自身。",
    "n1950": "复旦史学专刊论文集，收1950年代中国经济、社会、外交与国民党改造等专题论文十六篇及学术讨论会综述。",
    "n1934": "以杂志专栏的形式回望1934年的中国：名人聚焦、秘闻曝光、边疆风云、中日纠葛、政局动向、经济生活、民情民风、战事纪要等篇目，并附故人图传与本年要录。",
    "n1928": "“百年中国文学总系”之一，以1928年为切口，考察革命文学论争、鲁迅、周作人、沈从文、新感觉派与茅盾等当年的文学格局。",
    "n1900": "以义和团运动、八国联军侵华和东南互保为主线，考察1900年前后清廷、各国公使与地方大员之间的复杂关系。",
    "n1688": "威尔斯著，以1688年为切面，分七个部分讲述这一年前后世界各地的事件与人物，及其相互之间的联系。",
    "n1453": "英国拜占庭学家朗西曼的名著，依据东西方史料叙述奥斯曼苏丹穆罕默德二世围攻并攻陷君士坦丁堡的经过及其前因后果。",
    "bolaniao_2666": "波拉尼奥的遗作长篇小说，分文学评论家、阿玛尔菲塔诺、法特、罪行、阿琴波尔迪五个部分，从四位评论家寻访失踪作家，写到墨西哥边境小城的连环命案。",
    "luxunzuopinji": "按短篇小说、杂文、书信、文论（另有散文·诗歌）整理的鲁迅作品：《呐喊》《彷徨》《故事新编》，十余部杂文集，《两地书》与按年编排的书信，《汉文学史纲要》与序跋；文字与注释据《鲁迅全集》（1981 年版）。",
    "mishimazuopinji": "按长篇小说、短篇小说、戏剧、散文随笔、传记研究分类整理的三岛由纪夫作品：《假面自白》《禁色》《金阁寺》《潮骚》《镜子之家》《丰饶之海》四部曲等长篇，多部短篇集，《萨德侯爵夫人》与近代能乐、歌舞伎剧本，《太阳与铁》《残酷之美》《叶隐入门》等随笔，以及《美与暴烈》；同一作品只取一个译本。",
    "higashinozuopinji": "按伽利略系列、加贺恭一郎系列、独立长篇分类整理的东野圭吾推理小说：《侦探伽利略》《嫌疑人X的献身》《伽利略的苦恼》《盛夏方程式》《禁断的魔术》，《恶意》《谁杀了她》《新参者》，以及《解忧杂货店》；同一作品只取一个译本。",
    "kawabatayasunarizuopinji": "按中长篇小说、短篇与掌小说、随笔与评论、研究、书信与日记分类整理的川端康成作品：《雪国》《古都》《千只鹤》《睡美人》《名人》《舞姬》《山音》《伊豆的舞女》《东京人》等长篇，《掌小说全集》与多部短篇，游记、文艺评论与自作解说，以及家书与日记；以叶渭渠、唐月梅译本为先，其余取他人译本，同一作品只取一个译本。",
    "wangxiaobozuopinji": "按《王小波全集》（云南人民出版社）整理：长篇小说、中篇小说、短篇小说、剧本、两卷杂文与书信，各篇单独成页（传记不收）。",
    "maerkesizuopinji": "马尔克斯作品选：《百年孤独》《霍乱时期的爱情》《族长的没落》《迷宫中的将军》等长中篇，《礼拜二午睡时刻》《超越爱情的永恒之死》等短篇，纪实作品《一个海难幸存者的故事》《一起连环绑架案的新闻》《米格尔在智利的地下行动》，剧本《劫持》，以及演讲集《我不是来演讲的》与《马尔克斯散文精选》。",
    "bolangtesanjiemei": "勃朗特三姐妹：夏洛蒂的《简·爱》《谢利》《维莱特》《教师》、早期作品集、诗全编与书信集，艾米莉的《呼啸山庄》（杨苡译）与诗全编，安妮的《艾格妮丝·格雷》《女房客》，另收盖斯凯尔夫人的《夏洛蒂·勃朗特传》。",
    "kafuka": "卡夫卡：长篇《失踪者》《诉讼》《城堡》，短篇小说（《判决》《变形记》《在流刑营》《乡村医生》等，分生前问世之作、遗作中之佳作、微型小说三辑），日记与旅游日记，书信、家书、《致父亲》、致菲莉斯与致密伦娜的情书，以及随笔、雅诺施《卡夫卡谈话录》，据河北教育版《卡夫卡全集》。",
    "mingzhumingyi": "人民文学出版社“名著名译插图本”丛书：荷马史诗、《十日谈》《浮士德》《巨人传》《红与黑》《复活》《飘》《雪国》《源氏物语》《瓦尔登湖》等百余种中外名著。",
    "renwenyushehui": "译林出版社“人文与社会译丛”（刘东 主编），按丛书序号排列，目前收入序号 1—160 号（缺 136、147、154），尚未逐字校对。",
    "yuhuazuopinji": "余华作品集：长篇《在细雨中呼喊》《活着》《许三观卖血记》《兄弟》《文城》《第七天》《卢克明的偷偷一笑》，中短篇小说集《世事如烟》《现实一种》《战栗》《我胆小如鼠》《鲜血梅花》《黄昏里的男孩》，随笔集《没有一条道路是重复的》《温暖和百感交集的旅程》《音乐影响了我的写作》《我们生活在巨大的差距里》。",
    "moyanzuopinji": "莫言作品集：长篇《檀香刑》《生死疲劳》《蛙》，小说集《晚熟的人》，以及演讲集《讲故事的人》《我们都是被偷换的孩子》《贫富与欲望》。",
    "taizaizhizuopinji": "太宰治作品选：《人间失格》《斜阳》《惜别》《津轻》《潘多拉的盒子》《正义与微笑》等长中篇，以及《奔跑吧！梅勒斯》《女生徒》《小丑之花》《阴火》《小说灯笼》《御伽草纸》各集短篇，每篇单独成页。",
    "jiechuanlongzhijiezuopinji": "按《芥川龙之介全集》（山东文艺出版社 2005）整理：小说、小品、随笔、诗歌、游记与日记、评论、书评剧评与人物记、序跋与杂录、书简遗书与年谱，各篇单独成页。",
    "bofuwazuopinji": "按小说、回忆录、论著分类整理的波伏娃作品：长篇小说《女客》《他人的血》《人都是要死的》，回忆录《她弥留之际》《向萨特告别：永别的仪式》，以及《第二性》全译本（分两卷）。",
    "murakamizuopinji": "按长篇小说、短篇小说、随笔、游记、访谈与研究分类整理的村上春树作品：《寻羊冒险记》《舞！舞！舞！》《奇鸟行状录》《1Q84》《刺杀骑士团长》等长篇，《再袭面包店》《神的孩子全跳舞》《没有女人的男人们》等短篇集，《终究悲哀的外国语》《当我谈跑步时，我谈些什么》等随笔，《远方的鼓声》等游记，以及《地下》《猫头鹰在黄昏起飞》和《村上春树小说艺术研究》；同一作品只取一个译本。",
    "daoqitengcunzuopinji": "按长篇小说、散文分类整理的岛崎藤村作品：《破戒》《春》《家》三部长篇，以及《千曲川速写》《故乡》《童年的故事》《静静的草屋及其他》等散文。",
    "anbugongfangzuopinji": "按小说、戏剧、随笔、研究分类整理的安部公房作品：《砂女》《他人的脸》《燃烧的地图》《箱男》《樱花号方舟》《饥饿同盟》等长篇，《墙》等中短篇，剧本《幽灵在这儿》，以及李讴琳的研究专著《安部公房——都市中的文艺先锋》。",
    "linfumeizizuopinji": "按长篇小说、中短篇小说、随笔分类整理的林芙美子作品：《放浪记》《浮云》两部长篇，以及《晚菊》《风琴与鱼町》《清贫记》等中短篇。",
    "senouwaizuopinji": "按小说、随笔分类整理的森鸥外作品：长篇《青年》《雁》，《舞姬》《阿部家族》《山椒大夫》《高濑舟》等中短篇，另附生平及创作年表。",
    "yongjinghefengzuopinji": "按小说、游记体短篇、随笔、日记分类整理的永井荷风作品：《地狱之花》《竞艳》《濹东绮谭》《隅田川》《法兰西物语》《美利坚物语》、散文随笔与《断肠亭日记》选；同一作品只取一个译本。",
    "tianshanhuadaizuopinji": "田山花袋作品：《棉被》《乡村教师》《重右卫门的结局》。",
    "dubianchunyizuopinji": "按长篇小说、中短篇小说、随笔分类整理的渡边淳一作品：《失乐园》《红花》《无影灯》《复乐园》《紫阳花日记》《麻醉》等长篇，《光与影》等中短篇，《钝感力》《男人这东西》《女人这东西》《男女有别》等随笔。",
    "natsumesosekizuopinji": "按长篇小说、短篇小说、随笔、游记分类整理的夏目漱石作品：《我是猫》《哥儿》《旅宿》，爱情三部曲《三四郎》《后来的事》《门》，后期三部曲《春分之后》《使者》《心》，以及《路边草》《明与暗》，另有短篇与随笔集和《满韩漫游》；同一作品只取一个译本。",
    "sartrewenji": "按小说、戏剧、文论、书信、哲学、传记研究分类整理的萨特作品：《恶心》《墙》《文字生涯》与长篇《自由之路》三部，《苍蝇》《隔离审讯》《脏手》《魔鬼与上帝》等九部戏剧，《什么是文学？》等文论，以及《寄语海狸》书信（据人民文学出版社《萨特文集》2005 年版）；另收《存在与虚无》《存在主义是一种人道主义》《辩证理性批判》两卷等哲学著作，以及波伏瓦《萨特传》《20世纪的两位知识分子：萨特与阿隆》等传记研究。",
    "yisuoyanyu": "王充闾散文集，分四辑，收《回归》《香冢》《情在不能醒》《西洋景》《一蓑烟雨任平生》等三十三篇，写乡土、历史人物与异域见闻，谈文论世。",
    "zhenshisongmeiling": "记述宋美龄一生的传记，主要依据她昔日随从、秘书、医疗人员、副官等人的口述，兼及两岸书刊，分上篇、中篇、下篇叙其日常起居、大陆旧事与迁台后的晚年。",
    "yideyuchao": "欧阳予倩1951—1959年所写戏剧、舞蹈艺术论文选，涉及戏曲传统、台词与演员修养、粤剧、昆剧、唐代舞蹈及对外国歌舞的评介。",
    "yiyegudiantong": "面向入门者的古典音乐指南：谈听古典音乐的态度，概述音乐史各时期，介绍作曲家与名曲，并说明购买古典CD时的曲式术语。",
    "yipianhongye": "石评梅的散文、小说、日记、书信合集，另收六幕剧《这是谁的罪》及相关论辩文章，共一百余篇。",
    "baiyimeng": "闻一多卷：收《女神之时代精神》《一个白日梦》《最后一次的讲演》等杂文三十八篇，及《红烛》《死水》等集中的新诗，另有诗剧《李白之死》。",
    "yidaicirenliqingzhao": "李清照主题普及读本：概述、生平年表、所选词诗文（附注释与简析）、民间传说故事，以及古今咏赞、评论、纪念馆介绍和著录表。",
    "yishengqishi": "依《圣经》旧约顺序，从创世到犹太人被掳归回，用通俗笔调讲述一百则圣经故事。",
    "qiguochunqiu": "元代讲史平话，演孙膑、乐毅、鬼谷子等齐燕战事，分上中下三卷，所据为中国古典文学出版社整理本，附校勘表。",
    "sanguorenwusanlun": "史学家方诗铭以人物为中心，依据现存史料写成七十篇散论，从董卓、吕布、曹操、袁绍到孙坚、周瑜、刘备、诸葛亮、何晏，还三国人物以本来面目。",
    "sanguoshihua": "史学家吕思勉写给大众的通俗史话，从宦官、外戚、黄巾说到曹操、赤壁、姜维与钟会、司马氏兴亡，共二十篇，纠正《三国演义》式的旧观点。",
    "yuguofan": "余国藩论《红楼梦》《西游记》及中西比较、儒学与宗教研究的论文选集，由李奭学编译，分论《红楼梦》、论《西游记》、其他三辑，另附《西游记》论文四篇。",
    "lixiangguoshixue": "从道德理想主义与政治工具论角度研究柏拉图《理想国》的诗学，论心灵诗学、身体诗学、摹仿论及哲学与诗歌之争。",
    "sanrenxing": "传记文学作品，从婚姻与家庭的角度叙写鲁迅与朱安、许广平的感情纠葛，自周家败落、鲁迅奉母命完婚，写到鲁迅逝世及朱安、许广平的晚年。",
    "jinsebiji": "英语原典辅导小册子：梳理《金色笔记》各本笔记的叙事概要与阅读要点，并收译者序、文论、莱辛来信、研究综述及莱辛《前言》等背景材料。",
    "yigerentiaowu": "逐章讲述安徒生、卡夫卡、普鲁斯特、尼采、萨特、波伏瓦、凡·高、贝多芬等十六位西方文人的情感经历与独身生活，探讨独身与其创作的关联。",
    "yigerencunzhuang": "刘亮程的散文集，写西北村庄黄沙梁的人、牲畜与田野，分人畜共居的村庄、荒芜家园、扛着铁锨进城三辑，另附序、跋与评论。",
    "qingfuriji": "庐隐中短篇小说与散文选集，收《海滨故人》《或人的悲哀》《一个情妇的日记》等小说二十一篇，及《东京小品》《玫瑰的刺》等散文十三篇。",
    "yiriyitan": "九七老人马相伯晚年口述、王瑞霖笔录的六十七篇谈话，涉及时政、外交、教育与学术；前附朱维铮评传，后附生平简表。",
    "zgwenxueshi": "自先秦至清代的中国文学通史，分九篇二十七章，按时代叙述诗歌、辞赋、词曲、小说的源流与代表作品。",
    "yitouzhu": "英国哲学家巴吉尼以一百个短小的思想实验，涉及知识、自我、伦理、心灵与社会等问题，每个情景之后附有评论与参照条目。",
    "moshengnvren": "茨威格作品集之一，收中短篇小说十篇，含《普拉特尔的春天》《贵妇失宠》《马来狂人》及同名的《一个陌生女人的来信》等。",
    "feiwuyishujia": "菲利普·K·迪克的非科幻长篇小说，写五十年代加利福尼亚北部一个怪异的“废物艺术家”叙述者，围绕朋友查理夫妇与内森之间的婚姻纠葛与悲剧展开。",
    "zgsixiangshijiangao": "上海大学中国古代思想史课程教材，分九讲介绍中国思想的起源、元典、百家争鸣及儒、道、佛与西学等因素，各讲附参考资料、基本典籍、扩展读物与思考题。",
    "luandouzhilian": "台湾新文学史上第一部白话新诗集，收1924至1925年所作五十五首抒情诗，并附诗论《诗体的解放》及相关回忆、评介文字。",
    "ershiwushikuaidu": "“中国文化精华文库”之一。按《史记》至《清史稿》八编，导读之后分题译述历史人物与事件，并附二十五史原文选录。",
    "zgjdsshiwujiang": "以专题讲义形式讲述近代中国鸦片烟毒、不平等条约、通商口岸、股市兴衰、风俗流变、乡村建设、灾荒人祸、公共卫生等十五个问题。",
    "dwzj_30": "清德宗光绪帝载湉（1871—1908）的传记，叙述其即位、亲政，甲午战争、戊戌变法及被囚终老的经历，书末有结语与后记。",
    "dwzj_29": "叙述清世宗雍正帝胤禛的生平与政治：夺嫡称帝、整肃朋党、赋役吏治与军机处等改革、西南西北经略，并论其才识性格及历史地位。",
    "dwzj_28": "乾隆帝的评传，分五章叙述其青少年时期与初政、盛世、由盛转衰、个人生活，书末附乾隆帝弘历年表。",
    "dwzj_27": "传记，叙述康熙帝从幼年践祚、智除鳌拜，到平三藩、收台湾、抗击沙俄、三征噶尔丹、治理西藏、整饬吏治、治理黄淮，直至晚年废立太子与去世的一生。",
    "dwzj_26": "传记，叙述清太祖努尔哈赤从建州小部酋长之子起兵，统一女真、与明交战、进据辽东、创立八旗与国策，直至宁远战败病逝的一生。",
    "dwzj_25": "明末代皇帝崇祯（朱由检）的传记，叙其入继大统、清除阉党、剿抚农民军、抗御后金（清）直至煤山自缢及身后余波。",
    "dwzj_24": "明神宗朱翊钧（万历皇帝）的传记，自十岁登极写起，历张居正新政、亲政、三大征、国本之争、矿税之患至驾崩，末章述定陵地宫的营建与发掘。",
    "dwzj_23": "明世宗嘉靖皇帝朱厚熜的传记，叙其兴藩出身、入继大统、大礼议、更定祀典、边患倭寇、严嵩与青词、晚年玄修及身后。",
    "dwzj_22": "传记，叙述明成祖朱棣自出生、就藩燕京、靖难起兵夺位，到经营边疆、郑和下西洋、迁都北京、五征漠北及晚年立储之争的一生，并评述其功过。",
    "dwzj_21": "明世宗嘉靖皇帝朱厚熜的传记，述其以藩王入继大统、大礼议、崇道修玄、严嵩专权、南倭北虏及晚年驾崩等事。",
    "dwzj_20": "吴晗以四易其稿的传记，叙述朱元璋从流浪青年、红军大帅到开国皇帝的一生，并论及明初政权、生产、内部矛盾与家庭生活。",
    "dwzj_19": "全面叙述元世祖忽必烈的家世、藩王生涯、建元统一、行省与吐蕃治理、对外征伐、科技儒释道及晚年政局，并总评其功过的传记。",
    "dwzj_18": "朱耀廷著成吉思汗传记：自蒙古族源、铁木真的苦难成长与统一蒙古，到建国称汗、南下伐金、西征花剌子模、灭西夏及身后评说，附世系表与大事年表。",
    "dwzj_17": "宋太祖赵匡胤的传记，叙其家世、军旅与陈桥兵变，统一战争，朝廷、地方与军政制度，经济文教，皇位传承之谜及其历史地位。",
    "dwzj_16": "“中国历代帝王传记”丛书之一，叙述唐宪宗李纯的成长、永贞内禅、元和新政、平定藩镇、经济财政、民族政策、文化及晚年与身后评价。",
    "dwzj_15": "唐玄宗李隆基的传记，叙其青少年时代、诛韦后与太平公主、开元之治与天宝乱政，兼述杨贵妃与安史之乱，末章考辨李杨传说的流变。",
    "dwzj_14": "台湾史家雷家骥所著武则天全传，自家世、人格、入宫、立后写到称帝、治国与神龙政变，兼论其国防外交、社会文化与家庭关系。",
    "dwzj_13": "系统叙述唐太宗李世民的一生：晋阳起兵、统一战争、玄武门之变与贞观之治，论其用人、纳谏、法制、民族与文教政策，兼及废立太子之争、宫闱生活及后世评价。",
    "dwzj_12": "“中国历代帝王传记”丛书之一，叙唐高祖李渊的家世、太原起兵、统一全国、制度建设、玄武门之变与晚年，并考辨相关史书记载。",
    "dwzj_11": "传记体通史式研究：叙述隋炀帝杨广的家世、平陈与夺嫡登基，营东都开运河、大修文治、经略四方、三征高丽直至江都被弑，并评其功过，兼论隋亡之鉴。",
    "dwzj_10": "“中国历代帝王传记”丛书之一，叙述隋文帝杨坚的家世、代周建隋、统一南北与开皇之治，以及晚年家族纷争与身后评价，附年表、地名与论著目录。",
    "dwzj_09": "西晋开国皇帝司马炎的传记，述其家世、受禅建晋、平吴统一、吴蜀治理、太康之治、民族政策、后宫、立储与齐王攸之争、党争奢靡及托孤，兼论西晋制度。",
    "dwzj_08": "“中国历代帝王传记”丛书之一，叙述孙权的家世、继业，赤壁、夷陵之战，称帝与治国，以及晚年失误和吴国覆亡。",
    "dwzj_07": "为东汉末年至三国蜀汉开国皇帝刘备立传，叙其家世、起兵、依违群雄、入蜀称帝与夷陵之败，并评其为人用兵及后继之事，末章论《三国演义》对刘备形象的塑造。",
    "dwzj_06": "“中国历代帝王传记”丛书之一，系统叙述曹操的家世、起兵、统一北方的征战与施政，兼论其文学、性格、家庭及后世评价。",
    "dwzj_05": "传记，叙述东汉光武帝刘秀从出身、起兵、统一天下到建立东汉、治国与晚年的生平经历。",
    "dwzj_04": "“中国历代帝王传记”丛书之一，叙述新朝皇帝王莽的一生，从西汉后期的社会矛盾、王氏外戚的崛起写到代汉立新、改制、起义与败亡，并评说其功过。",
    "dwzj_03": "叙述西汉宣帝刘询的生平与政事：昭帝之死、昌邑王刘贺的旋立旋废、病已即位、与霍光及霍氏的角力和清算，以及亲政后的“中兴”治绩与评价。",
    "dwzj_02": "杨生民著，“中国历代帝王传记”丛书之一，分十二章，叙汉武帝的少年经历、尊儒与法治、经济与政治体制改革、对外用兵、文化科技、祭祀方士、晚年悔过、臣下后宫及历史地位。",
    "dwzj_01": "秦始皇的评传，分十六章叙述其家世、亲政、统一、称帝及思想、制度、经济、法制、工程、生活、暴政、结局，末章综述历代史评。",
    "sudongpoxinzhuan": "李一冰所著苏轼传记，以苏诗为主要材料，按年代叙述苏轼自出生至逝世的生平、仕途、交游与诗文书画，另附后记、作者之子所撰文章及苏轼与宋朝大事年表。",
    "sudongpozhuan": "林语堂以英文撰写的苏轼传记，张振玉译为中文，依时序叙述苏东坡的家世、仕途、贬谪与诗文书画，并写北宋新旧党争的背景。",
    "qilimazhaluo": "海明威的短篇小说名篇：作家哈里在非洲狩猎途中因腿伤坏疽而濒死，在昏睡与清醒间回望一生，感叹才华被安逸与金钱消磨。",
    "zw100_97": "马原中短篇小说集，收《夏娃——可是……可是》《零公里处》《新忏悔录》《海边也是一个世界》《冈底斯的诱惑》《西海的无帆船》六篇，附作者小传与万之序。",
    "zw100_89": "陈若曦短篇小说集，收《晶晶的生日》《耿尔在北京》《尹县长》《值夜》《查户口》《任秀兰》六篇，写“文化大革命”年代大陆的知识分子与干部。",
    "zw100_88": "朱天心自选小说集，收《时移事往》《有人怕鬼》《无情刀》《想我眷村的兄弟们》《从前从前有个浦岛太郎》《预知死亡纪事》《拉曼查志士》《古都》八篇，附阿城序及三篇评论。",
    "zw100_66": "柔石作品精编，红色经典丛书之一。收中篇《二月》《三姊妹》，短篇《疯人》《为奴隶的母亲》等，及诗歌、散文、通讯，卷首有杨东标前言与鲁迅《〈二月〉小引》。",
    "zw100_100_1": "长篇历史小说《雍正皇帝》第一卷。康熙晚年诸皇子争夺储位，四阿哥胤禛一面办差一面周旋，终于继承大统。",
    "zw100_99": "无名氏的两部中篇小说合集：《北极风情画》写华山雪夜怪客讲述在西伯利亚托木斯克与俄国少女的恋情；《塔里的女人》写战时南京一段爱情与幻灭。",
    "zw100_98": "林斤澜自选小说集，收《矮凳桥风情》《十年十癔》两大系列及《门》《轻重小驴车》《火葬场的哥儿们》等短中篇，附自序与孟悦跋。",
    "zw100_96": "长篇小说。老人福贵向“我”讲述自己一生的经历：从富家子弟败光家产，到战乱、饥荒、政治运动中亲人一个个离去，最终与一头老牛相伴。",
    "zw100_94": "卫斯理科幻系列第二部。卫斯理在北海道滑雪时遇见流蓝色血的男人，其后牵出国际警方、日本帮派与某国大使馆争夺一只神秘硬金属箱的离奇事件。",
    "zw100_93": "小说集，收《鸠摩罗什》《将军底头》《石秀》《阿褴公主》四篇历史题材小说，以弗洛伊德心理分析手法重写古事，1932年初版。",
    "zw100_91": "香港女作家亦舒的长篇小说，写剑桥留学生姜喜宝为金钱依附富翁勖存姿，又与其子女、医生宋家明纠缠的故事。",
    "zw100_90": "短篇小说集。收《悬荡》《鸡翎图》《将军碑》《如果林秀雄》《四喜忧国》《饥饿》等十三篇，卷首有作者序《偶然之必要》。",
    "zw100_87": "武侠小说。明末万历至天启年间，武当弟子卓一航与天山侠女练霓裳（玉罗刹）相恋，却因正邪之分与宫闱党争而离合，练霓裳悲愤之下一夜白头。",
    "zw100_86": "台湾作家苏伟贞的长篇小说，写两个同名的女子晨勉在香港、新加坡、台北等地的情感与身体经验，获第一届时报文学百万小说奖评审团推荐奖。",
    "zw100_85": "琼瑶长篇处女作。写台北高中女生江雁容与年长的国文老师康南相恋，受家庭、学校与世俗压力阻隔，终致悲剧收场。",
    "zw100_84": "武侠小说。盗帅楚留香与胡铁花、姬冰雁等友人行走江湖，连闯《血海飘香》《大沙漠》《画眉鸟》三个故事，共九十八章。",
    "zw100_83": "台湾作家李昂的“鹿城故事”小说集：辑一收《辞乡》等八篇短篇，辑二为中篇《杀夫》，写鹿港屠夫之妻林市不堪凌虐，以屠刀杀夫。",
    "zw100_82": "以京剧《霸王别姬》为引，写师兄弟段小楼、程蝶衣与妓女菊仙三人，自民国至“文革”后数十年间的爱恨纠葛。",
    "zw100_81": "苏童中篇小说集，收《妻妾成群》《妇女生活》《另一种妇女生活》《园艺》四篇，写旧式大宅、市井与郊区人家中女性的命运。",
    "zw100_80": "短篇小说。台湾中年男子赖索在一天里往返于现在与过往，回想童年、牢狱、婚姻与旧日追随的韩先生，傍晚赶往电视台想与韩先生重逢。",
    "zw100_79": "依据北平地方法院刑事审判档案，考察1937至1949年战乱中北平下层妇女的劳作、婚姻、邻里与流动，及其弃夫潜逃、通奸、重婚等案件。",
    "zw100_78": "刘恒中短篇小说集，收《狗日的粮食》《白涡》《虚证》《伏羲伏羲》《教育诗》《贫嘴张大民的幸福生活》六篇。",
    "zw100_77": "王小波中短篇小说集，收《黄金时代》《三十而立》《似水流年》《革命时期的爱情》《我的阴阳两界》五篇，写王二等人在特殊年代里的生活与情爱。",
    "zw100_76": "长篇小说。1980年作，以多位人物的内心独白与交叉叙述，写C城大学一群知识分子在“文革”后围绕人道主义、爱情与历史的反思与抉择。",
    "zw100_74": "张洁的长篇小说，写改革开放初期工业部委与汽车厂在体制改革中的新旧之争，及部长、厂长、记者、工人等各色人物的家庭与命运。",
    "zw100_73": "长篇小说。写抗战时期西南联大学生在昆明三分寺新校舍内的生活与友情，人物有小童、大宴、伍宝笙、蔺燕梅等。附作者历版序跋。",
    "zw100_72": "长篇小说。香港一位靠卖稿为生的严肃作家，沉溺于酒，在稿费、文学理想与情感纠葛之间挣扎，全书以意识流手法写成。",
    "zw100_69": "台静农的短篇小说集，收《我的邻居》《天二哥》《红灯》《拜堂》《负伤者》等十四篇，写皖西乡镇与都市小人物的生死悲欢，另有后记。",
    "zw100_67": "长篇小说。抗战时期的上海孤岛，研究哲学的“我”结识美国军医史蒂芬、舞女白苹、交际花梅瀛子与歌者海伦，卷入中美日谍报暗战，爱情与国难交织。",
    "zw100_65": "长篇小说。抗战前后，天津青年张醒亚与唐琪、郑美庄两位女子的爱情纠葛，贯穿抗日、内战、大陆易手的动荡岁月。",
    "zw100_64": "长篇小说。以桑青与桃红的双重身份，通过四封给移民局的信和桑青日记，写一个中国女子从瞿塘峡、北平、台北到美国的流亡与分裂。",
    "zw100_63": "许地山中短篇小说集，收《春桃》《命命鸟》《商人妇》《换巢鸾凤》《枯杨生花》《缀网劳蛛》六篇。",
    "zw100_61": "林语堂以英文写成的长篇小说汉译本，写北京姚、曾、牛三家自义和团事变至抗日战争爆发三十余年的悲欢离合，分道家女儿、庭园悲剧、秋季歌声三卷。",
    "zw100_60_3": "“香港三部曲”第三部：作者以叙述者身份结识黄得云的曾孙女黄蝶娘，由她追述黄家四代的兴衰，写香港百年变迁与半山云园的拆除。",
    "zw100_60_2": "长篇小说“香港三部曲”第二部，写十九世纪末二十世纪初香港：黄得云依靠通译屈亚炳，英国强租新界，屈氏宗族遭难，后入当押业发迹。",
    "zw100_60_1": "长篇小说，香港三部曲第一部：十九世纪末东莞少女黄得云被拐至香港沦为妓女，1894年鼠疫前后与英国官员史密斯的情爱纠葛，折射香港开埠后的历史。",
    "zw100_59": "鸳鸯蝴蝶派开山之作。《玉梨魂》写教师何梦霞与寡妇白梨影的哀情；《雪鸿泪史》为同一故事的日记体改写，叙梦霞的见闻与心迹。",
    "zw100_58": "王蒙1956年的中篇小说，写年轻干部林震初到区委组织部，面对官僚主义的见闻与抗争；另收作者自述、毛泽东谈此作的论文（节选）和创作年表。",
    "zw100_57": "长篇小说。八十年代初，商州州河两岸，退伍青年金狗与小水、英英的情感纠葛，交织着农村改革与河运、办公司、官场的风波，分上、中、下三卷共三十二章。",
    "zw100_56": "于梨华的长篇小说。留美博士牟天磊十年后回台北探亲，在家庭、婚恋与去留之间徘徊，写台湾留学生的“无根”之感。书前有作者《写在前面》与夏志清《序》。",
    "zw100_55_9": "长篇武侠小说《蜀山剑侠传》全集第九卷，含第二五六回至第二八一回：写幻波池妖尸伏诛，李洪、申屠宏、阮征等斗魔宫、救群仙，金蝉、朱文等人破火云岛诸事。",
    "zw100_55_8": "长篇仙侠小说《蜀山剑侠传》第八卷，第二三五至二五五回：易静等人取灵药出陷空岛，谢璎、李英琼等在幻波池与妖尸周旋，火炼妖尸。",
    "zw100_55_7": "长篇武侠神怪小说《蜀山剑侠传》第七卷，自第二一五回至第二三四回，写凝碧崖仙府重建、峨眉群仙聚会，及灌口、岷山、红木岭等处与异派斗法。",
    "zw100_55_6": "长篇武侠神怪小说《蜀山剑侠传》第六卷，自第一九四回至第二一四回，写欧阳霜、玉清大师等与魔女铁姝、妖尸谷辰诸异派斗法，及峨眉门下诸仙侠的际遇。",
    "zw100_55_5": "长篇武侠小说《蜀山剑侠传》第五卷，自第一七五回至第一九三回，写凌云凤得遇崔五姑、白阳崖修炼，及萧逸、欧阳霜夫妻疑案等情节。",
    "zw100_55_4": "长篇武侠神怪小说《蜀山剑侠传》第四卷，第一三八回至第一七四回：写峨眉门下与紫云宫方氏三女等的恩怨，以及众人往南海取天一贞水、赴少室、探幻波池诸事。",
    "zw100_55_3": "长篇武侠小说《蜀山剑侠传》第三卷，自第一〇三回至第一三七回：峨眉凝碧崖开府，诸剑侠与妖人斗法，另写周云从、风子入荒山寻访。",
    "zw100_55_2": "长篇武侠小说《蜀山剑侠传》全集第二卷，含第六一回至第一〇二回：写戴家场斗法、青螺山八魔、紫玲谷与峨眉诸侠的恩怨。",
    "zw100_55_10": "长篇武侠神怪小说《蜀山剑侠传》第十卷，自第二八二回至第三〇九回，写李英琼、易静、李洪、陈岩、笑和尚等与异派妖人斗法，及幻波池、小南极诸地的奇遇。",
    "zw100_55_1": "长篇仙侠小说《蜀山剑侠传》第一卷（第一至六十回），写峨眉、青城等派剑仙，从周淳入蜀拜师、慈云寺斗法，到李英琼出山。",
    "zw100_54": "朱天文小说集，收《小毕的故事》《伊甸不再》《最想念的季节》《炎夏之都》《柴师父》《世纪末的华丽》等十一篇，附詹宏志序与王德威评论。",
    "zw100_53": "朱西甯短篇小说集，收《贼》《新坟》《刽子手》《捶帖》《余烬》《红灯笼》《出殃》《锁壳门》《铁浆》九篇，另附作者代序、阿城跋、刘大任文及文学年表。",
    "zw100_52": "汪曾祺中短篇小说集，收《老鲁》《鸡鸭名家》《受戒》《异秉》《岁寒三友》《晚饭花》等十九篇，多写故乡风物与小人物的日常。",
    "zw100_51": "长篇小说，十八节。香港青年阿果等人在城中工作、生活、成长，作者自绘插图随文，另附何福仁导读与版本说明。",
    "zw100_50": "孙犁小说散文选集：收《荷花淀》《芦花荡》《嘱咐》等抗战小说，及《乡里旧闻》《童年漫忆》《书的梦》等回忆散文，共四十五篇。",
    "zw100_49": "姜贵长篇小说，以民国山东T城方氏大家族的衰微为线索，写早期共产党人在地方的活动，至抗战时期。四十回，章回体。",
    "zw100_48": "长篇小说。以解放初期知识分子思想改造运动为背景，描写文学研究社中余楠、姚宓、许彦成等人的处境与遭遇。",
    "zw100_47_3": "长篇小说《台湾人三部曲》第三部：日据末期，留日台湾青年陆志骧潜回台湾，在新竹山区隐匿逃亡，与山中女子相恋，直至战争结束。",
    "zw100_47_2": "长篇小说《台湾人三部曲》第二部，写日据时期大正末年台湾青年陆维梁投身农民请愿、抗日运动，遭拘捕入狱，终远赴祖国大陆的经历。",
    "zw100_47_1": "长篇小说《台湾人三部曲》第一部，写1895年清廷割台前后，台湾客家陆氏家族在茶乡九座寮庄的生活，以及子弟随民间义军抗击日军的经过。",
    "zw100_46": "长篇小说。抗战前后，青年徐坚白与阿兰、秋明、亚南三位性格迥异的女性相识相恋，在战乱流离中历尽聚散，终成无可挽回的爱情悲剧。",
    "zw100_45": "长篇小说。以四川银城九思堂李氏家族为中心，写家族几代人在近代以来的革命、战争与政治运动中的兴衰与命运。",
    "zw100_44": "穆时英两部短篇小说集《南北极》（八篇）与《公墓》（八篇）合册，含作者改订本题记与自序。",
    "zw100_43": "长篇小说，三卷。写1957年麦收前后京郊东山坞农业社党支部书记萧长春等人，同马之悦等人围绕土地分红、粮食分配等问题展开的斗争。",
    "zw100_42": "长篇小说。民国初年，淮上盐河一带盐枭、缉私营与北洋军阀相互争斗，关八爷与万家楼的恩怨在风沙动荡的乱世中展开。",
    "zw100_41": "长篇政治幻想小说。黄河堤坝被炸后，中国陷入权力崩溃与内战，核武器失控，最终引发全球浩劫，幸存者在荒原上重新开始。",
    "zw100_40": "马来西亚华裔作家李永平的短篇小说集，四卷十二篇，以吉陵镇万福巷为背景，写一个小镇上环环相扣的冤孽与报应。",
    "zw100_39": "分三部写上海弄堂里的王琦瑶：四十年代当选“三小姐”，其后数十年情与爱的沉浮，也写这座城市的世事变迁。",
    "zw100_37": "台湾作家钟理和中短篇小说选，收《原乡人》《逝》《复活》《假黎婆》《雨》《夹竹桃》等二十篇，附斯钦所撰作者评传。",
    "zw100_36_3": "长篇历史小说《曾国藩》下卷，写同治三年金陵攻克后至同治十一年曾国藩去世：裁撤湘军、整饬两江、北上剿捻、天津教案、马新贻被刺案与临终遗嘱。",
    "zw100_36_2": "长篇历史小说《曾国藩》中卷，写曾国藩丁忧起复后进军皖中、出任两江总督、围攻安庆，直至湘军攻下天京、功成封爵而忧惧引退。",
    "zw100_36_1": "长篇历史小说《曾国藩》上卷，写曾国藩丁忧回籍，奉旨办团练，创建湘军，历经长沙、靖港、武昌、田镇、江西诸役。",
    "zw100_35": "以第一人称叙述1949年底云南国军孤军撤入缅甸、转战中缅边区十余年的经历，原以“邓克保”之名连载，含两封致编者函与重印后记。",
    "zw100_34": "台港电影丛书·剧本之一，收台湾电影文学剧本《碧血黄花》（丁善玺，写林觉民夫妇与黄花岗之役）和《嫁妆一牛车》（王祯和，改编自同名小说）。",
    "zw100_33": "台湾作家赖和的短篇小说。叙述者垂钓被人阻拦，与养鱼人起冲突；又目睹衙门里的大人诬指寡妇偷鸡，设法联络乡人驱逐他，终致惹祸。",
    "zw100_31": "金庸最后一部长篇武侠小说，写扬州市井少年韦小宝入宫，辅佐康熙擒鳌拜、平吴三桂、御罗刹的经历，全书五十回，另附《康熙朝的机密奏折》。",
    "zw100_30": "丁玲小说集，收《梦珂》《莎菲女士的日记》《韦护》《水》《我在霞村的时候》《在医院中》等十篇中短篇小说。",
    "zw100_29": "金庸长篇武侠小说。南宋年间，郭靖、杨康两家遭难，二人一在大漠、一在金国长大，郭靖拜江南七怪为师，结识黄蓉，卷入华山论剑与蒙古西征。",
    "zw100_28": "黄春明小说集，收《儿子的大玩偶》《苹果的滋味》《小琪的那顶帽子》《我爱玛莉》等十篇小说，另有作者总序。",
    "zw100_26_3": "长篇历史小说《胡雪岩》第三册，写胡雪岩在苏州、上海、同里等地周旋，应对商场与江湖纠葛，谋划重回杭州另起炉灶。",
    "zw100_26_2": "长篇历史小说《胡雪岩》第二册，接写胡雪岩与王有龄、嵇鹤龄结拜之后，奔走杭州、上海、湖州，经营钱庄、丝业与官场人情，及与阿巧姐的往来。",
    "zw100_26_1": "长篇历史小说《胡雪岩》第一册，写杭州人胡雪岩资助落魄的王有龄进京捐官，继而开设阜康钱庄、经办漕粮海运，由此涉足官场与商场。",
    "zw100_24": "长篇小说。写上海青年世钧与曼桢相识相恋，因曼桢姐姐曼璐的算计与战乱离散，十数年后重逢，已是物是人非。",
    "zw100_23": "台湾作家吴浊流的长篇小说。写日据时期台湾知识分子胡太明从乡塾、留学日本到赴大陆、返台的一生，附作者《本篇概略》和陈映真《试评》。",
    "zw100_22": "韩少功长篇小说，仿词典体例，以一百余个词条追忆湖南马桥村的知青岁月与方言生活。",
    "zw100_11": "长篇小说。抗战末期重庆，小公务员汪文宣、妻曾树生与母亲同处一室，婆媳失和，家庭在贫病与离散中走向破灭。",
    "zw100_100_3": "长篇历史小说《雍正皇帝》第三卷，写雍正四年至十三年：年羹尧、隆科多事败后，雍正惩治诸弟、整饬吏治，弘时、弘历皇子相争，终至雍正暴亡。",
    "zw100_100_2": "长篇历史小说《雍正皇帝》第二卷。雍正继位之初，整肃吏治，对付八爷党与十四弟，处置年羹尧、隆科多，君臣、兄弟之间波谲云诡。",
    "zw100_70": "林海音的自传体短篇小说集，由《惠安馆传奇》《我们看海去》《兰姨娘》《驴打滚儿》《爸爸的花儿落了》五篇组成，以小女孩英子的眼光回忆二十年代北京城南的童年。",
    "zw100_71": "长篇小说。以胶东洼狸镇隋、赵、李三大家族和粉丝工业的兴衰为线索，写土改以来数十年的历史变迁与人物命运。",
    "zw100_75": "短篇小说集，收《果园城》《“鬼爷”》《葛天民》《桃红》等十七篇，以假想的中原小城“果园城”为背景，写其中小人物的命运。",
    "qsyy_qianhan": "章回体历史演义，叙西汉二百余年史事，自秦始皇出世、楚汉相争、汉高祖建国，经文景武昭宣诸朝，至外戚擅政、王莽篡汉，共一百回。",
    "qsyy_houhan": "章回体历史演义，叙东汉史事，自王莽篡汉、光武中兴，历宦官外戚专权、党锢、黄巾、董卓之乱，至三国鼎立、司马氏代魏，共一百回。",
    "qsyy_liangjin": "章回体历史演义，叙西晋武帝代魏至东晋覆亡、刘裕代晋，兼述五胡十六国兴替，共一百回。",
    "qsyy_nanbeichao": "章回体历史演义，叙宋齐梁陈与北魏、东西魏、北齐北周两百余年兴亡，自刘裕崛起写至隋文帝统一、炀帝被弑，共一百回。",
    "qsyy_tang": "章回体历史演义，叙唐朝兴亡，自李渊晋阳起兵，历贞观、武周、开元、安史之乱，至朱全忠篡唐，共一百回。",
    "qsyy_wudai": "章回体历史演义，演述朱温篡唐、五代更迭及十国兴亡，迄于周世宗殂、赵匡胤陈桥受禅，共六十回。",
    "qsyy_song": "章回体历史演义，叙北宋至南宋兴亡，自宋太祖出身写起，历靖康之变、南渡，至宋亡，共一百回。",
    "qsyy_yuan": "章回体历史演义，从蒙古先世与成吉思汗崛起写起，经灭宋，至元顺帝出走、元亡，共六十回。",
    "qsyy_ming": "章回体历史演义（即《明史演义》），自朱元璋起兵濠州叙起，历诸帝，至崇祯殉国、南明覆亡，共一百回。",
    "qsyy_qing": "章回体历史演义，自清太祖兴起叙起，历入关、康雍乾盛世，至鸦片战争、太平天国、甲午、戊戌、庚子，终于宣统退位，共一百回。",
    "qsyy_minguo": "章回体历史演义（《民国演义》），自武昌起义、民国肇建写起，叙袁世凯称帝、军阀混战、护法战争，至第二次直奉战争前夕，共一百六十回。",
    "qsyy_han_gy": "章回体历史演义，以宫廷女性为主线，叙西汉史事，自刘邦起事、吕后专权至王莽篡汉，再写东汉宫闱外戚，终于蜀汉亡国，共一百二十回。",
    "qsyy_sui_gw": "章回小说，自南朝宋宫闱秽事写起，叙北周、隋文帝、独孤后、炀帝及后宫诸妃，至隋亡、萧后流落突厥，共一百回。",
    "qsyy_tang_gy": "章回体历史演义，叙隋炀帝、唐太宗、武则天、唐玄宗与杨贵妃等隋唐宫廷故事，下及肃代德宪诸朝，至五代更替，共一百回。",
    "qsyy_ming_gw": "章回体历史演义，以宫闱后妃、帝王私事为线索，叙元代蒙古兴起、朱元璋建明及历朝宫廷内外故事，至明亡、清初，共一百二十回。",
    "qsyy_qing_gy": "章回体历史演义，写清朝从努尔哈赤起兵到光绪、宣统两朝的宫廷后妃、宗室与朝臣旧事，终于溥仪逊位，共一百回。",
    "qsyy_qing_ms": "章回体历史演义（即《清史演义》），从清太祖努尔哈赤兴起写起，经顺康雍乾，历鸦片战争、太平天国、甲午、戊戌、庚子，至宣统逊位，共一百四十回。",
    "zhxd_01": "中国第一部系统的汉语语法著作，1898年初刊。仿拉丁语法体系，以经史子集例句分类讨论名、代、动、静、状、介、连、助、叹九类字及句读。",
    "zhxd_02": "章太炎的学术论文集，分小学、文学、诸子学三卷，论文字音韵、文章流别与先秦诸子，附录三篇，并附学术年表与评论。",
    "zhxd_03": "收王国维《红楼梦》评论、《人间词话》《宋元戏曲考》三种文学论著，附《人间词》、词话未刊稿、词曲散论及自序、跋文，并附年表与导读。",
    "zhxd_04": "收吴梅《顾曲麈谈》《曲学通论》《中国戏曲概论》《词学通论》四种词曲论著，附吴梅学术年表与词曲研究论著述评。",
    "zhxd_05": "刘师培在北京大学的两种文学史讲义合编：前者分五课论汉魏至陈的文学变迁，后者论汉魏六朝专家文的研究门径，附《论文杂记》。",
    "zhxd_06": "郭绍虞所著中国文学批评史，上册以问题为纲述周秦至北宋文学观念的演变，下册以批评家为纲论南宋金元、明、清三代的文学批评，附学术年表与研究评述。",
    "zhxd_07": "于省吾考释甲骨文字的论集，上、中、下三卷及附录共一百九十篇，以字形为主，兼取典籍与金文互证。",
    "zhxd_08": "郑振铎讲述中国民间通俗文学的发展史，自《诗经》时代的歌谣写到清代民歌，涉及变文、诸宫调、散曲、宝卷、弹词、鼓词等，不含小说戏曲。",
    "zhxd_09": "卷上依次考订先秦至现代各时期的音系，卷下论述语音发展的方式与规律，前有讲韵书、韵图、方言和方法的导论。",
    "zhxd_10": "俞平伯据与顾颉刚的通信写成的《红楼梦》研究专著，考订后四十回为高鹗续作，并论原书的风格、年表、地点与八十回后的情节。",
    "zhxd_11": "龙榆生1934年所著的中国韵文通史，上篇述诗歌由《三百篇》至清诗，下篇述词曲由唐五代至清词，重在各体裁的发展流变与音乐的关系，附书目与作者论文。",
    "zhxd_12": "余冠英论汉魏六朝诗歌的文集，收乐府诗序、偏义复词与诗句解释、《西洲曲》《悲愤诗》、曹植、七言诗起源等考论，附三篇选本前言与《孔雀东南飞》疑义。",
    "zhxd_13": "连横撰，台湾第一部通史，仿纪传体，起隋大业元年，迄清光绪二十一年；上册含纪与志，下册含志与列传，附序跋及学术年表。",
    "zhxd_14": "吕思勉所著断代史，1947年开明书店版。叙秦、两汉、三国的政治军事史，并分章考述社会组织、等级、生计、实业、生活、制度、学术、宗教。",
    "zhxd_15": "中国史学史学科的开创之作，1944年初版。分十章，由古代史官、史家、史籍，经历代官修私修诸史、刘知几与章学诚，述至清代史家与近世史学趋势，另有结论。",
    "zhxd_16": "李大钊（字守常）的史学理论著作，1924年初刊。论述历史与历史学的定义、史学的系统及其与哲学、社会学等的关系，另收相关讲义与论文七篇。",
    "zhxd_17": "范文澜主持编写的中国通史，以马克思主义史观叙述远古至清鸦片战争前史事，附学术年表与学术成就述评。",
    "zhxd_18": "钱穆所著中国通史，自上古述至近代，以政治制度、学术思想、社会经济为线索，阐述国史演进与民族文化精神，附学术年表与述评。",
    "zhxd_20": "童书业所撰春秋史，自西周史略述至春秋之终，分十七章，论经济、政制、列国争霸与学术思想之变，附知非简谱、著述目录。",
    "zhxd_19": "翦伯赞所撰通史第一卷（先秦）与第二卷（秦汉史），以唯物史观论述各期社会经济、民族、政权与意识形态，附学术年表。",
    "zhxd_21": "唐长孺的魏晋南北朝史论文集，收十三篇，论孙吴宗部山越、曹魏士家、田制与户调、九品中正、五胡与拓跋国家、府兵、玄学与南北学风及杂胡。",
    "zhxd_22": "傅衣凌的明清社会经济史论文集，收文二十九篇，分封建经济与资本主义萌芽、农业手工业、商业贸易与市镇、财政金融、阶级斗争五卷。",
    "zhxd_23": "吴天墀著西夏通史，叙党项羌的兴起、西夏王国的建立与灭亡，并述其社会性质、经济、制度、宗教文化、风俗与文字，附世系表、州名表、大事年表。",
    "zhxd_24": "蔡元培早年所著的中国伦理学通史，自先秦、汉唐叙至宋明及清初诸家；外附其为中学堂编写的《中学修身教科书》。",
    "zhxd_25": "熊十力的哲学代表作，以体用不二为宗，融会儒佛、会通《周易》，立翕阔成变之说；收文言文本（1932）与语体文删定本（1953）。",
    "zhxd_26": "梁漱溟1921年的演讲集，比较东方、西方、印度三种文化的路向，并就孔子的人生态度与世界文化的前途立论。",
    "zhxd_27": "罗家伦1923至1924年撰成的论著，辨析科学与玄学各自的性质、问题、方法与限度，及两者的关系；并附《海天中关于治哲学回想的一瞥》。",
    "zhxd_28": "徐复观论中国艺术精神的专著，以孔子的乐教和庄子的心斋为两大典型，考察魏晋至明代的画论与山水画，附论书画考辨诸文。",
    "zhxd_29": "洪谦论文集，收其论维也纳学派与逻辑经验主义的论文、译后记、悼文与访谈，涉及石里克、卡尔纳普、艾耶尔、马赫等人。",
    "zhxd_30": "程树德考辑汉、魏、晋、梁、陈、后魏、北齐、后周、隋九朝佚律，逐朝考其律名、刑名、律文、令格及律家，并附历朝律学沿革。",
    "zhxd_31": "王世杰、钱端升合著的比较宪法学专著，分列绪论、个人权利义务、公民团体、国家机关、宪法修改与中国制宪史略六编，附历代宪法文件与参考书目。",
    "zhxd_32": "研究中国古代法律的基本精神与特征，分家族、婚姻、阶级、巫术与宗教、儒法思想诸章论述，并附《中国法律之儒家化》。",
    "zhxd_33": "1925年商务印书馆初版。研究中华民国宪政问题，分析《临时约法》缺点与民初政局，比较内阁制与总统制、联邦制与统一制，并拟宪法草案，附历代宪法文件。",
    "zhxd_34": "王亚南1948年著，以社会经济史的视角考察中国官僚政治的性质、基础、历史演变与现代转型，分十七篇。",
    "zhxd_35": "马寅初1944年撰成的货币学著作，论银本位、金本位与纸本位，内价与外价，外汇平准基金、购买力平价与货币数量说，及战后整理通货的途径。",
    "zhxd_36": "唐庆增著，1936年初版，论先秦上古时期儒、道、墨、法、农各家及政治家、商人的经济思想，附内容比较总表与参考书目。",
    "zhxd_37": "1936年商务印书馆初版。系统叙述清代厘金的起源、清廷税政、全国税制与各省收支，附统计表与厘票式样。",
    "zhxd_38": "陶孟和主持的社会调查部据北平48户手艺工人六个月、12户小学教员一个月的家庭日用账，分析收入、食品、住宅、衣着等生活费，附相关社会研究论文。",
    "zhxd_39": "吴文藻（1901—1985）论文集，收入提倡社会学中国化的主张、对西方社会学与人类学各学派的评介，以及社区研究、社会制度、边政学等方面的论述，附年表与传略。",
    "zhxd_40": "1937年商务印书馆初版。据世界各国人口密度与职业分派分四类国家，论中国属人口多而农民多的第四种，主张发展都市、机械化与工业化、节制人口、公平分配，附相关研究补编。",
    "zhxd2_01": "余嘉锡讲授目录学与古籍校读的两部讲义合刊：《目录学发微》论目录之意义、体制、源流与类例沿革，《古书通例》举例说明汉魏以上古书的著录、体例、编次与附益。",
    "zhxd2_02": "杨树达小学金石论文集，分说字、音韵、方言文法、经子考证序跋、考史金石六卷，附杨树达学术年表与杨逢彬评述。",
    "zhxd2_03": "钱基博著。上编述文、诗、词、曲古文学，下编述新民体、逻辑文、白话文新文学，外一种为《明代文学》。",
    "zhxd2_04": "赵荫棠考述等韵学从六朝悉昙、反切到明清的源流，分酝酿、成立、改革、批评及研究四编，并附有关考证论文。",
    "zhxd2_05": "朱自清的两部古典文学著作合刊：《诗言志辨》考论诗言志、比兴、诗教、正变四个诗论概念的源流，《经典常谈》以浅近文字介绍十三类古代典籍；附学术年表与研究述略。",
    "zhxd2_06": "研究宋元明清话本小说的专著，讲“说话”艺术的起源与演变、话本体制，著录现存话本及话本名目，论《三言》《二拍》等拟话本，兼及思想与艺术。",
    "zhxd2_07": "李长之传记批评两种合册：论司马迁的时代、生平、思想与《史记》风格，论李白的道教生活、从政与痛苦；附学术年表与题解。",
    "zhxd2_08": "孟森讲授明清史的讲义：上册论《明史》体例与开国至南明诸事，下册论清史地位、种族世系、八旗制度，各论自开国叙至咸同平乱，附俄还伊犁始末与年表。",
    "zhxd2_09": "柳诒征著。分史原、史权、史统、史联、史德、史识、史义、史例、史术、史化十章，论中国史学的根本义理与史官、史书、史法的渊源流变。",
    "zhxd2_10": "冯承钧考述汉至明代中国与南海诸国的海上交通：上编分十章述其事迹，下编依史传舆记辑考扶南、真腊、阁婆、三佛齐及南海群岛、马来半岛、印度沿海诸国，并注西文名称。",
    "zhxd2_11": "何炳松据法国史家瑟诺博斯之说编述的史学方法论：上编论史料考订与事实编比，下编论社会史的种类、现状与研究法。",
    "zhxd2_12": "贺昌群考察汉魏间学术思想的流变、魏晋之政与清谈之起，并分述王弼、何晏、郭象等人的玄学与儒道关系；附烽燧、汉唐精神、杜诗等论文。",
    "zhxd2_13": "邓云特（邓拓）著，分析历代灾荒的实况、成因与影响，梳理历代救荒思想，考述历代救荒政策的实施，书末附历代救荒大事年表。",
    "zhxd2_14": "张东荪1934年的认识论专著，论知识的由来、性质、与实在的关系和标准，并提出“认识的多元论”；书末附《多元认识论重述》。",
    "zhxd2_15": "王星拱的两部科学论著合刊：《科学方法论》十三章论观察、试验、归纳、假定、分类等科学方法，《科学概论》八章论联续与无限、时空、物质、能力、生物进化及科学与哲学、美术、伦理的关系。",
    "zhxd2_16": "胡适著，北京大学丛书之一，卷上。以现代哲学史方法讲述先秦诸子，自导言、哲学发生的时代至老、孔、墨、庄、荀、韩诸家及古代哲学的中绝。",
    "zhxd2_17": "金岳霖以知识为对象建立的知识论体系，上册自导言起论出发方式、所与、认识、思想、归纳原则等八章，下册论自然、时空、因果、度量、事实、语言、命题、真假，附年表与导读。",
    "zhxd2_18": "太虚著。汇编概论、唯识教释、唯识理论、唯识答辩、旁通疏释、应用理论各类讲录与论文，系统阐述法相唯识学。",
    "zhxd2_19": "汪子嵩、王太庆编。收陈康研究柏拉图、亚里士多德及哲学问题的论文，以分析原著、发生法解读希腊哲学见长，另有传略与讲课记录。",
    "zhxd2_20": "齐良骥遗著。依《纯粹理性批判》，分感性、知性两编七章，阐述康德知识学中的空间时间、范畴、先验演绎、范型与先验原则。",
    "zhxd2_21": "殷海光著。论列中国近百余年社会文化对西方文化冲击的反应，分析文化概念、传统结构与激变，评述保守、自由、西化、中体西用诸主张，并申论现代化、民主自由、道德重建与知识分子的责任。",
    "zhxd2_22": "全书二十章，依次论道教的起源、形成与教义方术、修养规律，道佛关系，历代流变、经典编纂、教派与宫观，另附潘显一、申喜萍的导读。",
    "zhxd2_23": "孙雄编著。分监狱学与监狱、行刑制度、感化教育、出狱人保护事业、监狱构造、万国监狱会议六编，介绍监狱学理与各国及我国狱制。",
    "zhxd2_24": "陈顾远著。分总论、各论、后论三编十二章，概述中国法系的特征、典籍、各项法规制度及礼刑合一、今古相通。",
    "zhxd2_25": "邓初民著。以阶级矛盾为基本内容，分绪论、阶级论、国家论、政府论、政党论、革命论六编，建立马克思主义政治学体系；附《民主政治的新趋势》。",
    "zhxd2_26": "何廉、李锐合著的财政学教科书。分绪论及支出、收入、租税、公债、财务行政与立法五编，结合欧美制度与民国财政实际论述。",
    "zhxd2_27": "方显廷著。据南开大学经济学院调查，叙述中国棉纺织业的历史与分布、棉花产销、制造销售、劳工、组织、手工棉织及进出口贸易，并附参考书目与文契附录。",
    "zhxd2_28": "万国鼎著。叙述上古至元代的中国田制与田赋：采地与井田论、土地私有、均产运动、均田制、两税法、王安石新法及宋元官田民田，正文外附有小注。",
    "zhxd2_29": "陈达著。以闽南、粤东的华侨社区与非华侨社区及南洋华侨社区的比较调查，分两编九章，考察移民对家乡生计、衣食住、家庭婚姻、教育、卫生、信仰的影响。",
    "zhxd2_30": "林惠祥著。分人类学总论、文化人类学略史、原始物质文化、社会组织、宗教、艺术、语言文字七篇，概述文化人类学的学派与原始文化。",
    "zhxd3_01": "鲁迅讲授中国小说史的讲义：自神话传说至清末谴责小说凡二十八篇，附《中国小说的历史的变迁》六讲；外一种《汉文学史纲要》十篇，述自文字至司马迁的汉文学。",
    "zhxd3_02": "赵元任据实地调查记录的吴语方言研究：分析吴语声母、韵母、声调，比较各地词汇与语助词；书前有调查说明与英文引言，附苏州话故事、语言自传和年表。",
    "zhxd3_03": "闻一多的古典文献考释论集：《周易》《诗经》《尔雅》《庄子》《楚辞》诸篇的校释，及甲骨金文考释与杂识，书末附学术年表。",
    "zhxd3_04": "钱钟书论诗谈艺的札记体著作，评说历代诗人诗作，辨析诗分唐宋、神韵、性灵等诗学问题，并汇通中西文论，各则附有补订。",
    "zhxd3_05": "林庚论唐诗的文集，分唐诗高潮、唐诗远音、谈诗稿三部分，论盛唐气象、唐诗的语言与格律及李白等诗人，并赏析《诗经》至宋词的名篇。",
    "zhxd3_06": "王瑶论汉末至南北朝文学的专题论文集，从政治社会、玄学清谈、药酒隐逸、拟古与作伪，论到建安七子、潘陆、东晋诗、齐梁诗与徐庾骈体。",
    "zhxd3_07": "梁启超在清华学校讲授的清代学术史讲义：自明清之际的反动与先驱说起，依次论清初诸儒、经学、史学、科学，并总评清代学者整理旧学的成绩。",
    "zhxd3_08": "陈垣抗战期间所作，就胡三省《资治通鉴注》中寄寓的身世之感与民族气节，分本朝、书法、校勘、解释、避讳等二十篇表而出之。",
    "zhxd3_09": "陈寅恪的两部隋唐史专著合刊：《隋唐制度渊源略论稿》考礼仪、职官、刑律、音乐、兵制、财政诸制之来源，《唐代政治史述论稿》论统治阶级氏族、政治革命与党派、外族盛衰与内政。",
    "zhxd3_10": "郭沫若运用唯物史观研究中国古代社会的专著：由《周易》《诗》《书》、卜辞与周代彝铭考察殷周以来社会形态的演进，并附追论及补遗。",
    "zhxd3_11": "顾颉刚古史考辨论著合集：上册有论古史书信、《古史辨》第一册自序、战国秦汉间的造伪与辨伪及《三皇考》，下册有《五德终始说下的政治和历史》《昆仑传说和羌戎文化》等。",
    "zhxd3_12": "李济总结殷墟（安阳）考古的专著：述甲骨文的发现与研究、历次田野发掘与王陵，并论殷商的建筑、经济、装饰艺术、祭祀与体质人类学。",
    "zhxd3_13": "罗尔纲研究清代绿营兵制的专著，分绿营历史、绿营兵制、绿营兵政三卷，考述绿营的建立、制度源流、编制、调遣、铨选、俸饷、军器与马政。",
    "zhxd3_14": "杨联陞论文集：收《东汉的豪族》及论女主、年号、作息时间、商人、税制、报的观念、围棋数法、汉语语词与道教佛教等文章，并附书评、书札与年表。",
    "zhxd3_15": "蒙文通关于佛学与道教的论文、道书校理叙录与书札结集，另附整理后记、学行简谱与论著要目。",
    "zhxd3_16": "冯友兰的中国哲学史：上册论子学时代，自孔子至秦汉之际诸子；下册论经学时代，自董仲舒至清末今文经学；附原儒墨等论文与审查报告。",
    "zhxd3_17": "宗白华美学与艺术论文及小诗合集：上编《艺境》收美学、艺术、文学论文，下编《流云》收小诗；附编者附记、学术年表及章启群的研究文章。",
    "zhxd3_18": "朱光潜所著西方美学通史：自古希腊罗马、中世纪、文艺复兴、启蒙运动，至德国古典美学、俄国批评家、克罗齐，评述各时期美学思想及其社会历史背景，末章作历史小结。",
    "zhxd3_19": "贺麟论文集：收《近代唯心论简释》《时空与超时空》《知行合一新论》《宋儒的思想方法》等十五篇，附作者自述、他人评论与学术年表。",
    "zhxd3_20": "郑昕解说康德哲学：一论康德对玄学的批评，二论康德的知识论（时空、范畴、知识的基本原则），附论真理与实在。",
    "zhxd3_21": "沈家本考订历代刑制的著作：上册为刑制总考、刑法分考及历代刑官考、赦考、狱考、刑具考等专考，下册为律目考、律令、汉律摭遗、明律目笺与明大诰峻令考。",
    "zhxd3_22": "刘朗泉所著商事法教科书，分绪论与七编，依民国商事立法，论商人、商业组织、商品、商事权义的发生与担保、有关商事之契约及破产与和解。",
    "zhxd3_23": "李剑农所著近代中国政治史，起自鸦片战争，经洪杨革命、维新运动、辛亥革命，至北洋军阀末路与国民党改组、北伐，叙述近百年的政治变迁。",
    "zhxd3_24": "萧公权所著中国政治思想史，自先秦至清末民初分编评述各家政治思想，书末附参考资料绪论、引用书目与学术年表。",
    "zhxd3_25": "巫宝三主持编制的一九三三年中国国民所得估计，含总论、各业所得估计、消费与投资估计及附录，另收《国民所得概论》。",
    "zhxd3_26": "严中平据史料论述鸦片战争前后至一九三七年中国棉纺织业的演变，涉及手工织业解体、近代纱厂兴起与资本积累，附统计资料。",
    "zhxd3_27": "孙本文综述民国时期中国社会学的起源、发展与各流派的专著，分上下二编评述各领域研究的代表著作，附重要文献分类简表与各大学社会学教授名录。",
    "zhxd3_28": "费孝通的三部社会学论著合编：《乡土中国》以乡土社会为类型阐述中国基层社会的特质，《生育制度》论生育与亲属制度，《乡土重建》论乡土社会的变迁与重建。",
    "zhxd3_29": "滕固的三部中国美术史论著合编：《中国美术小史》勾勒美术发展四期，《唐宋绘画史》论唐宋绘画，《唐宋画论》考察唐宋时期的绘画理论，书末附年表与研究文章。",
    "zhxd4_01": "胡适关于中国旧小说的考证文字结集：水浒传、西游记、蒲松龄与醒世姻缘传、红楼梦及其他章回小说的考证、序跋与年谱，另收两篇《中国的小说》。",
    "zhxd4_02": "黄侃讲授《文心雕龙》的札记：依原书篇次逐篇疏解，训释词义、考订源流，广引群籍相参证，另附骆鸿凯《物色》篇札记。",
    "zhxd4_03": "卢前研究散曲、戏曲与词曲的三部著作合编：《散曲史》《中国戏剧概论》《词曲研究》，各按源流、作家与作品论述，附学术年表与研究文章。",
    "zhxd4_04": "顾颉刚关于民间文学与民俗的论文选编，分孟姜女故事研究、吴歌研究、妙峰山与东岳庙研究三编，附学术年表与研究述评。",
    "zhxd4_05": "据敦煌汉藏对音写本与《开蒙要训》注音，拟测唐五代西北方音的声母、韵母、声调系统，并与现代西北方音比较的音韵学专著。",
    "zhxd4_06": "系统叙述中国目录学的起源、分类、体质、校雠、史志与宗教、专科、特种目录的发展，是目录学史的开创性著作。",
    "zhxd4_07": "向宗鲁讲授校雠学的遗稿，分正名、原始、宗郑、明颜、申陆、择本诸篇论校勘之学；附《周易疏》校后记、《月令》章句疏证叙录及学术年表。",
    "zhxd4_08": "吕叔湘的汉语语法著作：上卷论词句，下卷以范畴和关系为纲，由数量、指称、方所、时间到假设、推论、擒纵，说明表达方式；附词语索引、学术年表。",
    "zhxd4_09": "郑天挺的清史论文集，收清代满族社会与制度、东北地方行政、史料与档案、地望对音及序跋等文章，附学术年表、介绍文章与后记。",
    "zhxd4_10": "陈登原所著中国文化通史：卷首叙意论文化史之义例，分上古、中古、近古、近世四卷，叙述制度、学术、社会与文物的演变。",
    "zhxd4_11": "雷海宗论中国历史上兵与家族、元首、文官的关系和“无兵的文化”，提出中国文化“两周”说，并附相关论文与学术年表。",
    "zhxd4_12": "梁启超关于佛教史与佛学的论文集：佛法兴衰、佛教输入、教理源流、翻译文学、佛典目录及经论考辨，附学术年表与序说。",
    "zhxd4_13": "朱谦之研究景教的专著，考述景教的产生、东渐、在中国的流行与衰亡，及景教碑与景教文献；附景教碑颂并序、参考书要目、著述目录与学术年表。",
    "zhxd4_14": "蒋孔阳论述德国古典美学的专著，依次讨论其产生与形成，康德、费希特与谢林、歌德与席勒、黑格尔的美学思想，以及对德国古典美学的批判。",
    "zhxd4_15": "赵紫宸1948年的神学讲演四篇：创世论、成身论、救赎论、道德论，论述其基督教神学思想；附学术年表与唐晓峰的导读文章。",
    "zhxd4_16": "居正的法学论文集，收《法律哲学导论》《司法党化问题》《为什么要重建中国法系》《宪法上之权与能》四篇，论法律哲学、司法与党义、中国法系及权能区分。",
    "zhxd4_17": "汪楫宝记述民国司法制度的专著：分组织、法典、法权、法官、律师、民刑事务、监狱、行政诉讼、公务员惩戒等章叙其沿革，附民国司法大事年表。",
    "zhxd4_18": "周鲠生的国际法教科书：先论国际法之性质、历史与渊源，再依国家、领土、国际交涉、交涉机关、争议解决、战争六编，系统陈述国际法的基本原则。",
    "zhxd4_19": "周枏的罗马法专著，分总论、人法、物权法、继承法、债法、诉讼法六编，叙述罗马法的历史、制度与原理，附十二表法、罗马王帝年表等。",
    "zhxd4_20": "吴恩裕研究马克思政治思想的专著：论方法与方法论、反玄学的论证、唯物史观、革命理论、对康德及边沁的批评，以及道德与人性论。",
    "zhxd4_21": "龚钺分国摘述 1930 年代欧洲、美洲及奥地利等四十余国宪法的政体、国王或总统、内阁、国会与修宪程序，附新旧译名对照表。",
    "zhxd4_22": "吴承明论经济史学的历史观与方法论：上篇梳理中西历史观的演变，下篇讨论实证主义、经济学与社会学理论、计量分析、区域与比较研究等方法。",
    "zhxd4_23": "陈岱孙考察从古典政治经济学到马克思的价值、剩余价值、社会总资本再生产与流通、经济危机四大学说的发展脉络。",
    "zhxd4_24": "冀朝鼎以治水与水利工程的兴衰为线索，考察中国历史上“基本经济区”的形成与转移，论述黄河、长江流域在各朝代经济与政治上的地位。",
    "zhxd4_25": "陶行知的教育文集：上篇收《中国教育改造》各篇，下篇补编相关教育文章，并附学术年表与思想述评。",
    "zhxd4_26": "晏阳初论平民教育与乡村建设的文选，收其1920年代至1950年代各期演讲、报告与论文，附学术年表及思想人格述评。",
    "zhxd4_27": "郭秉文以英文写成的中国教育史专著，自上古至民国初年，叙述历代教育制度、考试选举与学校体系的演变，及近代教育改革。",
    "zhxd5_01": "梁漱溟阐述乡村建设运动的理论：分析中国旧社会构造及其崩溃，主张从乡村组织入手，重建新的社会构造，并论政治与经济建设之路。",
    "zhxd5_02": "陈顾远以纵断为史之法，分婚姻范围、人数、方法、成立、效力、消灭六章，考述中国历代婚姻制度、礼俗与法制的源流变迁。",
    "zhxd5_03": "金岳霖的哲学著作：以道、式、能为基本概念，由可能、现实、个体、共相、时空、变动、几与数，推论宇宙的结构，最终归于无极而太极。",
    "zhxd5_04": "吴雷川论述耶稣生平与训言、基督教的历史价值及其与中国的关系，检讨中国学术思想与政治社会，主张以基督教更新中国文化与民族。",
    "zhxd5_05": "张雪门两部幼稚教育著作合刊：《幼稚园教材研究》论教材的目的、标准与手工、言语、文学、游戏音乐、算术诸类教材，《幼稚教育新论》论我国幼稚教育的派别、历史、课程与教师。",
    "zhxd5_06": "程千帆两种论著合刊：《唐代进士行卷与文学》考察行卷风尚与唐代诗歌、古文、传奇的关系，《古诗考索》汇集论述古典诗歌的考订、解说与批评文章。",
    "zhxd5_07": "论南北朝时期南方与北方在地理、社会、学术思想和文化传统上的差异，及其对南朝文学、北朝文学各自发展、特点与得失的影响；附作者学术年表及研究评述。",
    "zhxd5_08": "清末法学家沈家本的文集，分奏议、论、说、考释学断、笺补书答问、序、跋及书后八卷，收其修订法律、考订律例、讨论刑名与法学的文章；附学术年表及研究文章。",
    "zhxd5_09": "梁启超讲述先秦政治思想的专著，分序论、前论、本论：前论述天道、民本、封建、法律、经济诸观念，本论逐家论儒、道、墨、法等家思想及统一、教育、生计、民权诸问题。",
    "zhxd5_10": "舒新城两部近代教育史合刊：《近代中国留学史》叙述六十年间留学的缘起、演变与得失，《近代中国教育思想史》依思潮分章论述教育思想的变迁。",
    "zhxd5_11": "陈东原所著中国妇女生活通史：自周代以前至近代，依时代分章，叙述各朝妇女的婚姻、教育、贞节、缠足、妓业等生活状况与有关观念的变迁。",
    "zhxd5_12": "岑仲勉所著隋唐史，分隋史、唐史两部，依专题逐节考述两朝的政治、制度、边疆民族、中外交通、经济、宗教与学术文艺。",
    "zhxd5_13": "许地山的道教史著作：从“道”的意义、老子与先秦两汉各家道家说起，讲到神仙信仰与巫觋杂术；附录论道家思想与道教，并附年表与研究文章。",
    "zhxd5_14": "徐宗泽据《圣教杂志》所载论文汇编，叙述天主教自唐景教、元代聂斯脱利教至明清近代来华传教的历史，附中国圣教掌故拾零。",
    "zhxd5_15": "朱希祖讲论中国史学的起源与派别之作，另收史籍考订、姓氏源流与学术论文数十篇，附朱希祖学术年表及周文玖的导读。",
    "zhxd5_16": "陈焕章依西方理财学（经济学）体系，系统阐述孔子及孔门的经济思想与制度，原为哥伦比亚大学博士论文，韩华译为中文。",
    "zhxd5_17": "王亚南以政治经济学原理考察中国经济，依次分析商品、货币、资本、利息利润、工资、地租、经济恐慌诸形态在中国的特殊表现，附七篇专论。",
    "zhxd5_18": "刘大钧据 1931、1933 年两次上海工业调查，论述上海工业的沿革、发展、特点与劳工，并分析工业化的经济与社会影响，附大量统计。",
    "zhxd5_19": "杨鸿烈论述中国法系对朝鲜、日本、琉球、安南法律制度的影响，依各国历史时期梳理其摹仿中国律令的过程，并附年表、世系表、比较表与参考书目。",
    "zhxd5_20": "林耀华以家乡福建两个家族三十年的兴衰为线索，用小说体裁叙述农村、乡镇的家族、经济、教育与地方政治，是中国家族制度社会学研究的经典之作。",
    "zhxd5_21": "李方桂据1968年在台北的讲演整理而成，依中古音系推拟上古声母、介音、元音、韵尾与四声，并逐一讨论二十二个上古韵部，提出一套完整的上古音构拟系统。",
    "zhxd5_22": "齐佩瑢讲述训诂学的概论性著作：说明训诂学的性质、起因、效用与工具，讨论语义与语音、字义的种类，介绍音训、义训的方法与术语，并述训诂学的源流与演变。",
    "zhxd5_23": "刘毓盘讲述历代词的源流演变：自词的起源、隋唐五代、宋、辽金、元、明至清中叶，逐代论列词人词派，附《词略》《花庵绝妙词选笔记》。",
    "zhxd5_24": "陈寅恪以诗证史、以史证诗，笺释元稹、白居易的《长恨歌》《琵琶引》《连昌宫词》、艳诗及悼亡诗、《新乐府》《古题乐府》，并附论白居易的家世、思想与元和体诗。",
    "zhxd5_25": "郑骞论词、曲的文集上册，收词曲特质、词人词作、散曲与杂剧的考订、版本与序跋书评等文章。",
    "zhxd5_26": "贺麟抗战时期及战后所作文化、哲学、道德、宗教与教育论文的结集，阐发儒家思想的新开展，附学术年表与简评。",
    "zhxd5_27": "王成组所著中国地理学史，分五篇评述先秦至明代的地理著作、地志、地图、游记和地理专著，附学术年表。",
    "zhxd6_01": "陈友松研究民国教育财政的博士论文（方辉盛等译）：以统计事实分析中国教育经费的来源、支出与负担能力，并以湖北省为例讨论教育财政重建中的问题。",
    "zhxd6_02": "晚清佛教居士杨文会（仁山）的文集：卷一至卷八依次收佛学短论与演说、书目表、经论叙跋、评论问答及致国内外僧俗与日本学者的书信；附年表与陈继东所撰导论。",
    "zhxd6_03": "瞿同祖据周代文献考察中国封建社会：从封建的形成、分封与土地制度，到宗法、阶级、政治，以及封建制度的崩溃。",
    "zhxd6_04": "叶德均研究宋元明讲唱文学的专著：上篇论讲唱文学的一般情形，分乐曲系与诗赞系，考述诸宫调、陶真、词话、弹词、鼓词等；下篇收相关考订与资料汇录，附著述编年与评述。",
    "zhxd6_05": "孙晓楼论民国时期法律教育的专著：讨论法律教育的目的、基本科目与研究方法，比较大陆与英美法律教育，并论研究院、夜校、设备与课程编制等，附法规及学术年表、评传。",
    "zhxd6_06": "王治心讲述中国宗教思想的发展历程：从上古图腾、巫觋与三代宗教，历经秦汉、魏晋南北朝佛道盛行，唐宋元景教、回教与也里可温教传入，至明清及近代基督教、太平天国与宗教思想新趋势，并附校订者长文。",
    "zhxd6_07": "潘光旦的两部优生学与社会学研究合刊：以家系考察中国伶人的地理、血缘与阶级分布，并编制明清两代嘉兴望族的血系图表。",
    "zhxd6_08": "孙冶方遗稿六篇的合集：1961年《社会主义经济论》初稿的讨论意见、生产与流通过程讲稿、争论文字、狱中提纲、1978年报告及导言大纲。",
    "zhxd6_09": "张荫麟据中学本国史教科书之约撰写的通史，自上古黎明期写至东汉的中兴与衰亡，附教科书编纂文献、史学论文及年表。",
    "zhxd6_10": "吕思勉概述宋明理学的著作：自哲学与理学之原、源流派别，历叙周敦颐、邵雍、张载、二程、朱熹、陆九渊、浙学、阳明学及明代诸儒，附学术年表与导读。",
    "zhxd6_11": "齐如山论京剧与国剧的文集：说戏、观剧与编剧，国剧的来源与特点，脚色、出场下场、动作、脸谱与戏词考，戏台志，轶事掌故及梅兰芳、易俗社等人物剧社文字，附年表与研究文章。",
    "zhxd6_12": "李安宅据在甘肃拉卜楞寺等地的实地调查写成的藏传佛教研究：自本教、宁玛、萨迦、噶举诸派叙至格鲁派，并详述拉卜楞寺的组织、神佛、课程、法会与当地民众。",
    "zhxd6_13": "游国恩所著两部文学史讲义合刊：《先秦文学》叙述上古至秦的文学，《中国文学史讲义》自周至南朝宋依时代分篇章述论，另附《左传》讲稿与学术年表。",
    "zhxd6_14": "马茂元的古典文学论文结集：论《九歌》《离骚》《古诗十九首》及《文心雕龙·通变》，考唐代诗人事迹，评杜甫、李商隐与明清诗文理论，书末附学术年表与研究文章。",
    "zhxd6_15": "刘大杰所著中国文学通史，分上下卷三十章，自殷商巫术文学写至清代小说，叙述各时代文学思潮、社会背景及代表作家作品；书末附《刘大杰生平简述》。",
    "zhxd6_16": "邓广铭所著岳飞传记，依时序叙述岳飞的出身、抗金战事、与赵构秦桧的关系及其冤狱，附有关“拐子马”等问题的考释、后记与学术年表。",
    "zhxd6_17": "杨开道研究乡约的专著，叙述中国农村组织的沿革、乡约的起源，考证并分析吕氏乡约及其增损，续论明清乡约的演进、乡约与保甲的合用及乡约的宣讲与实施。",
    "zhxd6_18": "徐中舒论文集，收《耒耜考》《殷人服象及象之南迁》《古代狩猎图象考》《古代灌溉工程原起考》《巴蜀文化初论》等十八篇考论古器物与古代制度的文章，附年表与研究文章。",
    "zhxd6_19": "罗根泽所著中国文学批评通史，分周秦、两汉、魏晋六朝、隋唐、晚唐五代、两宋六篇，逐章论述各时代文学批评的理论、人物与材料。",
    "zhxd6_20": "陶希圣的社会史论著两种：《中国社会之史的分析》论士大夫身分、官僚与军队、民族意识、宗法等；《婚姻与家族》述宗法以来中国家族与婚姻制度的演变。",
    "zhxd6_21": "介绍西方变态心理学各主要学派的专著：述催眠暗示的巴黎派、南锡派、新南锡派，以及耶勒、弗洛伊德、荣格、阿德勒、普林斯诸家的学说。",
    "zhxd6_22": "方授楚著，系统考述墨子生平、《墨子》书、墨学学说与传授、后期墨家与《墨经》及墨学衰微复活，下卷辨墨子姓氏国籍诸说。",
    "zhxd6_23": "黄文弼西域考察与研究的论文选集，黄烈编：四编依次为考古调查记、西域地理与交通、吐鲁番与高昌史迹、龟兹楼兰等专题考证，附学术年表与导读。",
    "zhxd6_24": "张星烺著，叙述欧洲文化自明末输入中国的经过：东传之媒介、有形的物质文明、无形的思想文明三章，附马哥孛罗、泉州等相关论文。",
    "zhxd6_25": "蒋维乔所著中国佛教通史：依日本境野哲《支那佛教史纲》增补，自佛教东传、经典翻译、南北朝诸宗，讲到隋唐宗派、宋以后以至近世佛教。",
    "zhxd6_26": "吴晗的明史论文集：收《胡惟庸党案考》《明成祖生母考》《朱元璋的统治术》等专论，及元明军兵、学校、钞法、匠户、社会生活诸题，附吴晗学术年表与学术贡献文。",
    "zhxd6_27": "钱穆论两汉经学今古文之争的文集：收《刘向歆父子年谱》《两汉博士家法考》《孔子与春秋》《周官著作时代考》四篇，附钱穆先生学术年表。",
    "zhxd6_28": "欧阳竟无论学文字汇编：内学部分为佛典叙、读与释及杂著书札，外学部分为儒学叙、书札与《中庸》传，另附杂著、学术年表与研究文章。",
    "zhxd6_29": "丁山考论中国上古神话与民族源流的文集：由三代都邑、先公先王、宗法，到禹、鲧、共工、社神、风神、昆仑、九州诸神话，并探究其与印度、西域文化的关系。",
    "zhxd6_30": "裴文中旧石器时代考古论著合集：《旧石器时代之艺术》《中国的旧石器时代文化》《周口店山顶洞之文化》《中国的旧石器时代（附中石器时代）》，附学术年表与评述文章。",
    "zhxd6_31": "陈启修的财政学教科书：论财政之意义与财政学史，分财务行政秩序、公共经费、公共收入、收支适合（公债）、地方财政五编，附会计法、审计法及统计表。",
    "zhxd6_32": "汤用彤的中国佛教史名著：上编叙汉代佛教之传入与流布，下编述魏晋南北朝佛教的玄学化、义学诸宗、南北统之分与涅槃、成实、三论、禅律净土等学说。",
    "zhxd6_33": "杨树达研读《汉书》的札记：依《汉书》篇次摘录原文，汇辑颜师古、王先谦等旧注，并以“树达按”校订文字、考释史事。",
    "zhxd6_34": "张岱年以哲学问题为纲叙述中国哲学的发展：分宇宙论（本根论、大化论）、人生论（天人关系、人性、人生理想、人生问题）与致知论（知论、方法论）三部。",
    "zhxd6_35": "向达的敦煌学与中外交通史论文集：论唐代长安的西域文明、唐代刊书与南诏诸书、敦煌卷子与俗文学、两关与莫高窟、摄山石刻，以及明清之际中西文化交流等专题研究。",
    "zhxd6_36": "钱穆考辨先秦诸子生卒行事与战国史事的专著，凡一百六十三篇，分四卷；另有通表、附表，并收新版识语、自序与跋。",
    "zhxd6_37": "梁思永考古论文集：收西阴村、昂昂溪、后冈、热河等史前遗址的发掘与研究报告，及《小屯、龙山与仰韶》《龙山文化》等论文，附学术年表。",
    "zhxd6_38": "顾颉刚、史念海合著，按朝代叙述自夏商周至民国的疆域变迁与地方行政区划制度，书末附两位作者的学术年表。",
    "nbls_1": "那不勒斯四部曲第一部，讲述莱农与莉拉在那不勒斯贫穷街区从童年到青春期的友谊与成长，以莱农回忆莉拉失踪起笔。",
    "nbls_2": "那不勒斯四部曲第二部，写莱农与莉拉的青年时代：莉拉婚后的变故，莱农求学、订婚与出版小说，以及两人命运的分化。",
    "nbls_3": "那不勒斯四部曲第三部：莱农与莉拉步入中年，在七十年代的政治风潮、婚姻与写作之间各自走向离开与留下。",
    "nbls_4": "那不勒斯四部曲第四部，写莱农与莉拉的壮年与晚年：回到那不勒斯、各自的婚姻与孩子，以及莉拉的女儿失踪后友谊的终局。",
    "sxs_zhou": "姜若木编著的通俗周朝史读物，按章叙述从周人兴起、武王灭商，经西周、春秋、战国，至东周灭亡的历史，附春秋战国文化思想、生产力革新与周朝帝王时间表。",
    "sxs_qin": "通俗历史读物，分十三章叙述秦国从先祖兴起、秦穆公称霸、商鞅变法、纵横捭阖、吕不韦与嬴政，到统一六国、建立大一统帝国及其崩溃的历程。",
    "sxs_han": "通俗历史读物，分楚汉争霸、汉朝建立、吕后专权、文景之治、西汉盛衰、东汉兴亡六章叙述两汉史事，附汉代文化成就与历代皇帝年表。",
    "sxs_sanguo": "通俗历史读物。依次讲述东汉末年外戚宦官之争、黄巾起义、群雄割据，曹魏、蜀汉、东吴三国的兴衰，至西晋统一，附三国经济、文学、音乐与帝王年表。",
    "sxs_jin": "通俗历史读物，按章节叙述西晋、东晋历史：从司马氏代魏建晋、统一全国、八王之乱，到晋室南迁、北伐、淝水之战、门阀政治及刘裕灭晋；附晋代文学艺术人物与帝王年表。",
    "sxs_nanbeichao": "通俗历史读物，按朝代分南朝（宋、齐、梁、陈）、北朝（北魏、东魏、北齐、西魏、北周）叙述南北朝史事，并有思想宗教、文学艺术、科技成就等附录及帝王年表。",
    "sxs_tang": "通俗历史读物，按事件与人物分二十二章，讲述唐朝从李渊称帝建唐到朱全忠灭唐建梁的历史，另有诗文、佛教、艺术三篇附录及唐朝皇帝年表。",
    "sxs_song": "通俗历史读物，按章叙述北宋、南宋的建国、变法、战和与灭亡，附词文化、科技建筑专题及帝王年号年表。",
    "sxs_yuan": "通俗历史读物，按时序讲述元朝兴亡：成吉思汗统一蒙古、蒙古帝国扩张，忽必烈建元灭宋，中后期诸帝，至元顺帝北逃、北元灭亡；附元代中外关系、文化、科技与帝王年表。",
    "sxs_ming": "通俗历史读物，分六章讲述明朝自红巾军起义、朱元璋立国，至靖难之役、土木堡之变、万历中兴、魏忠贤专权，直到崇祯帝煤山自缢的历史，附文学、科技、思想艺术成就及帝王年表。",
    "sxs_qing": "通俗历史读物，以人物和事件为线索，从努尔哈赤奠基大清写到宣统帝退位，共二十二章，多数章末附点评。",
    "sjdp_zhongguo": "收中国古代至当代短篇小说41篇，涉及35位作家及宋元话本，上起志怪、唐传奇，下至新时期小说，每篇附作家作品简介，古代作品另有注释。",
    "sjdp_riben": "收日本近代二十九位作家的短篇小说三十九篇，自森鸥外、幸田露伴至大江健三郎、金井美惠子，另有总序与编选者序。",
    "sjdp_yindu": "收印度自古代《五卷书》《本生经》故事至当代作家的短篇小说三十七篇，作者二十九位，含泰戈尔、普列姆昌德等。",
    "sjdp_alabo": "收阿拉伯十六国六十余位作家的短篇小说八十二篇（译文），自中古至当代；附总序、编选者序及作家小传。",
    "sjdp_eluosi": "收十三位俄罗斯作家（卡拉姆辛至蒲宁）的短篇小说二十一篇，每篇后附作家作品简介；本册为上册。",
    "sjdp_dongou": "收波兰、捷克、匈牙利、罗马尼亚、保加利亚、前南斯拉夫、阿尔巴尼亚七国四十四位作家的短篇小说五十篇，自十九世纪中叶至当代，均为译文。",
    "sjdp_deyu": "德语国家（德国、奥地利、瑞士）短篇小说选，收歌德至汉特克共42位作家的45篇作品（18世纪末至20世纪80年代），每篇附作家作品简介。",
    "sjdp_faguo": "法国短篇小说选（上册）：收16世纪纳瓦尔至19世纪莫泊桑十七位作家的三十五篇译文，附柳鸣九总序与编选者序，并有作者小传及作品简介。",
    "sjdp_yidali": "收意大利十四世纪至二十世纪八十年代四十余位作家的短篇小说五十余篇，按作家出生年代编排，各附作者小传。",
    "sjdp_xibanya": "收西班牙十六世纪至当代短篇小说二十八篇，作者十九位，自《小癞子》至塞拉、马图特等；各篇附作家作品简介。",
    "sjdp_yingguo": "英国短篇小说译文选集（上下册合并），收乔叟至安吉拉·卡特五十余位作家七十二篇，年代自十四世纪至当代，附总序、编选者序及作家介绍。",
    "sjdp_meijia": "美国、加拿大短篇小说译文选集（上下册合并），收美国与加拿大作家共七十四篇，自欧文至欧茨、门罗、阿特伍德等，附总序、编选者序及作家小传。",
    "sjdp_lamei": "收拉丁美洲四十五位作家的五十四篇短篇小说（译文），自十九世纪埃切维里亚至当代马尔克斯、富恩特斯、略萨，附编选者序。",
    "sjdp_aoxin": "收澳大利亚、新西兰五十八位作家的短篇小说六十五篇（译文），年代自十九世纪后期至二十世纪九十年代，各附作者小传。",
    "zgzx_xianqin": "选收先秦思想家的哲学原著选篇：从《诗经》《左传》的无神论萌芽到孔、墨、老、庄、孟、荀、韩非，每家有编者说明，篇后附注释与语译。",
    "zgzx_lianghan": "选收两汉至隋唐的哲学论著：董仲舒、司马迁、王充，魏晋何晏、王弼、嵇康、范缜，唐玄奘、慧能、韩愈、柳宗元、刘禹锡等，各家有说明，篇后附注释。",
    "zgzx_songyuanming": "收李觏、邵雍至王艮、李贽十七位宋元明思想家的代表著作选篇，每家有编者简介，选篇之后附有注释。",
    "zgzx_qing": "选收清代至近代的哲学论著：陈确、黄宗羲、王夫之、戴震、魏源、洪秀全，及康有为、谭嗣同、严复、章炳麟、孙中山、朱执信，各家有说明，篇后附注释。",
    "zglw_1": "郭绍虞主编、王文生副主编的高等学校文科教材，选先秦至南北朝的文学理论篇章，每篇有注释与说明，并附相关论述。",
    "zglw_2": "郭绍虞主编《中国历代文论选》第二册，选录隋唐五代、宋、金、元的文论篇章，每篇附题解（说明）与注释，各篇后另附相关文献。",
    "zglw_3": "郭绍虞主编《中国历代文论选》第三册，收明、清两代文论六十六组，每组主选文有题解与注释，后附相关文章。",
    "zglw_4": "郭绍虞主编《中国历代文论选》第四册，收龚自珍至陈独秀等近代文论四十三组，原文之外有注释与说明，各组后附相关文章。",
    "zgxd_hushi": "收胡适诗歌、小说、剧本、散文、文论五辑五十余篇，附他人评论、易竹贤评传文章及年表，书前有石原皋序。",
    "zgxd_bingxin": "收冰心的小说十二篇、诗歌十一题、散文十一篇，书前有作者自序，附茅盾《冰心论》、卓如《漫谈冰心的创作》和年表。",
    "zgxd_wangtongzhao": "收王统照小说十六篇、散文十四题，附《我读小说与写小说的经过》、他人评论及年表，书前有王立诚序。",
    "zgxd_yupingbo": "人民文学出版社、香港三联书店合编的“中国现代作家选集”之一，辑俞平伯新诗、旧体诗词、小说散文与文论，附评论、回忆和年表。",
    "zgxd_zhuziqing": "人民文学出版社“中国现代作家选集”之一，收朱自清新诗、散文、旧体诗词，附序、研究文章与生平著作编年简表。",
    "zgxd_yeshengtao": "叶圣陶散文二十七篇、童话七篇、小说十三篇，卷首有作者自序；附叶至善《编后絮语》、朱自清《叶圣陶的短篇小说》、曾华鹏范伯群《叶圣陶作品评析》及年表。",
    "zgxd_luyin": "收庐隐的短篇小说八篇、散文小品若干，附茅盾、李唯建等人的评论回忆、肖凤的评传和年表，书前有陆晶清序。",
    "zgxd_zhuxiang": "“中国现代作家选集”之一，收新月派诗人朱湘的诗歌、散文诗与散文，附罗念生序，沈从文、苏雪林、孙玉石的评介及年表。",
    "zgxd_maodun": "茅盾短篇小说、散文、回忆文章三十余篇，卷首有叶圣陶《略谈雁冰兄的文学工作》代序，附庄钟庆评传《茅盾——中国新文学的巨匠》及茅盾著译简表。",
    "zgxd_dingling": "丁玲小说七篇、散文九篇，附陈明《三访汤原》、冯雪峰《从〈梦珂〉到〈夜〉》、杨桂欣《记老作家丁玲》及生平著作年表；卷首有作者自序。",
    "zgxd_daiwangshu": "收戴望舒全部诗作与游记、序跋等散文，书末附评介论文、诗集校记及著作年表。",
    "zgxd_bianzhilin": "张曼仪编，收卞之琳诗歌、散文、小说、评论共九十余篇，另附诸家评论与作者年表。",
    "zgxd_aiqing": "人民文学出版社与三联书店香港分店联合编辑出版的艾青诗文选，收诗七十余首、诗论四篇，附周良沛、周红兴评介文章与年表。",
    "zgxd_shating": "沙汀短篇小说选集，收《航线》《祖父的故事》《兽道》《在其香居茶馆里》《范老老师》等十六篇，附自述、评论、创作剪影及生平著作年表。",
    "zgxd_aiwu": "艾芜短篇小说选集，收《人生哲学的一课》《山峡中》《我的旅伴》《夜归》等十二篇，附小说题材通信、自述及研究评传、年表。",
    "zgxd_xiaohong": "萧红自述及小说散文十五篇，附王述《萧红和她的文学创作》及萧红著作编目；卷首有胡风《悼萧红》代序。",
    "zgxd_xiaoqian": "萧乾自选短篇小说九篇、散文特写八篇，卷首有自序，附鲍霁《萧乾的生平与创作》、舒辑《浅读萧乾的散文特写》和《萧乾年表简编》。",
    "zgxd_keling": "收柯灵散文、杂文、小说四十余篇，卷首有杨绛序，书末附刘以鬯等人评论、柯灵谈创作经验及年表。",
    "zgxs_jiangguangci": "中国现代小说经典文库之一卷，收蒋光慈《少年飘泊者》《野祭》《丽莎的哀怨》《冲出云围的月亮》等八篇中短篇小说，前有编者前言。",
    "zgxs_huyepin": "“中国现代小说经典文库”之一，收胡也频中篇《到莫斯科去》、长篇《光明在我们的前面》及《械斗》《活珠子》《坟》等短篇小说，共二十篇。",
    "zgxs_yezi": "中国现代小说经典文库叶紫卷。收中篇《星》《丰收》《火》、短篇《电网外》《山村一夜》《偷莲》等二十余篇及未完长篇《菱》。",
    "zgxs_shipingmei": "收冯铿《遇合》《最后的出路》《重新起来》等五篇、石评梅《红鬃马》《匹马嘶风录》等二十篇现代小说，前有编者前言。",
    "zgxs_liunaou": "刘呐鸥《游戏》《流》《礼仪和卫生》等八篇与章衣萍《桃色的衣裳》《阿莲》《痴恋日记》等十一篇小说的合集，前有编者前言。",
    "zgxs_mushiying": "中国现代小说经典文库之一卷，收新感觉派作家穆时英的小说二十三篇，自《黑旋风》《南北极》至《公墓》《上海的狐步舞》《贫士日记》，前有前言。",
    "zgxs_tenggu": "收录滕固二十年代全部小说二十九篇，含《银杏之果》《壁画》《迷宫》《外遇》等中短篇。",
    "zgsw_luxun": "鲁迅杂文选本，收《且介亭杂文》《三闲集》两集的杂文、序跋、书信与讲演，各篇之后附编者注释，卷首有前言。",
    "zgsw_qianxuantong": "收钱玄同的随感录、论辩书信、序跋、传记追忆文字与诗联，共六十余篇，多为《新青年》《语丝》等刊所载杂文。",
    "zgsw_yudafu": "郁达夫散文选集，收《江南的冬景》《故都的秋》《钓台的春昼》等游记、怀人、书信、日记与自传文字五十五篇，分三辑。",
    "zgsw_xuzhimo": "收徐志摩散文、演讲、随笔、书信、评论四十余篇，如《落叶》《论自杀》《欧游漫录》《新月的态度》《关于女子》等。",
    "zgsw_lishutong": "收章衣萍散文（《古庙杂谈》《柏克赫士特女士》等）与李叔同（弘一）文选、序跋、疏铭传记，兼收其论图画、音乐、文学短文与出家后讲录。",
    "zgsw_shipingmei": "石评梅散文选集，收《母亲》《寄海滨故人》《一片红叶》《墓畔哀歌》《模糊的余影》等七十余篇，分四辑。",
    "zgsw_liangyuchun": "梁遇春散文全集，含《春醪集》《泪与笑》及译介小品、文学随笔，扉页书名《梁遇春散文经典》，印刷工业出版社 2001 年版。",
    "zgsw_zoutaofen": "邹韬奋散文选集，分爱与人生、忘名、深挚的友谊、风雨香港、萍踪寄语、萧伯纳的夫人六辑，收杂感、自述、旅欧美通讯和人物小传。",
    "zgsw_yezi": "收叶紫散文、日记、书信、杂文、评论三十余篇，如《夜雨飘流的回忆》《古渡头》《病中日记》《行军掉队记》《丰收》自序等。",
    "zzp_zuihou": "张资平中篇小说，写女子美瑛婚姻蹉跎、周旋于数名男子之间，终因染病早逝的故事；收入宁夏人民出版社“张资平情爱作品系列”。",
    "ybsd_1": "俄罗斯科学院高尔基世界文学研究所集体编写的白银时代文学史第一卷，收序言与第一至七章：总论、哲学、艺术、现实主义，以及托尔斯泰、契诃夫。",
    "ybsd_2": "俄罗斯科学院高尔基世界文学研究所集体编写的白银时代文学史，第2卷收第八至十九章，论柯罗连科至索洛古勃等作家及象征主义。",
    "ybsd_3": "俄罗斯世纪之交（1890年代—1920年代初）文学史中译本第3卷，收第三、四编：巴尔蒙特、勃留索夫、安年斯基、布洛克、别雷等象征主义诗人，及安德列耶夫、列米卓夫。",
    "ybsd_4": "俄罗斯科学院高尔基世界文学研究所集体编写的白银时代文学史第四卷，第五编，论述象征主义之后的文学：阿克梅主义、未来主义与新农民诗人等。",
    "tlcj_1": "托洛茨基传记三部曲第一卷，写他自1879年出生至1921年的经历：家庭与求学、早期革命活动、1905年革命、十月革命、内战与红军建设。",
    "tlcj_2": "多伊彻所著托洛茨基传记三部曲的第二卷，叙述1921至1929年托洛茨基从权力之巅到被逐出苏联的经历，含列宁逝世后的党内斗争。",
    "tlcj_3": "波兰裔史学家多伊彻所著托洛茨基传记三部曲的第三卷，写托洛茨基1929至1940年的流亡生涯：从土耳其、法国、挪威到墨西哥，直至遇刺身亡。",
    "zzp_hongwu": "张资平中篇小说，写女子丽君与梅苓自由恋爱同居、生儿育女，其后婚姻破裂、几经辗转终至不幸的故事；收入宁夏人民出版社“张资平情爱作品系列”。",
    "zzp_changtu": "张资平中篇小说，写岭南山村少女涂碧云随母离乡，在北伐前后的动荡中辗转都市、屡遭世态与情欲牵缠的经历；收入宁夏人民出版社“张资平情爱作品系列”。",
    "zzp_qingchun": "张资平中篇小说，写落魄的大学助教“我”在上海亭子间度日，女儿病殁、妻子垂危，在情妇与军阀间辗转谋生的故事；收入宁夏人民出版社“张资平情爱作品系列”。",
    "zzp_heilian": "张资平中篇小说，写大学生君展与弈芳结婚、生女、失业、离散，二人在动荡的政局中各自走向毁灭；收入宁夏人民出版社“张资平情爱作品系列”。",
    "xdmj_bian": "许地山短篇小说集，收《命命鸟》《商人妇》《春桃》《玉官》等三十七篇，前有孙中田序《彼岸与此岸之间》。",
    "xdmj_xiaohong": "萧红小说全集：上册收中短篇37篇与长篇《生死场》，下册收长篇《呼兰河传》和未完稿《马伯乐》，另有编后。",
    "xdmj_xiaopin": "收徐志摩散文、书信、日记选篇，前附阿英、梁实秋、周作人、杨振声所撰四篇代序。",
    "mjsw_libai": "李白诗文集（王琦集注本）：古风、乐府、古近体诗及表书序记、铭碑祭文，每首附诸家注释与评语，卷末有年谱、丛说、外记。",
    "mjsw_dufu": "杜甫诗文全集，分二十卷：卷一至卷八为古诗，卷九至卷十八为近体诗，另有附录逸诗；卷十九、二十收表、赋、记、说、赞、策问、文、状、碑志等文章。",
    "mjsw_hanyu": "唐代文学家韩愈的诗文集，依原书分卷收诗十二卷、文八卷，另有文外集（含顺宗实录）及集外文附录。",
    "mjsw_liuzongyuan": "唐代柳宗元诗文全集，按文体分类编次：雅诗歌曲、赋、论、碑志、传、记、书启表状、祭文、古今诗，另附《非国语》与补遗。",
    "mjsw_baijuyi": "白居易诗文集：讽谕、闲适、感伤诸诗与律诗、格诗，另收赋、铭赞、碑志、记序、书、制诰、奏状、策林、判等文，并有补遗。",
    "mjsw_dumu": "晚唐诗人杜牧的诗文集，依原书分卷收其赋、古诗、律诗、论说、碑志、序记、书启、表状、制诰等，另有外集、别集。",
    "mjsw_ouyangxiu": "欧阳修全集：居士集、居士外集、易童子问、内外制集、奏议、归田录、诗话、集古录跋尾、书简及附录，保留周本、丛刊本校记。",
    "mjsw_sushi": "苏轼诗文集：古今体诗四十卷、词集，及赋、论、策、表奏、内制诏敕、书启尺牍、题跋、杂著等文集七十三卷。",
    "ltlq_v2": "《劳特利奇哲学史》十卷本第二卷，十二章依次论亚里士多德各领域、漫步学派、伊壁鸠鲁派、斯多亚派、怀疑派、希腊化科学、新柏拉图主义与奥古斯丁，附年表与名词解释。",
    "ltlq_v3": "《劳特利奇哲学史》十卷本第三卷，十九章依次论波爱修、阿拉伯与犹太哲学、中世纪早期、12世纪、13至14世纪经院哲学直到苏阿雷斯，附年表与名词解释。",
    "ltlq_v4": "《劳特利奇哲学史》十卷本第四卷，十一章分论意大利及其他地区的文艺复兴哲学、科学与数学、培根、笛卡尔、伽森狄与霍布斯、斯宾诺莎、偶因论和莱布尼兹，附年表与名词解释。",
    "ltlq_v5": "《劳特利奇哲学史》十卷本第五卷，十四章依次论剑桥柏拉图主义、波义耳与牛顿、洛克、贝克莱、休谟、英法德苏的启蒙运动、维科、卢梭与柏克，附年表与名词解释。",
    "ltlq_v6": "《劳特利奇哲学史》十卷本第六卷，十一章依次论康德之前、康德、费希特与谢林、黑格尔、青年黑格尔派与马克思、叔本华、克尔凯郭尔，附年表与名词解释。",
    "ltlq_v7": "《劳特利奇哲学史》十卷本第七卷，十五章分论边沁、密尔、惠威尔、西季威克、孔德、尼采、狄尔泰、数理逻辑、生物学、心理学、实用主义与英国唯心论，附年表与名词解释。",
    "ltlq_v8": "《劳特利奇哲学史》十卷本第八卷，十四章分论现象学、存在哲学、宗教哲学、科学哲学、马克思主义、批判理论、诠释学、结构主义、女权主义、解构与后现代理论，附年表与名词解释。",
    "ltlq_v9": "《劳特利奇哲学史》十卷本第九卷，十章分论逻辑、数学、弗雷格、《逻辑哲学论》、逻辑实证主义、物理学、科学、概率论、控制论与机械论之争，附年表与名词解释。",
    "ltlq_v10": "《劳特利奇哲学史》十卷本第十卷，十四章分论20世纪英语世界的语言哲学、形而上学、伦理学、知识论、维特根斯坦后期哲学、政治哲学、女性主义、法哲学、应用伦理学、美学与宗教哲学。",
    "pusonglingchuanqi": "熊文祥著，“中国名人轶事丛书”之五（吴洪激主编），武汉大学出版社、台湾汉欣文化事业有限公司1994年联合出版。以民间传说与志怪式笔法，写蒲松龄从乡居少年、屡试不第、南行做幕、坐馆教书到写成《聊斋志异》的一生。",
    "libaishixuan": "李白诗歌的选注本，选289题343首，按生平分蜀中、安陆至初入长安、东鲁与翰林、去朝十年、从璘与流夜郎、晚年、未编年七期编年排列，附前言与逐篇题解、注释。",
    "songcisanbaishoujianzhu": "朱祖谋所编《宋词三百首》的笺注本：每首词后附评笺（本事与历代评语），作者小传、词语注释与校记并录，书前有三篇序。",
    "sushishicixuan": "陈迩冬选注的苏轼诗词选本：诗选二百四十九题，词选八十五首，各篇有题解、编年和详注，诗、词两部之前各有前言。",
    "tangsongcijianshi": "唐圭璋选释唐五代两宋词二百三十二首，每首附简释，析其章法、层次与情致，不作词语注释。",
    "jinyuanmingqingcixuan": "选录金、元、明、清四代词人二百二十余家的词作，每位词人有小传，每首词附题解、注释和前人评语，书前有前言。",
    "songshixuanzhu": "钱锺书选注的宋诗选本，收柳开至萧立之八十家近三百首，每家附小传，诗后有详注，卷首有长序。",
    "yuanzhenshiwenxuan": "人民文学出版社“中国古典文学读本丛书典藏”之一，选元稹诗、文及传奇《莺莺传》，有前言、校记注释与元稹谱略。",
    "xinqijicixuan": "朱德才选注辛弃疾词一百六十八首，按编年与未编年编次，各篇附注释与简评，书前有前言，书后附词评辑要与行年事略。",
    "wangweishixuan": "陈铁民选注，收王维诗二〇五首，分编年诗、未编年诗两部分，每首有题解式评析、详注，难句另有串讲，前有前言。",
    "yuefushixuan": "曹道衡选注汉魏至隋乐府诗：郊庙乐曲、汉魏民歌、南北朝民歌与文人拟作，逐首题解并加词语注释，书前有前言。",
    "yuanrenzajuxuan": "选录关汉卿、白朴、马致远等元代杂剧十六种，以《元曲选》为底本并据他本校补，逐剧注释，书前有长篇前言。",
    "hanyushixuan": "陈迩冬选注韩愈诗九十首，每首有题解与词语注释，卷首有舒芜序，附《新唐书·韩愈列传》。",
    "dufushixuanzhu": "萧涤非选注杜甫诗二百余题，按生平分四期编年，诗后有题解与详注，书末附萧涤非晚年批注辑补。",
    "shijixuan": "选录《史记》本纪、世家、列传二十篇，逐篇校勘、注释，书前有序例概述司马迁与《史记》，书末附出版社后记。",
    "liuyongcixuanzhu": "选注柳永《乐章集》词一百五十三首，每首有题解与词语注释，前有前言论柳永生平与词作，书末辑录历代柳词评语。",
    "zgguxijuxuan": "选录元、明、清杂剧三十三种，上册元杂剧十五种，下册元后期至清杂剧十八种；每剧有作者简介、剧本说明与注释。",
    "gongzizhenxuanji": "孙钦善选注龚自珍诗一百三十四首（含《己亥杂诗》六十三首）、文二十六篇、词十六首，每篇有题解与词语注释，卷首有长篇前言。",
    "qiujinxuanji": "秋瑾文章、书信、诗、词、歌词及弹词《精卫石》前六回选注本，附年谱简编，各篇有题解和注释。",
    "chutangsijieshixuan": "选录王勃、杨炯、卢照邻、骆宾王四家诗二百六十五首，按《全唐诗》次序编排，每首有题解与逐句注释，前有总论四杰生平与诗风的前言。",
    "guanhanqingxuanji": "选录关汉卿《窦娥冤》《救风尘》《单刀会》等杂剧十二部及小令、套数二十余首，每剧每曲附题解与详注，前有前言，后有修订后记。",
    "dufushixuan": "选杜诗一百九十余题（含《雕赋》），按创作时序编排，卷首有前言，每首有题解与逐句词语注释。",
    "tangwenxuan": "按作者时序选录唐代六十三位作家的文章一百四十余篇，骈散兼收；每位作家有小传，每篇有题解与注释。",
    "erqiannianjian": "中国封建专制主义时代两千余年历史的专题通论，分皇帝、官僚、军队、农民、民族关系等问题，写于1944至1945年。",
    "fojiaoshijieguan": "以“一人一世界”为主线，从空性、缘起、二谛与三重境界出发，讨论佛教世界观及其与科学、传统文化的关系，并阐述人文佛教。",
    "gebenhagen_qingchen": "托芙·迪特莱弗森自传体《哥本哈根三部曲》的第一部。",
    "gebenhagen_mingliang": "托芙·迪特莱弗森自传体《哥本哈根三部曲》的第二部。",
    "gebenhagen_baizhou": "托芙·迪特莱弗森自传体《哥本哈根三部曲》的第三部，分两个部分。",
    "huashu_lingmu": "日本作家铃木凉美的随笔集，以夜场、写作与自身经历为线索，写女儿与母亲之间的爱、控制与和解，并记述母亲病重离世的最后时光。",
    "jiushixin": "细读屈原、李陵、曹丕、陶渊明、杜甫、欧阳修、李清照、文天祥、吴梅村九位诗人的生命与诗作，讲述文学如何转化时代与生命中的痛苦。",
    "lingtingsahala": "以三毛的出生、少女时代、留学西班牙、撒哈拉岁月、荷西之死、万水千山的漫游直至离世为线索，叙写其一生的传记。",
    "lwgrkfzzl": "梁中堂1979至1984年间所撰人口学论文集，围绕本世纪末人口增长为零的方案提出批评，主张二胎间隔八至十年的人口发展战略，并论及老龄化与农村人口。",
    "makewaerduo": "二十则短篇，按春夏秋冬四季循环排列，写城市小工马可瓦尔多一家在工业都市里捕捉自然与梦想的遭遇。",
    "mayinchukao": "考证“马寅初事件”：上篇梳理马寅初与新人口论受批判的经过，下篇考辨“康生、陈伯达批判马寅初”之说，附《光明日报》大事记及批判文章目录。",
    "mingrenzhuan": "罗曼·罗兰合集传记，收《贝多芬传》《米开朗琪罗传》《托尔斯泰传》，并附托尔斯泰遗作简析、亚洲反响及致甘地信等。",
    "muriyaoguang": "明清史学者韦庆远的张居正传记与政局研究，自早年生平写到隆万改革及身后清算，另附大事记与引用文献。",
    "renkousuzhi": "从人口学角度系统论述人口素质的专著，依次讲人口素质思想史、人口素质的构成与发展、制约与作用人口素质的社会因素，以及提高人口素质的社会途径。",
    "renkouxue": "分五篇论述人口学说史、现代人口论争、理论人口学与经济人口学、人口社会学与人口经济学及世界人口现状，以马克思主义观点立论。",
    "sanmaozhuan_lxg": "三毛的传记，依其诗文与书信，从重庆出生、少年休学写起，历撒哈拉岁月、荷西之死，直至晚年与离世。",
    "xiaobang": "英国音乐学者艾伦·沃克所撰肖邦传记，依据波兰学界新近研究，自家世、华沙少年时代写到巴黎岁月、与乔治·桑的交往及晚年病逝，并附作品目录与参考书目。",
    "yujianmozhate": "英国历史学家保罗·约翰逊为莫扎特所作的简明传记，依神童、乐器、婚姻、歌剧与晚年五章写其生平与创作，另附丹尼尔·约翰逊《莫扎特在伦敦》。",
    "zgrkwt": "梁中堂人口学文集。收作者1980年代论人口理论、人口发展战略、生育政策及晚婚晚育加间隔试点的文章、报告与书信，附翼城县试行规定和报道。",
    "zgshenhua_shang": "考察东北、西南各族群的创世神话与始祖传说，涉及满、蒙、朱蒙、氐羌、藏、百越、台湾高山族、苗蛮诸系，附蚩尤、昆仑与摩梭普米三篇专论。",
    "zgshenhua_xia": "论中原民族的神话与信仰：族神与姓氏、古代神话、仙乡与归墟、死与再生、牵牛织女、石头、夸父、西王母、王权与神话、黄河水神，附神话与诗、神话研究开拓者等篇。",
    "zuochongyoutu": "论文集：从自由主义、社会民主主义、公共领域，到知识分子的社会角色与人格困境，再到政治正当性的演变，考察1840至1949年现代中国的思想与政治。",
}

WIKI_INTRO = json.loads((ROOT / "sources/wiki_intros.json").read_text(encoding="utf8"))
assert set(BOOK_INTRO) == set(POETRY) | {b["slug"] for b in BOOKS}, set(BOOK_INTRO) ^ (set(POETRY) | {b["slug"] for b in BOOKS})
for _b in BOOKS:
    _b["intro"] = BOOK_INTRO[_b["slug"]]
for _k, _v in POETRY.items():
    _v["intro"] = WIKI_INTRO[_k]["text"] if WIKI_INTRO.get(_k, {}).get("verbatim") and not _v.get("home_intro_own") else BOOK_INTRO[_k]


TIJIE_LINKS = {}

# 两个榜单共有的书只建一个页面：键是被合并的书名（不再单独生成），值是保留的那一本；合集页里的卡片链到保留的那本
DUP_OF = {"zw100_01": "bnbz_09", "zw100_02": "bnbz_29", "zw100_03": "bnbz_38", "zw100_04": "bnbz_46", "zw100_05": "bnbz_55", "zw100_06": "bnbz_27", "zw100_07": "bnbz_28", "zw100_08": "bnbz_73", "zw100_09": "bnbz_40", "zw100_10": "bnbz_04", "zw100_12": "bnbz_15", "zw100_13": "bnbz_01", "zw100_14": "bnbz_51", "zw100_15": "bnbz_75", "zw100_16": "bnbz_08", "zw100_17": "bnbz_31", "zw100_18": "bnbz_93", "zw100_19": "bnbz_45", "zw100_20": "bnbz_88", "zw100_21": "bnbz_74", "zw100_25": "bnbz_79", "zw100_27": "bnbz_21", "zw100_32": "bnbz_02", "zw100_38": "bnbz_98", "zw100_62": "bnbz_20", "zw100_68": "bnbz_84", "zw100_92": "bnbz_90", "zw100_95": "bnbz_03"}


COLLECTIONS = {
    "ltlq": {
        "title": "劳特利奇哲学史", "author": "［英］帕金森、［加］杉克尔 总主编", "children": ["ltlq_v1", "ltlq_v2", "ltlq_v3", "ltlq_v4", "ltlq_v5", "ltlq_v6", "ltlq_v7", "ltlq_v8", "ltlq_v9", "ltlq_v10"],
        "labels": {"ltlq_v1": "第一卷", "ltlq_v2": "第二卷", "ltlq_v3": "第三卷", "ltlq_v4": "第四卷", "ltlq_v5": "第五卷", "ltlq_v6": "第六卷", "ltlq_v7": "第七卷", "ltlq_v8": "第八卷", "ltlq_v9": "第九卷", "ltlq_v10": "第十卷"},
        "home_intro": "《劳特利奇哲学史》十卷本，从公元前6世纪的古希腊到20世纪的西方哲学史，中国人民大学出版社中文版；共十卷。",
        "intro": "《劳特利奇哲学史》（Routledge History of Philosophy，十卷本）由英国的帕金森（G.H.R. Parkinson）和加拿大的杉克尔（S.G. Shanker）总主编，对从公元前6世纪开始直到当代的西方哲学史做编年式考察：深入讨论所有重要的哲学发展，为公认的伟大哲学家提供很大篇幅，同时不忽略较小的人物；各分卷由不同学者主编，全书130多位专家撰稿，每章后附参考书目，书中有哲学大事年表、名词解释与索引。中文版由冯俊担任翻译总主编，中国人民大学出版社出版。下面分十卷。",
    },
    "datangli": {
        "title": "大唐李白", "author": "张大春 著", "children": ["datangli_shaonianyou", "datangli_fenghuangtai", "datangli_jiangjinjiu"],
        "labels": {"datangli_shaonianyou": "第一卷", "datangli_fenghuangtai": "第二卷", "datangli_jiangjinjiu": "第三卷"},
        "home_intro": "张大春的长篇小说，写李白的一生，共三卷：《少年游》《凤凰台》《将进酒》，广西师范大学出版社（理想国）出版。",
        "intro": "《大唐李白》是台湾作家张大春的长篇小说，以小说笔法写李白从少年到中年的游历、交游与诗酒生涯，共三卷：第一卷《少年游》（2014年1月）、第二卷《凤凰台》（2014年7月）、第三卷《将进酒》（2015年6月），广西师范大学出版社（理想国）简体字版。各卷书末附有他人所写的评论或对谈。下面分三卷。",
    },
    "gebenhagen": {
        "title": "哥本哈根三部曲", "author": "［丹麦］托芙·迪特莱弗森 著", "children": ["gebenhagen_qingchen", "gebenhagen_mingliang", "gebenhagen_baizhou"],
        "labels": {"gebenhagen_qingchen": "第一部", "gebenhagen_mingliang": "第二部", "gebenhagen_baizhou": "第三部"},
        "home_intro": "丹麦女作家托芙·迪特莱弗森的自传体三部曲《清晨》《所有明亮的梦》《白昼坠落》，写她在哥本哈根工人家庭的成长、写作与成瘾之路。",
        "intro": "《哥本哈根三部曲》是丹麦女作家托芙·迪特莱弗森（Tove Ditlevsen）的自传体作品，由《清晨》《所有明亮的梦》《白昼坠落》三部组成，写她在哥本哈根工人家庭的成长、写作与成瘾之路。中译本为刘奕奕译，南海出版公司2024年版。下面分三部。",
    },
    "zgshenhua": {
        "title": "中国神话世界", "author": "王孝廉 著", "children": ["zgshenhua_shang", "zgshenhua_xia"],
        "labels": {"zgshenhua_shang": "上编", "zgshenhua_xia": "下编"},
        "home_intro": "王孝廉的中国神话研究，分上、下编：上编考察东北、西南族群的创世神话，下编论中原民族的神话与信仰。",
        "intro": "《中国神话世界》是台湾学者王孝廉的中国神话研究，分上、下两编：上编《东北、西南族群创世神话及其文化》以各民族的创世神话为研究主轴，下编《中原民族的神话与信仰》以主题学的方式对中国神话作宏观论述。洪叶文化事业有限公司2006年增订版。下面分上、下编两项。",
    },
    "gudianwenxuedudu": {
        "title": "中国古典文学读本丛书典藏", "author": "人民文学出版社 编", "children": ["libaishixuan", "songcisanbaishoujianzhu", "sushishicixuan", "tangsongcijianshi", "jinyuanmingqingcixuan", "songshixuanzhu", "yuanzhenshiwenxuan", "xinqijicixuan", "wangweishixuan", "yuefushixuan", "yuanrenzajuxuan", "hanyushixuan", "dufushixuanzhu", "shijixuan", "liuyongcixuanzhu", "zgguxijuxuan", "gongzizhenxuanji", "qiujinxuanji", "chutangsijieshixuan", "guanhanqingxuanji", "dufushixuan", "tangwenxuan"],
        "home_intro": "人民文学出版社“中国古典文学读本丛书典藏”：李白、杜甫、苏轼、辛弃疾等诗词选注，宋词、元杂剧、史记、唐文选等二十二种，原书的题解与注释一并收入。",
        "intro": "“中国古典文学读本丛书”是人民文学出版社的古典文学选注本丛书，这里收其典藏本中的二十二种：李白、王维、杜甫、韩愈、元稹、龚自珍、秋瑾等诗文选，宋词三百首笺注、唐宋词简释、柳永、苏轼、辛弃疾和金元明清词选，乐府诗选、宋诗选注、史记选、唐文选，以及元人杂剧选、关汉卿选集和中国古代戏剧选。各册的题解与注释都是原书的，已按本站的格式放在所注段落之后；文字据书籍扫描件识别整理，尚未逐字校对。",
    },
    "ebaiyin": {
        "title": "俄罗斯白银时代文学史", "author": "俄罗斯科学院高尔基世界文学研究所 编", "children": ["ybsd_1", "ybsd_2", "ybsd_3", "ybsd_4"],
        "home_intro": "俄罗斯科学院高尔基世界文学研究所集体编写、谷羽等译（敦煌文艺出版社2006年）：1890年代至1920年代初的俄罗斯文学史，现收第1—4卷。",
        "intro": "《俄罗斯白银时代文学史（1890年代—1920年代初）》由俄罗斯科学院高尔基世界文学研究所集体编写，谷羽、王亚民等译，敦煌文艺出版社2006年9月出版，共4卷。第1卷总论与托尔斯泰、契诃夫，第2卷柯罗连科至索洛古勃，第3卷象征主义诗人，第4卷阿克梅主义、未来主义等。每章一页，章末注释保留。",
    },
    "tuoluociji": {
        "title": "托洛茨基：先知三部曲", "author": "伊萨克·多伊彻 著", "children": ["tlcj_1", "tlcj_2", "tlcj_3"],
        "home_intro": "波兰裔英国传记作家伊萨克·多伊彻的托洛茨基传三部曲（中央编译出版社1998年）：武装的先知、被解除武装的先知、流亡的先知。",
        "intro": "《先知三部曲》是伊萨克·多伊彻的托洛茨基传记：第一卷《武装的先知》（1879—1921），第二卷《被解除武装的先知》（1921—1929），第三卷《流亡的先知》（1929—1940），中央编译出版社1998年出版。",
    },
    "xiandaimingjia": {
        "title": "现代名家名作全集", "author": "中国作家协会创作研究部 选编", "children": ["xdmj_bian", "xdmj_xiaohong", "xdmj_xiaopin"],
        "home_intro": "时代文艺出版社（家庭图书馆丛书）：许地山小说全集、萧红小说全集、徐志摩绝妙小品文三册。",
        "intro": "《现代名家名作全集》由中国作家协会创作研究部选编，时代文艺出版社出版（家庭图书馆丛书）。这里收卷1《许地山小说全集》、卷2与卷3《萧红小说全集》（上下册合为一书）、卷4《绝妙小品文库》（实为徐志摩的散文、书信、日记选）。",
    },
    "zhongguoxiandaizuojiaxuanji": {
        "title": "中国现代作家选集", "author": "人民文学出版社、三联书店香港分店 编", "children": ["zgxd_hushi", "zgxd_bingxin", "zgxd_wangtongzhao", "zgxd_yupingbo", "zgxd_zhuziqing", "zgxd_yeshengtao", "zgxd_luyin", "zgxd_zhuxiang", "zgxd_maodun", "zgxd_dingling", "zgxd_daiwangshu", "zgxd_bianzhilin", "zgxd_aiqing", "zgxd_shating", "zgxd_aiwu", "zgxd_xiaohong", "zgxd_xiaoqian", "zgxd_keling"],
        "home_intro": "人民文学出版社与香港三联书店联合编辑出版的现代作家选集：胡适、冰心、朱自清、俞平伯、叶圣陶、茅盾、丁玲、戴望舒、卞之琳、艾青、沙汀、艾芜、萧红、萧乾、柯灵等十八家，每家一册，收小说、诗、散文、论文，附评论和年表。",
        "intro": "《中国现代作家选集》是人民文学出版社与三联书店香港分店联合编辑出版的丛书（1980年代起），每位作家一册，由研究者编选其代表作，包括小说、诗歌、散文、文论，并附他人评论、评传和年表。这里收胡适、冰心、王统照、俞平伯、朱自清、叶圣陶、庐隐、朱湘、茅盾、丁玲、戴望舒、卞之琳、艾青、沙汀、艾芜、萧红、萧乾、柯灵十八册。",
    },
    "zhongguoxiandaixiaoshuojingdian": {
        "title": "中国现代小说经典文库", "author": "阿宏 主编", "children": ["zgxs_jiangguangci", "zgxs_huyepin", "zgxs_yezi", "zgxs_shipingmei", "zgxs_liunaou", "zgxs_mushiying", "zgxs_tenggu"],
        "home_intro": "阿宏主编、印刷工业出版社2001年出版的中国现代小说选：蒋光慈、胡也频、叶紫、石评梅冯铿、刘呐鸥章衣萍、穆时英、滕固七卷。",
        "intro": "《中国现代小说经典文库》由阿宏主编，印刷工业出版社2001年3月出版，全套12卷，每卷收一两位现代作家的小说。这里收蒋光慈、胡也频、叶紫、石评梅与冯铿、刘呐鸥与章衣萍、穆时英、滕固七卷。",
    },
    "zhongguoxiandaisanwenjingdian": {
        "title": "中国现代散文经典文库", "author": "阿宏 主编", "children": ["zgsw_luxun", "zgsw_qianxuantong", "zgsw_yudafu", "zgsw_xuzhimo", "zgsw_lishutong", "zgsw_shipingmei", "zgsw_liangyuchun", "zgsw_zoutaofen", "zgsw_yezi"],
        "home_intro": "阿宏主编、印刷工业出版社2001年出版的中国现代散文选：鲁迅、钱玄同、郁达夫、徐志摩、李叔同章衣萍、石评梅、梁遇春、邹韬奋、叶紫九卷。",
        "intro": "《中国现代散文经典文库》由阿宏主编，印刷工业出版社2001年3月出版，每卷收一两位现代作家的散文、杂文。这里收鲁迅、钱玄同、郁达夫、徐志摩、李叔同与章衣萍、石评梅、梁遇春、邹韬奋、叶紫九卷。",
    },
    "zhonghuaxiandaixueshu": {
        "title": "中华现代学术名著丛书（第一辑）", "author": "商务印书馆 编", "children": ["zhxd_01", "zhxd_02", "zhxd_03", "zhxd_04", "zhxd_05", "zhxd_06", "zhxd_07", "zhxd_08", "zhxd_09", "zhxd_10", "zhxd_11", "zhxd_12", "zhxd_13", "zhxd_14", "zhxd_15", "zhxd_16", "zhxd_17", "zhxd_18", "zhxd_19", "zhxd_20", "zhxd_21", "zhxd_22", "zhxd_23", "zhxd_24", "zhxd_25", "zhxd_26", "zhxd_27", "zhxd_28", "zhxd_29", "zhxd_30", "zhxd_31", "zhxd_32", "zhxd_33", "zhxd_34", "zhxd_35", "zhxd_36", "zhxd_37", "zhxd_38", "zhxd_39", "zhxd_40"],
        "labels": {"zhxd_01": "第1种", "zhxd_02": "第2种", "zhxd_03": "第3种", "zhxd_04": "第4种", "zhxd_05": "第5种", "zhxd_06": "第6种", "zhxd_07": "第7种", "zhxd_08": "第8种", "zhxd_09": "第9种", "zhxd_10": "第10种", "zhxd_11": "第11种", "zhxd_12": "第12种", "zhxd_13": "第13种", "zhxd_14": "第14种", "zhxd_15": "第15种", "zhxd_16": "第16种", "zhxd_17": "第17种", "zhxd_18": "第18种", "zhxd_19": "第19种", "zhxd_20": "第20种", "zhxd_21": "第21种", "zhxd_22": "第22种", "zhxd_23": "第23种", "zhxd_24": "第24种", "zhxd_25": "第25种", "zhxd_26": "第26种", "zhxd_27": "第27种", "zhxd_28": "第28种", "zhxd_29": "第29种", "zhxd_30": "第30种", "zhxd_31": "第31种", "zhxd_32": "第32种", "zhxd_33": "第33种", "zhxd_34": "第34种", "zhxd_35": "第35种", "zhxd_36": "第36种", "zhxd_37": "第37种", "zhxd_38": "第38种", "zhxd_39": "第39种", "zhxd_40": "第40种"},
        "home_intro": "商务印书馆2010年起出版的“中华现代学术名著丛书”第一辑前十种：马氏文通、国故论衡、王国维文学论著三种、吴梅词曲论著四种、中国中古文学史、中国文学批评史、甲骨文字释林、中国俗文学史、汉语语音史、红楼梦辨。",
        "intro": "“中华现代学术名著丛书”是商务印书馆2010年起陆续出版的现代学术经典丛书，第一辑前十种为：马建忠《马氏文通》、章太炎《国故论衡》、王国维《文学论著三种》、吴梅《词曲论著四种》、刘师培《中国中古文学史》、郭绍虞《中国文学批评史》、于省吾《甲骨文字释林》、郑振铎《中国俗文学史》、王力《汉语语音史》、俞平伯《红楼梦辨》。",
    },
    "zhonghuaxiandaixueshu2": {
        "title": "中华现代学术名著丛书（第二辑）", "author": "商务印书馆 编", "children": ["zhxd2_01", "zhxd2_02", "zhxd2_03", "zhxd2_04", "zhxd2_05", "zhxd2_06", "zhxd2_07", "zhxd2_08", "zhxd2_09", "zhxd2_10", "zhxd2_11", "zhxd2_12", "zhxd2_13", "zhxd2_14", "zhxd2_15", "zhxd2_16", "zhxd2_17", "zhxd2_18", "zhxd2_19", "zhxd2_20", "zhxd2_21", "zhxd2_22", "zhxd2_23", "zhxd2_24", "zhxd2_25", "zhxd2_26", "zhxd2_27", "zhxd2_28", "zhxd2_29", "zhxd2_30"],
        "labels": {"zhxd2_01": "第1种", "zhxd2_02": "第2种", "zhxd2_03": "第3种", "zhxd2_04": "第4种", "zhxd2_05": "第5种", "zhxd2_06": "第6种", "zhxd2_07": "第7种", "zhxd2_08": "第8种", "zhxd2_09": "第9种", "zhxd2_10": "第10种", "zhxd2_11": "第11种", "zhxd2_12": "第12种", "zhxd2_13": "第13种", "zhxd2_14": "第14种", "zhxd2_15": "第15种", "zhxd2_16": "第16种", "zhxd2_17": "第17种", "zhxd2_18": "第18种", "zhxd2_19": "第19种", "zhxd2_20": "第20种", "zhxd2_21": "第21种", "zhxd2_22": "第22种", "zhxd2_23": "第23种", "zhxd2_24": "第24种", "zhxd2_25": "第25种", "zhxd2_26": "第26种", "zhxd2_27": "第27种", "zhxd2_28": "第28种", "zhxd2_29": "第29种", "zhxd2_30": "第30种"},
        "home_intro": "商务印书馆2011年起出版的“中华现代学术名著丛书”第二辑三十种：目录学发微、中国哲学史大纲、知识论、法相唯识学、中国法制史概要、财政学、文化人类学等，涵盖文史哲、社会科学诸门。",
        "intro": "“中华现代学术名著丛书”第二辑由商务印书馆2011年起出版，共三十种，收余嘉锡、杨树达、钱基博、朱自清、胡适、金岳霖、陈康、殷海光、方显廷、陈达等人的现代学术经典，涉及文学、史学、哲学、佛学、法政、经济、社会学与人类学。每种书前后的出版说明、导读与学术年表，其中属本书的一并收录。",
    },
    "zhonghuaxiandaixueshu3": {
        "title": "中华现代学术名著丛书（第三辑）", "author": "商务印书馆 编", "children": ["zhxd3_01", "zhxd3_02", "zhxd3_03", "zhxd3_04", "zhxd3_05", "zhxd3_06", "zhxd3_07", "zhxd3_08", "zhxd3_09", "zhxd3_10", "zhxd3_11", "zhxd3_12", "zhxd3_13", "zhxd3_14", "zhxd3_15", "zhxd3_16", "zhxd3_17", "zhxd3_18", "zhxd3_19", "zhxd3_20", "zhxd3_21", "zhxd3_22", "zhxd3_23", "zhxd3_24", "zhxd3_25", "zhxd3_26", "zhxd3_27", "zhxd3_28", "zhxd3_29"],
        "labels": {"zhxd3_01": "第1种", "zhxd3_02": "第2种", "zhxd3_03": "第3种", "zhxd3_04": "第4种", "zhxd3_05": "第5种", "zhxd3_06": "第6种", "zhxd3_07": "第7种", "zhxd3_08": "第8种", "zhxd3_09": "第9种", "zhxd3_10": "第10种", "zhxd3_11": "第11种", "zhxd3_12": "第12种", "zhxd3_13": "第13种", "zhxd3_14": "第14种", "zhxd3_15": "第15种", "zhxd3_16": "第16种", "zhxd3_17": "第17种", "zhxd3_18": "第18种", "zhxd3_19": "第19种", "zhxd3_20": "第20种", "zhxd3_21": "第21种", "zhxd3_22": "第22种", "zhxd3_23": "第23种", "zhxd3_24": "第24种", "zhxd3_25": "第25种", "zhxd3_26": "第26种", "zhxd3_27": "第27种", "zhxd3_28": "第28种", "zhxd3_29": "第29种"},
        "home_intro": "商务印书馆2011年起出版的“中华现代学术名著丛书”第三辑二十九种（序号1—29，不含图版过多的30号和英文版31—34）：中国小说史略、谈艺录、古史辨自序、中国哲学史、乡土中国等。",
        "intro": "“中华现代学术名著丛书”第三辑由商务印书馆2011年起出版，本站收序号1—29的中文二十九种，收鲁迅、赵元任、闻一多、钱钟书、梁启超、陈寅恪、郭沫若、顾颉刚、冯友兰、朱光潜、费孝通、沈从文等名家之作；序号30《中国古代服饰研究》图版过多，序号31—34为英文著作，均不收。文字据书籍扫描件识别整理，尚未逐字校对。",
    },
    "zhonghuaxiandaixueshu4": {
        "title": "中华现代学术名著丛书（第四辑）", "author": "商务印书馆 编", "children": ["zhxd4_01", "zhxd4_02", "zhxd4_03", "zhxd4_04", "zhxd4_05", "zhxd4_06", "zhxd4_07", "zhxd4_08", "zhxd4_09", "zhxd4_10", "zhxd4_11", "zhxd4_12", "zhxd4_13", "zhxd4_14", "zhxd4_15", "zhxd4_16", "zhxd4_17", "zhxd4_18", "zhxd4_19", "zhxd4_20", "zhxd4_21", "zhxd4_22", "zhxd4_23", "zhxd4_24", "zhxd4_25", "zhxd4_26", "zhxd4_27"],
        "labels": {"zhxd4_01": "第1种", "zhxd4_02": "第2种", "zhxd4_03": "第3种", "zhxd4_04": "第4种", "zhxd4_05": "第5种", "zhxd4_06": "第6种", "zhxd4_07": "第7种", "zhxd4_08": "第8种", "zhxd4_09": "第9种", "zhxd4_10": "第10种", "zhxd4_11": "第11种", "zhxd4_12": "第12种", "zhxd4_13": "第13种", "zhxd4_14": "第14种", "zhxd4_15": "第15种", "zhxd4_16": "第16种", "zhxd4_17": "第17种", "zhxd4_18": "第18种", "zhxd4_19": "第19种", "zhxd4_20": "第20种", "zhxd4_21": "第21种", "zhxd4_22": "第22种", "zhxd4_23": "第23种", "zhxd4_24": "第24种", "zhxd4_25": "第25种", "zhxd4_26": "第26种", "zhxd4_27": "第27种"},
        "home_intro": "商务印书馆2012年起出版的“中华现代学术名著丛书”第四辑二十七种：中国旧小说考证、文心雕龙札记、中国文化史、罗马法原论、中国教育制度沿革史等。",
        "intro": "“中华现代学术名著丛书”第四辑由商务印书馆2012年起出版，共二十七种，收胡适、黄侃、顾颉刚、罗常培、吕叔湘、陈登原、雷海宗、梁启超、陈岱孙、陶行知、晏阳初等名家之作。文字据书籍扫描件识别整理，尚未逐字校对。",
    },
    "zhonghuaxiandaixueshu5": {
        "title": "中华现代学术名著丛书（第五辑）", "author": "商务印书馆 编", "children": ["zhxd5_01", "zhxd5_02", "zhxd5_03", "zhxd5_04", "zhxd5_05", "zhxd5_06", "zhxd5_07", "zhxd5_08", "zhxd5_09", "zhxd5_10", "zhxd5_11", "zhxd5_12", "zhxd5_13", "zhxd5_14", "zhxd5_15", "zhxd5_16", "zhxd5_17", "zhxd5_18", "zhxd5_19", "zhxd5_20", "zhxd5_21", "zhxd5_22", "zhxd5_23", "zhxd5_24", "zhxd5_25", "zhxd5_26", "zhxd5_27"],
        "labels": {"zhxd5_01": "第1种", "zhxd5_02": "第2种", "zhxd5_03": "第3种", "zhxd5_04": "第4种", "zhxd5_05": "第5种", "zhxd5_06": "第6种", "zhxd5_07": "第7种", "zhxd5_08": "第8种", "zhxd5_09": "第9种", "zhxd5_10": "第10种", "zhxd5_11": "第11种", "zhxd5_12": "第12种", "zhxd5_13": "第13种", "zhxd5_14": "第14种", "zhxd5_15": "第15种", "zhxd5_16": "第16种", "zhxd5_17": "第17种", "zhxd5_18": "第18种", "zhxd5_19": "第19种", "zhxd5_20": "第20种", "zhxd5_21": "第21种", "zhxd5_22": "第22种", "zhxd5_23": "第23种", "zhxd5_24": "第24种", "zhxd5_25": "第25种", "zhxd5_26": "第26种", "zhxd5_27": "第27种"},
        "home_intro": "商务印书馆2014年起出版的“中华现代学术名著丛书”第五辑二十七种：乡村建设理论、中国婚姻史、论道、隋唐史、金翼、元白诗笺证稿、中国地理学史等。",
        "intro": "“中华现代学术名著丛书”第五辑由商务印书馆2014年起出版，共二十七种，收梁漱溟、陈顾远、金岳霖、程千帆、岑仲勉、陈寅恪、林耀华、贺麟、梁启超、沈家本等名家之作。其中《从诗到曲》本站只有上册，《上海工业化研究》附录的旋转统计表未收。文字据书籍扫描件识别整理，尚未逐字校对。",
    },
    "zhonghuaxiandaixueshu6": {
        "title": "中华现代学术名著丛书（第六辑）", "author": "商务印书馆 编", "children": ["zhxd6_01", "zhxd6_02", "zhxd6_03", "zhxd6_04", "zhxd6_05", "zhxd6_06", "zhxd6_07", "zhxd6_08", "zhxd6_09", "zhxd6_10", "zhxd6_11", "zhxd6_12", "zhxd6_13", "zhxd6_14", "zhxd6_15", "zhxd6_16", "zhxd6_17", "zhxd6_18", "zhxd6_19", "zhxd6_20", "zhxd6_21", "zhxd6_22", "zhxd6_23", "zhxd6_24", "zhxd6_25", "zhxd6_26", "zhxd6_27", "zhxd6_28", "zhxd6_29", "zhxd6_30", "zhxd6_31", "zhxd6_32", "zhxd6_33", "zhxd6_34", "zhxd6_35", "zhxd6_36", "zhxd6_37", "zhxd6_38"],
        "labels": {"zhxd6_01": "第1种", "zhxd6_02": "第2种", "zhxd6_03": "第3种", "zhxd6_04": "第4种", "zhxd6_05": "第5种", "zhxd6_06": "第6种", "zhxd6_07": "第7种", "zhxd6_08": "第8种", "zhxd6_09": "第9种", "zhxd6_10": "第10种", "zhxd6_11": "第11种", "zhxd6_12": "第12种", "zhxd6_13": "第13种", "zhxd6_14": "第14种", "zhxd6_15": "第15种", "zhxd6_16": "第16种", "zhxd6_17": "第17种", "zhxd6_18": "第18种", "zhxd6_19": "第19种", "zhxd6_20": "第20种", "zhxd6_21": "第21种", "zhxd6_22": "第22种", "zhxd6_23": "第23种", "zhxd6_24": "第24种", "zhxd6_25": "第25种", "zhxd6_26": "第26种", "zhxd6_27": "第27种", "zhxd6_28": "第28种", "zhxd6_29": "第29种", "zhxd6_30": "第30种", "zhxd6_31": "第31种", "zhxd6_32": "第32种", "zhxd6_33": "第33种", "zhxd6_34": "第34种", "zhxd6_35": "第35种", "zhxd6_36": "第36种", "zhxd6_37": "第37种", "zhxd6_38": "第38种"},
        "home_intro": "商务印书馆2015年出版的“中华现代学术名著丛书”第六辑三十八种（序号1—38，不含英文版39、40）：中国封建社会、岳飞传、中国文学发展史、汉魏两晋南北朝佛教史、先秦诸子系年等。",
        "intro": "“中华现代学术名著丛书”第六辑由商务印书馆2015年出版，本站收序号1—38的中文三十八种，收瞿同祖、邓广铭、刘大杰、汤用彤、钱穆、张岱年、向达、杨树达、吴晗、游国恩等名家之作；序号39、40为英文著作，不收。部分书的图版、旋转表格和索引未收，详见各书说明。文字据书籍扫描件识别整理，尚未逐字校对。",
    },
    "nabulesi": {
        "title": "那不勒斯四部曲", "author": "［意］埃莱娜·费兰特 著，陈英 译", "children": ["nbls_1", "nbls_2", "nbls_3", "nbls_4"],
        "labels": {"nbls_1": "第一部", "nbls_2": "第二部", "nbls_3": "第三部", "nbls_4": "第四部"},
        "home_intro": "意大利作家埃莱娜·费兰特的长篇系列，陈英译，人民文学出版社出版：《我的天才女友》《新名字的故事》《离开的，留下的》《失踪的孩子》，写莱农与莉拉六十年的友谊。",
        "intro": "《那不勒斯四部曲》是意大利作家埃莱娜·费兰特的长篇小说系列，陈英翻译，人民文学出版社出版，共四部：《我的天才女友》《新名字的故事》《离开的，留下的》《失踪的孩子》，以莱农的口吻写她与莉拉从童年到晚年的友谊，背景是战后那不勒斯的贫穷街区与意大利社会的变迁。",
    },
    "zhangziping": {
        "title": "张资平情爱作品系列", "author": "张资平 著", "children": ["zzp_zuihou", "zzp_hongwu", "zzp_changtu", "zzp_qingchun", "zzp_heilian"],
        "home_intro": "宁夏人民出版社1993年出版的张资平中篇小说系列：最后的幸福、红雾、长途、青春的悲哀、黑恋五册。",
        "intro": "《张资平情爱作品系列》由宁夏人民出版社1993年6月出版，收张资平情爱题材的中篇小说五册：《最后的幸福》《红雾》《长途》《青春的悲哀》《黑恋》。",
    },
    "zhongguolidaizhexue": {
        "title": "中国历代哲学文选", "author": "中国科学院哲学研究所中国哲学史组、北京大学哲学系中国哲学史教研室 编", "children": ["zgzx_xianqin", "zgzx_lianghan", "zgzx_songyuanming", "zgzx_qing"],
        "home_intro": "中华书局1962—1963年出版的中国哲学史资料选本：先秦、两汉隋唐、宋元明、清代近代四编，选收历代思想家的原著篇章，附编者说明、注释与语译。",
        "intro": "《中国历代哲学文选》由中国科学院哲学研究所中国哲学史组、北京大学哲学系中国哲学史教研室编，中华书局1962至1963年出版，为初学中国哲学史的读者编选，分先秦编、两汉隋唐编、宋元明编、清代近代编四编，每家前有编者说明，篇后有注释，先秦编另附语译。原书分上下册的编，这里合并为一书。",
    },
    "zhongguolidaiwenlun": {
        "title": "中国历代文论选", "author": "郭绍虞 主编", "children": ["zglw_1", "zglw_2", "zglw_3", "zglw_4"],
        "home_intro": "郭绍虞主编、上海古籍出版社2001年新1版的高等学校文科教材：四册，选收先秦至近代的文学理论篇章，每篇有题解与注释。",
        "intro": "《中国历代文论选》由郭绍虞主编、王文生副主编，上海古籍出版社2001年新1版，高等学校文科教材，共四册：第一册先秦至南北朝，第二册隋唐五代至元，第三册明清，第四册近代。每个主选条目有说明（题解）和注释，后附相关文章。",
    },
    "zhongguogudaimingjiashiwenji": {
        "title": "中国古代名家诗文集", "author": "黑龙江人民出版社 编", "children": ["mjsw_libai", "mjsw_dufu", "mjsw_hanyu", "mjsw_liuzongyuan", "mjsw_baijuyi", "mjsw_dumu", "mjsw_ouyangxiu", "mjsw_sushi"],
        "home_intro": "黑龙江人民出版社2005年出版的古代名家诗文集：李白、杜甫、韩愈、柳宗元、白居易、杜牧、欧阳修、苏轼八家，分卷收诗文（李白集为集注本，欧阳修集有校记）。",
        "intro": "《中国古代名家诗文集》由黑龙江人民出版社2005年出版，每家一集，按作家原集卷次收诗、词、文：李白（王琦集注）、杜甫、韩愈、柳宗元、白居易、杜牧、欧阳修、苏轼。原书分册的家（李白、欧阳修、白居易、苏轼），这里合并为一书。",
    },
    "shijieduanpian": {
        "title": "世界短篇小说精品文库", "author": "柳鸣九 主编", "children": ["sjdp_zhongguo", "sjdp_riben", "sjdp_yindu", "sjdp_alabo", "sjdp_eluosi", "sjdp_dongou", "sjdp_deyu", "sjdp_faguo", "sjdp_yidali", "sjdp_xibanya", "sjdp_yingguo", "sjdp_meijia", "sjdp_lamei", "sjdp_aoxin"],
        "home_intro": "柳鸣九主编、海峡文艺出版社1996年出版的世界各国短篇小说选，译文，分国别成卷，现收中国、日本、印度、阿拉伯、俄罗斯、东欧、德语国家、法国、意大利、西班牙、英国、美国加拿大、拉美、澳新十四卷。",
        "intro": "《世界短篇小说精品文库》由柳鸣九主编，海峡文艺出版社1996年8月出版，分国别成卷，每卷由各国文学专家编选，收各国短篇小说的译文，并附总序、编选者序和作家作品简介。这里收中国、日本、印度、阿拉伯、俄罗斯（上）、东欧、德语国家、法国（上）、意大利、西班牙、英国（上下）、美国加拿大（上下）、拉美、澳大利亚新西兰共十四卷；每篇小说一页，按作家分组。",
    },
    "sanxiaoshi": {
        "title": "3小时读懂系列", "author": "姜若木 编著", "children": ["sxs_zhou", "sxs_qin", "sxs_han", "sxs_sanguo", "sxs_jin", "sxs_nanbeichao", "sxs_tang", "sxs_song", "sxs_yuan", "sxs_ming", "sxs_qing"],
        "home_intro": "姜若木编著、京华出版社2011年出版的通俗历史读物，依朝代分册，从周朝、秦朝到清朝共十一册。",
        "intro": "“3小时读懂”系列是姜若木编著的“一目了然速读史”通俗历史读物，京华出版社2011年出版，这里收周朝、秦朝、汉朝、三国、晋朝、南北朝、唐朝、宋朝、元朝、明朝、清朝十一册。各册按章叙述一个朝代的兴亡，章内分小节，并有“点评”“相关链接”“人物小传”等栏目，书末多附文化成就和帝王年表。",
    },
    "zhongguoquanshi": {
        "title": "中国全史演义系列", "author": "大众文艺出版社 编", "children": ["qsyy_qianhan", "qsyy_houhan", "qsyy_liangjin", "qsyy_nanbeichao", "qsyy_tang", "qsyy_wudai", "qsyy_song", "qsyy_yuan", "qsyy_ming", "qsyy_qing", "qsyy_minguo", "qsyy_han_gy", "qsyy_sui_gw", "qsyy_tang_gy", "qsyy_ming_gw", "qsyy_qing_gy", "qsyy_qing_ms"],
        "home_intro": "大众文艺出版社“中国全史”丛书：蔡东藩的历代历史演义（前汉至民国），以及许啸天、徐哲身等的宫闱艳史、陆士谔《清朝秘史》，共十七部，上下册合为一书。",
        "intro": "“中国全史”是大众文艺出版社出版的历史演义丛书，收蔡东藩的《前汉》《后汉》《两晋》《南北朝》《唐代》《五代》《宋代》《元代》《明代》《清代》《民国》历史演义全书，以及《汉代宫廷艳史》《隋代宫闱史》《唐代宫廷艳史》《明代宫闱史》《清代宫廷艳史》《清朝秘史》。原书分上下（或上中下、一至四）册，这里把同一部书的各册合并为一书，按回目分页。",
    },
    "baibaizhong": {
        "title": "百年百种优秀中国文学图书", "author": "人民文学出版社 编", "children": ["bnbz_00", "bnbz_01", "bnbz_02", "bnbz_03", "bnbz_04", "bnbz_05", "bnbz_06", "bnbz_07", "bnbz_08", "bnbz_09", "bnbz_10", "bnbz_11", "bnbz_12", "bnbz_13", "bnbz_14", "bnbz_15", "bnbz_16", "bnbz_17", "bnbz_18", "bnbz_19", "bnbz_20", "bnbz_21", "bnbz_22", "bnbz_23", "bnbz_24", "bnbz_25", "bnbz_26", "bnbz_27", "bnbz_28", "bnbz_29", "bnbz_30", "bnbz_31", "bnbz_32", "bnbz_33", "bnbz_34", "bnbz_35", "bnbz_36", "bnbz_37", "bnbz_38", "bnbz_39", "bnbz_40", "bnbz_41", "bnbz_42", "bnbz_43", "bnbz_44", "bnbz_45", "bnbz_46", "bnbz_47", "bnbz_48", "bnbz_49", "bnbz_50", "bnbz_51", "bnbz_52", "bnbz_53", "bnbz_54", "bnbz_55", "bnbz_56", "bnbz_57", "bnbz_58", "bnbz_59", "bnbz_60", "bnbz_61", "bnbz_62", "bnbz_63", "bnbz_64", "bnbz_65", "bnbz_66", "bnbz_67", "bnbz_68", "bnbz_69", "bnbz_70", "lizicheng", "bnbz_73", "bnbz_74", "bnbz_75", "bnbz_76", "bnbz_77", "bnbz_78", "bnbz_79", "bnbz_80", "bnbz_81", "bnbz_82", "bnbz_83", "bnbz_84", "bnbz_85", "bnbz_86", "bnbz_87", "bnbz_88", "bnbz_89", "bnbz_90", "bnbz_91", "bnbz_92", "bnbz_93", "bnbz_94", "bnbz_95", "bnbz_96", "bnbz_97", "bnbz_98", "bnbz_99", "bnbz_100"],
        "labels": {"bnbz_00": "目录", "bnbz_01": "第1种", "bnbz_02": "第2种", "bnbz_03": "第3种", "bnbz_04": "第4种", "bnbz_05": "第5种", "bnbz_06": "第6种", "bnbz_07": "第7种", "bnbz_08": "第8种", "bnbz_09": "第9种", "bnbz_10": "第10种", "bnbz_11": "第11种", "bnbz_12": "第12种", "bnbz_13": "第13种", "bnbz_14": "第14种", "bnbz_15": "第15种", "bnbz_16": "第16种", "bnbz_17": "第17种", "bnbz_18": "第18种", "bnbz_19": "第19种", "bnbz_20": "第20种", "bnbz_21": "第21种", "bnbz_22": "第22种", "bnbz_23": "第23种", "bnbz_24": "第24种", "bnbz_25": "第25种", "bnbz_26": "第26种", "bnbz_27": "第27种", "bnbz_28": "第28种", "bnbz_29": "第29种", "bnbz_30": "第30种", "bnbz_31": "第31种", "bnbz_32": "第32种", "bnbz_33": "第33种", "bnbz_34": "第34种", "bnbz_35": "第35种", "bnbz_36": "第36种", "bnbz_37": "第37种", "bnbz_38": "第38种", "bnbz_39": "第39种", "bnbz_40": "第40种", "bnbz_41": "第41种", "bnbz_42": "第42种", "bnbz_43": "第43种", "bnbz_44": "第44种", "bnbz_45": "第45种", "bnbz_46": "第46种", "bnbz_47": "第47种", "bnbz_48": "第48种", "bnbz_49": "第49种", "bnbz_50": "第50种", "bnbz_51": "第51种", "bnbz_52": "第52种", "bnbz_53": "第53种", "bnbz_54": "第54种", "bnbz_55": "第55种", "bnbz_56": "第56种", "bnbz_57": "第57种", "bnbz_58": "第58种", "bnbz_59": "第59种", "bnbz_60": "第60种", "bnbz_61": "第61种", "bnbz_62": "第62种", "bnbz_63": "第63种", "bnbz_64": "第64种", "bnbz_65": "第65种", "bnbz_66": "第66种", "bnbz_67": "第67种", "bnbz_68": "第68种", "bnbz_69": "第69种", "bnbz_70": "第70种", "lizicheng": "第71种", "bnbz_73": "第73种", "bnbz_74": "第74种", "bnbz_75": "第75种", "bnbz_76": "第76种", "bnbz_77": "第77种", "bnbz_78": "第78种", "bnbz_79": "第79种", "bnbz_80": "第80种", "bnbz_81": "第81种", "bnbz_82": "第82种", "bnbz_83": "第83种", "bnbz_84": "第84种", "bnbz_85": "第85种", "bnbz_86": "第86种", "bnbz_87": "第87种", "bnbz_88": "第88种", "bnbz_89": "第89种", "bnbz_90": "第90种", "bnbz_91": "第91种", "bnbz_92": "第92种", "bnbz_93": "第93种", "bnbz_94": "第94种", "bnbz_95": "第95种", "bnbz_96": "第96种", "bnbz_97": "第97种", "bnbz_98": "第98种", "bnbz_99": "第99种", "bnbz_100": "第100种"},
        "home_intro": "二十世纪（1900—1999）中国文学百种优秀图书：从《官场现形记》《人境庐诗草》到《白鹿原》《尘埃落定》，另收该书目《百年百种优秀中国文学图书》一册；《李自成》七卷合为一项。",
        "intro": "“百年百种优秀中国文学图书”是人民文学出版社1999年前后组织评选的二十世纪（1900—1999）中国文学图书书目，选出小说、诗歌、散文、戏剧等一百种，由人民文学出版社、作家出版社、解放军文艺出版社、中国青年出版社等分别出版丛书本。这里收入各书据2000年前后丛书本（个别书为其他版本）的扫描件识别整理的全文，另收书目《百年百种优秀中国文学图书》一册（各书作者简介与版本概要，目录一项）；《李自成》七卷合为一书、《创业史》为全本，各占一项。下面按书目顺序排列。",
    },
    "lizicheng": {
        "title": "李自成", "author": "姚雪垠 著", "parent": "baibaizhong", "children": ["bnbz_71_1", "bnbz_71_2", "bnbz_71_3", "bnbz_71_4", "bnbz_71_5", "bnbz_71_6", "bnbz_71_7"],
        "home_intro": "姚雪垠的长篇历史小说，写明末农民战争与李自成的兴亡，共七卷，中国青年出版社、学习出版社2019年版。",
        "card_intro": "长篇历史小说，写明末农民战争：从崇祯十一年李自成潼关南原兵败写起，直到大顺军入北京、山海关之战与李自成殉难；共七卷。",
        "intro": "《李自成》是姚雪垠的长篇历史小说，以明末农民战争为主线，写李自成起义军的兴衰，也写明廷、清军与各路农民军的角力，共七卷：第一卷从崇祯十一年潼关南原大战写起，第七卷写1644年清军入关、山海关之战，直到李自成殉难与余部抗清。这里据2019年“新中国70年70部长篇小说典藏”版扫描件识别整理，按卷分册、按章分页。",
    },
    "zw100": {
        "title": "20世纪中文小说100强", "author": "亚洲周刊 评选", "children": ["zw100_01", "zw100_02", "zw100_03", "zw100_04", "zw100_05", "zw100_06", "zw100_07", "zw100_08", "zw100_09", "zw100_10", "zw100_11", "zw100_12", "zw100_13", "zw100_14", "zw100_15", "zw100_16", "zw100_17", "zw100_18", "zw100_19", "zw100_20", "zw100_21", "zw100_22", "zw100_23", "zw100_24", "zw100_25", "zw100_26", "zw100_27", "zw100_28", "zw100_29", "zw100_30", "zw100_31", "zw100_32", "zw100_33", "zw100_34", "zw100_35", "zw100_36", "zw100_37", "zw100_38", "zw100_39", "zw100_40", "zw100_41", "zw100_42", "zw100_43", "zw100_44", "zw100_45", "zw100_46", "zw100_47", "zw100_48", "zw100_49", "zw100_50", "zw100_51", "zw100_52", "zw100_53", "zw100_54", "zw100_55", "zw100_56", "zw100_57", "zw100_58", "zw100_59", "zw100_60", "zw100_61", "zw100_62", "zw100_63", "zw100_64", "zw100_65", "zw100_66", "zw100_67", "zw100_68", "zw100_69", "zw100_70", "zw100_71", "zw100_72", "zw100_73", "zw100_74", "zw100_75", "zw100_76", "zw100_77", "zw100_78", "zw100_79", "zw100_80", "zw100_81", "zw100_82", "zw100_83", "zw100_84", "zw100_85", "zw100_86", "zw100_87", "zw100_88", "zw100_89", "zw100_90", "zw100_91", "zw100_92", "zw100_93", "zw100_94", "zw100_95", "zw100_96", "zw100_97", "zw100_98", "zw100_99", "zw100_100"],
        "labels": {"zw100_01": "第1名", "zw100_02": "第2名", "zw100_03": "第3名", "zw100_04": "第4名", "zw100_05": "第5名", "zw100_06": "第6名", "zw100_07": "第7名", "zw100_08": "第8名", "zw100_09": "第9名", "zw100_10": "第10名", "zw100_11": "第11名", "zw100_12": "第12名", "zw100_13": "第13名", "zw100_14": "第14名", "zw100_15": "第15名", "zw100_16": "第16名", "zw100_17": "第17名", "zw100_18": "第18名", "zw100_19": "第19名", "zw100_20": "第20名", "zw100_21": "第21名", "zw100_22": "第22名", "zw100_23": "第23名", "zw100_24": "第24名", "zw100_25": "第25名", "zw100_26": "第26名", "zw100_27": "第27名", "zw100_28": "第28名", "zw100_29": "第29名", "zw100_30": "第30名", "zw100_31": "第31名", "zw100_32": "第32名", "zw100_33": "第33名", "zw100_34": "第34名", "zw100_35": "第35名", "zw100_36": "第36名", "zw100_37": "第37名", "zw100_38": "第38名", "zw100_39": "第39名", "zw100_40": "第40名", "zw100_41": "第41名", "zw100_42": "第42名", "zw100_43": "第43名", "zw100_44": "第44名", "zw100_45": "第45名", "zw100_46": "第46名", "zw100_47": "第47名", "zw100_48": "第48名", "zw100_49": "第49名", "zw100_50": "第50名", "zw100_51": "第51名", "zw100_52": "第52名", "zw100_53": "第53名", "zw100_54": "第54名", "zw100_55": "第55名", "zw100_56": "第56名", "zw100_57": "第57名", "zw100_58": "第58名", "zw100_59": "第59名", "zw100_60": "第60名", "zw100_61": "第61名", "zw100_62": "第62名", "zw100_63": "第63名", "zw100_64": "第64名", "zw100_65": "第65名", "zw100_66": "第66名", "zw100_67": "第67名", "zw100_68": "第68名", "zw100_69": "第69名", "zw100_70": "第70名", "zw100_71": "第71名", "zw100_72": "第72名", "zw100_73": "第73名", "zw100_74": "第74名", "zw100_75": "第75名", "zw100_76": "第76名", "zw100_77": "第77名", "zw100_78": "第78名", "zw100_79": "第79名", "zw100_80": "第80名", "zw100_81": "第81名", "zw100_82": "第82名", "zw100_83": "第83名", "zw100_84": "第84名", "zw100_85": "第85名", "zw100_86": "第86名", "zw100_87": "第87名", "zw100_88": "第88名", "zw100_89": "第89名", "zw100_90": "第90名", "zw100_91": "第91名", "zw100_92": "第92名", "zw100_93": "第93名", "zw100_94": "第94名", "zw100_95": "第95名", "zw100_96": "第96名", "zw100_97": "第97名", "zw100_98": "第98名", "zw100_99": "第99名", "zw100_100": "第100名"},
        "home_intro": "《亚洲周刊》1999年评选的“20世纪中文小说100强”：从鲁迅《呐喊》、沈从文《边城》到莫言、王安忆、阿城，含大陆、台湾、香港与海外华文作家；分卷之书合为一项。",
        "intro": "“20世纪中文小说100强”是《亚洲周刊》1999年邀集海内外学者评选的二十世纪中文小说榜单，按名次排列，涵盖大陆、台湾、香港及海外华文作家的长篇、中篇与短篇小说集。这里据扫描件识别整理各书全文（其中三十余种与“百年百种”重合，已另行复制）；《胡雪岩》《曾国藩》《台湾人三部曲》《蜀山剑侠传》《香港三部曲》《雍正皇帝》分册之书各占一项，点进去再看各册。",
    },
    "zw100_26": {
        "title": "胡雪岩", "author": "高阳 著", "parent": "zw100", "children": ["zw100_26_1", "zw100_26_2", "zw100_26_3"],
        "labels": {"zw100_26_1": "第一册", "zw100_26_2": "第二册", "zw100_26_3": "第三册"},
        "home_intro": "高阳的长篇历史小说，写清末杭州商人胡雪岩由钱庄学徒到红顶商人的起落，共三册，三联书店2006年版。",
        "card_intro": "长篇历史小说，写清末杭州商人胡雪岩从钱庄学徒做到红顶商人，以及他与官场、洋商、同业之间的周旋与最终败落；共三册。",
        "intro": "长篇历史小说，写清末杭州商人胡雪岩从钱庄学徒做到红顶商人，以及他与官场、洋商、同业之间的周旋与最终败落；共三册。这里依扫描件识别整理，各册各有目录页。",
    },
    "zw100_36": {
        "title": "曾国藩", "author": "唐浩明 著", "parent": "zw100", "children": ["zw100_36_1", "zw100_36_2", "zw100_36_3"],
        "labels": {"zw100_36_1": "上卷", "zw100_36_2": "中卷", "zw100_36_3": "下卷"},
        "home_intro": "唐浩明的长篇历史小说，写曾国藩一生的功过与心路，分上中下三卷，人民文学出版社版。",
        "card_intro": "长篇历史小说，写曾国藩从奔丧起兵、创湘军到晚年裁军、办洋务、津门教案，直至去世；分上中下三卷。",
        "intro": "长篇历史小说，写曾国藩从奔丧起兵、创湘军到晚年裁军、办洋务、津门教案，直至去世；分上中下三卷。这里依扫描件识别整理，各册各有目录页。",
    },
    "zw100_47": {
        "title": "台湾人三部曲", "author": "钟肇政 著", "parent": "zw100", "children": ["zw100_47_1", "zw100_47_2", "zw100_47_3"],
        "labels": {"zw100_47_1": "第一部", "zw100_47_2": "第二部", "zw100_47_3": "第三部"},
        "home_intro": "钟肇政的长篇系列，写日据时期台湾客家人一家数代的遭际与抗争，三部：沉沦、沧溟行、插天山之歌，广播出版社1983年版。",
        "card_intro": "台湾客家作家钟肇政的大河小说，写日据时期台湾客家人的抗日、觉醒与流亡；共三部：沉沦、沧溟行、插天山之歌。",
        "intro": "台湾客家作家钟肇政的大河小说，写日据时期台湾客家人的抗日、觉醒与流亡；共三部：沉沦、沧溟行、插天山之歌。这里依扫描件识别整理，各册各有目录页。",
    },
    "zw100_55": {
        "title": "蜀山剑侠传", "author": "还珠楼主 著", "parent": "zw100", "children": ["zw100_55_1", "zw100_55_2", "zw100_55_3", "zw100_55_4", "zw100_55_5", "zw100_55_6", "zw100_55_7", "zw100_55_8", "zw100_55_9", "zw100_55_10"],
        "labels": {"zw100_55_1": "第一卷", "zw100_55_2": "第二卷", "zw100_55_3": "第三卷", "zw100_55_4": "第四卷", "zw100_55_5": "第五卷", "zw100_55_6": "第六卷", "zw100_55_7": "第七卷", "zw100_55_8": "第八卷", "zw100_55_9": "第九卷", "zw100_55_10": "第十卷"},
        "home_intro": "还珠楼主的长篇武侠神怪小说，写峨眉、青城诸派剑仙斗法与修道，共十卷三百零九回，据《还珠楼主小说全集》。",
        "card_intro": "长篇武侠神怪小说，以峨眉派开山、剑仙斗法与降妖伏魔为主线展开，共十卷三百零九回，是民国武侠的代表作之一。",
        "intro": "长篇武侠神怪小说，以峨眉派开山、剑仙斗法与降妖伏魔为主线展开，共十卷三百零九回，是民国武侠的代表作之一。这里依扫描件识别整理，各册各有目录页。",
    },
    "zw100_60": {
        "title": "香港三部曲", "author": "施叔青 著", "parent": "zw100", "children": ["zw100_60_1", "zw100_60_2", "zw100_60_3"],
        "labels": {"zw100_60_1": "之一", "zw100_60_2": "之二", "zw100_60_3": "之三"},
        "home_intro": "施叔青以香港为题材的长篇三部曲：她名叫蝴蝶、遍山洋紫荆、寂寞云园，花城出版社1999年版。",
        "card_intro": "施叔青以一个东莞女子黄得云的一生，写香港从割让到回归前一百多年的殖民地历史；共三部。",
        "intro": "施叔青以一个东莞女子黄得云的一生，写香港从割让到回归前一百多年的殖民地历史；共三部。这里依扫描件识别整理，各册各有目录页。",
    },
    "zw100_100": {
        "title": "雍正皇帝", "author": "二月河 著", "parent": "zw100", "children": ["zw100_100_1", "zw100_100_2", "zw100_100_3"],
        "labels": {"zw100_100_1": "第一卷", "zw100_100_2": "第二卷", "zw100_100_3": "第三卷"},
        "home_intro": "二月河的长篇历史小说，写康熙末年九王夺嫡到雍正的崛起、新政与病逝，三卷：九王夺嫡、雕弓天狼、恨水东逝，长江文艺出版社版。",
        "card_intro": "长篇历史小说，写康熙晚年皇子争位、雍正登基、整饬吏治与新政，直到他去世；分三卷。",
        "intro": "长篇历史小说，写康熙晚年皇子争位、雍正登基、整饬吏治与新政，直到他去世；分三卷。这里依扫描件识别整理，各册各有目录页。",
    },
    "mingrenyishi": {
        "title": "中国名人轶事丛书", "author": "吴洪激 主编", "children": ["mrys_01", "mrys_02", "mrys_03", "mrys_04", "pusonglingchuanqi", "mrys_06", "mrys_07", "mrys_08", "mrys_09", "mrys_10", "mrys_11", "mrys_12", "mrys_13", "mrys_14", "mrys_15", "mrys_16", "mrys_17", "mrys_18", "mrys_19", "mrys_20"],
        "labels": {"mrys_01": "之一", "mrys_02": "之二", "mrys_03": "之三", "mrys_04": "之四", "pusonglingchuanqi": "之五", "mrys_06": "之六", "mrys_07": "之七", "mrys_08": "之八", "mrys_09": "之九", "mrys_10": "之十", "mrys_11": "之十一", "mrys_12": "之十二", "mrys_13": "之十三", "mrys_14": "之十四", "mrys_15": "之十五", "mrys_16": "之十六", "mrys_17": "之十七", "mrys_18": "之十八", "mrys_19": "之十九", "mrys_20": "之二十"},      # 各册在丛书中的序号，显示在目录卡片书名前；后续册数在这里补
        "home_intro": "吴洪激主编的传记丛书，搜集中国名人未经正史记载的稗类野史与佚事珍闻，为历史人物立传；共二十册，已全部收入。",
        "intro": "《中国名人轶事丛书》由吴洪激主编。据丛书出版缘由，所谓“轶事”，指未经史书记载而散失之事；丛书倡导广泛搜集中国名人的稗类野史、佚事珍闻，正史、野史兼容，用浅显的口语写成通俗易读的名人传奇，塑造有别于正史的人物形象。共二十册，现已全部收入。",
    },
    "zgldwwzj": {
        "title": "中国历代帝王传记", "author": "人民出版社 出版", "children": ["dwzj_01", "dwzj_02", "dwzj_03", "dwzj_04", "dwzj_05", "dwzj_06", "dwzj_07", "dwzj_08", "dwzj_09", "dwzj_10", "dwzj_11", "dwzj_12", "dwzj_13", "dwzj_14", "dwzj_15", "dwzj_16", "dwzj_17", "dwzj_18", "dwzj_19", "dwzj_20", "dwzj_21", "dwzj_22", "dwzj_23", "dwzj_24", "dwzj_25", "dwzj_26", "dwzj_27", "dwzj_28", "dwzj_29", "dwzj_30"],
        "labels": {"dwzj_01": "之一", "dwzj_02": "之二", "dwzj_03": "之三", "dwzj_04": "之四", "dwzj_05": "之五", "dwzj_06": "之六", "dwzj_07": "之七", "dwzj_08": "之八", "dwzj_09": "之九", "dwzj_10": "之十", "dwzj_11": "之十一", "dwzj_12": "之十二", "dwzj_13": "之十三", "dwzj_14": "之十四", "dwzj_15": "之十五", "dwzj_16": "之十六", "dwzj_17": "之十七", "dwzj_18": "之十八", "dwzj_19": "之十九", "dwzj_20": "之二十", "dwzj_21": "之二十一", "dwzj_22": "之二十二", "dwzj_23": "之二十三", "dwzj_24": "之二十四", "dwzj_25": "之二十五", "dwzj_26": "之二十六", "dwzj_27": "之二十七", "dwzj_28": "之二十八", "dwzj_29": "之二十九", "dwzj_30": "之三十"},
        "home_intro": "人民出版社“中国历代帝王传记”丛书，从秦始皇到光绪帝，每册一位帝王的评传；共三十册，已全部收入。",
        "intro": "《中国历代帝王传记》是人民出版社出版的丛书，三十册，按时代排列，依次为秦始皇、汉武帝、汉宣帝、王莽、刘秀、曹操、刘备、孙权、晋武帝、隋文帝、隋炀帝、唐高祖、唐太宗、武则天、唐玄宗、唐宪宗、宋太祖、成吉思汗、忽必烈、朱元璋、嘉靖、明成祖、明世宗、万历、崇祯、清太祖、康熙、乾隆、雍正、光绪各一传。各册作者、版次不同，见各书说明；据扫描件识别整理，尚未逐字校对。",
    },
}
COLLECTION_OF = {}
for _k, _c in COLLECTIONS.items():
    for _child in _c["children"]:
        if isinstance(_child, str):          # 条目也可以是 dict：尚未收入、只在目录里占位的卷册（见 build_collection）
            COLLECTION_OF[_child] = _k
# 目录里的书，书名不重复所在目录的名字：“世界短篇小说精品文库·中国卷”→“中国卷”（目录卡片、书的标题、页头都用短名）
for _child, _k in COLLECTION_OF.items():
    if _child in POETRY:
        _ct, _t = COLLECTIONS[_k]["title"], POETRY[_child]["title"]
        for _sep in ("·", "——", "："):
            if _t.startswith(_ct + _sep):
                _t = _t[len(_ct) + len(_sep):]
        if _t.endswith("（" + _ct + "）"):
            _t = _t[:-len(_ct) - 2]
        POETRY[_child]["title"] = _t
PARENT_CRUMBS = {}      # 书 slug → 它上面各层目录的面包屑（从外到内）；href 相对于 books/<书>/
for _child, _k in COLLECTION_OF.items():
    _chain, _cur = [], _k
    while _cur:
        _chain.append((COLLECTIONS[_cur]["title"], f"../{_cur}/index.html"))
        _cur = COLLECTIONS[_cur].get("parent")
    PARENT_CRUMBS[_child] = _chain[::-1]


def top_crumbs(slug, r):
    return [("现代文库", r + "index.html")] + PARENT_CRUMBS.get(slug, [])


INTRO_ED_CASE = {"mutianzi"}


def intro_html(slug):
    """目录页简介：维基文库标题下有介绍则用之，否则同首页简介；按换行分段。"""
    text = WIKI_INTRO.get(slug, {}).get("text") or BOOK_INTRO[slug]
    fmt = ed_plain if POETRY.get(slug, {}).get("original_only") else (lambda h: ed_html(h, [False]))  # 仅“只整理原文”的书去尖括号
    if slug in INTRO_ED_CASE:      # 简介里编者的“案：……”按语显示为小字灰体
        base = fmt
        fmt = lambda h: re.sub(r"( 案：.*)$", r'<span class="ed">\1</span>', base(h))
    out = "".join(f'<p class="intro">{fmt(esc(x))}</p>' for x in text.split("\n") if x.strip())
    # 全书题解（sources/<slug>/text/tijie）不另立页面，接在简介之后，每段以“主题。”领起
    path = text_dir(slug) / "tijie" / "01.txt"
    if path.exists():
        for para in parse_poems([path])[0]["intro"][:2]:       # 只留前两段，去掉“主题。”标题，并入简介
            head, sep, rest = para.partition("。")
            out += f'<p class="intro tijie">{esc(rest if sep else para)}</p>'
    for label, url, *shown in TIJIE_LINKS.get(slug, []):
        out += f'<p class="intro tijie"><strong>{esc(label)}：</strong><a href="{esc(url)}">{esc(shown[0] if shown else url)}</a></p>'
    return out


CIRC = re.compile(r"([\u2460-\u2473\u3251-\u325f]+)")
CIRC1 = re.compile(r"[\u2460-\u2473\u3251-\u325f]")
CIRC_LEAD = re.compile(r"^([\u2460-\u2473\u3251-\u325f])\s*")


def circ_num(c):
    """①→1 … ⑳→20，㉑→21 …"""
    return ord(c) - 0x2460 + 1 if c <= "\u2473" else ord(c) - 0x3251 + 21


def ed_html(h, state):
    """〈…〉是编者夹注：包进 .ed（小字灰色）；夹注跨句时在每句内各自闭合、续开。state 是长度 1 的列表，记录是否仍在夹注内。"""
    if "〈" not in h and "〉" not in h and not state[0]:
        return h
    out = ['<span class="ed">'] if state[0] else []
    prev = ""
    for c in h:       # state[0] 是夹注嵌套深度（〈…〈…〉…〉 里层不另开 span）
        pc, prev = prev, c
        if c == "〈" and pc == "■":     # “■〈…〉”是原站对缺字的造字描述，不是夹注，照字面显示
            out.append(c)
        elif c == "〈":
            if not state[0]:
                out.append('<span class="ed">')
            out.append('<i class="br">〈</i>'); state[0] = int(state[0]) + 1       # 尖括号留在文本里（保持原文），但不显示
        elif c == "〉" and state[0]:
            out.append('<i class="br">〉</i>'); state[0] = int(state[0]) - 1
            if not state[0]:
                out.append("</span>")
        else:
            out.append(c)
    if state[0]:
        out.append("</span>")
    return "".join(out)


def ed_plain(h):
    """标题、目录、简介里的〈…〉小注：去掉尖括号，只留小字灰体。"""
    return ed_html(h, [False]).replace("〈", "").replace("〉", "")


def title_h(t):
    """标题（目录条目、页标题）：转义后，〈…〉小注去掉尖括号、显示为小字灰体。"""
    return ed_plain(esc(t))


def poem_orig(text):
    out = []
    for i, part in enumerate(CIRC.split(esc(text))):
        out.append(f"<sup>{part}</sup>" if i % 2 else part.replace("/", "<br>"))
    return "".join(out)


def parse_poems(paths):
    sections = []
    cur = None
    for path in paths:
        for ln in path.read_text(encoding="utf8").splitlines():
            ln = ln.rstrip()
            if not ln.strip():
                continue
            if ln.startswith("# "):
                cur = {"title": ln[2:].strip(), "intro": [], "chunks": []}
                sections.append(cur)
            elif ln.startswith("题解："):
                cur["intro"].append(ln[3:].strip())
            elif ln.startswith("原："):
                if "||" in ln:
                    o, t = (x.strip() for x in ln[2:].split("||", 1))
                else:
                    o, t = ln[2:].strip(), None
                cur["chunks"].append({"o": o, "t": t, "notes": []})
            elif ln.startswith("引："):      # 独立成段的引文：整段缩进，与正文区分
                cur["chunks"].append({"o": ln[2:].strip(), "t": None, "quote": True, "notes": []})
            elif ln.startswith("小题："):      # 篇内小标题：页内黑体显示，不进目录
                cur["chunks"].append({"o": ln[3:].strip(), "t": None, "subh": True, "notes": []})
            elif ln.startswith("诗："):
                if "||" in ln:      # 带白话的诗行：居中显示，逐句悬浮白话
                    o, t = (x.strip() for x in ln[2:].split("||", 1))
                    cur["chunks"].append({"o": o, "t": t, "verse": True, "notes": []})
                else:
                    cur["chunks"].append({"o": ln[2:].strip(), "t": None, "verse": True, "notes": []})
            elif ln.startswith("图片："):      # 插图：图片：文件名｜说明（文件放在 sources/<书>/img/，构建时复制到 books/<书>/img/）
                fn, _, cap = ln[3:].partition("｜")
                cur["chunks"].append({"img": fn.strip(), "cap": cap.strip(), "tbl": None, "notes": []})
            elif ln.startswith("图题："):
                cur["chunks"].append({"o": ln[3:], "t": None, "diagram": True, "notes": []})
            elif ln.startswith("图行："):
                last = cur["chunks"][-1]
                assert last.get("diagram"), (path, "图行没有图题")
                last["o"] += "\n" + ln[3:]
            elif ln.startswith("表题："):
                cur["chunks"].append({"tbl": {"cap": ln[3:].strip(), "head": None, "rows": []}, "notes": []})
            elif ln.startswith("表头："):
                last = cur["chunks"][-1] if cur["chunks"] else None
                if last and "tbl" in last and last["tbl"]["head"] is None and not last["tbl"]["rows"]:
                    last["tbl"]["head"] = ln[3:].split("｜")
                else:
                    cur["chunks"].append({"tbl": {"cap": "", "head": ln[3:].split("｜"), "rows": []}, "notes": []})
            elif ln.startswith("表行："):
                if not cur["chunks"] or "tbl" not in cur["chunks"][-1]:      # 无题无头的表：由首行表行开表
                    cur["chunks"].append({"tbl": {"cap": "", "head": None, "rows": []}, "notes": []})
                cur["chunks"][-1]["tbl"]["rows"].append(ln[3:].split("｜"))
            elif ln.startswith("注原："):      # 照录原站注释：一行一条，不再拆分
                cur["chunks"][-1]["notes"].append(ln[3:].strip())
            elif ln.startswith("注："):
                cur["chunks"][-1]["notes"].extend(split_notes(ln[2:].strip()))
            else:
                raise ValueError(f"{path}: 无法解析：{ln}")
    return sections


YEAR_LEAD = re.compile(r"^((?:宋|金)?(?:徽宗|钦宗|高宗|孝宗|光宗|宁宗)?(?:宣和|靖康|建炎|绍兴|隆兴|乾道|淳熙|绍熙|庆元|嘉泰|开禧|嘉定)?(?:[一二三四五六七八九十]+|元)年(?:[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]?)?)")      # 瓯北诗话·陆放翁年谱的纪年
DRAMA = re.compile(r"(〔[^〕]*〕|【[^】]*】)")
# 只有题解与注释、不设白话的书（原文本身是白话或半白话）
NOTES_ONLY = set()
STAGE_BOOKS = set()
# 科白、脚色用圆括号标注的剧本（桃花扇，以及维基文库上一批元杂剧、六十种曲）：括号内同样显示为小字灰体
PAREN_STAGE_BOOKS = set()
# 姑妄言：行内批语【…】
GUJIN_COMMENT = re.compile(r"(〔[^〕]*〕)")      # 古今笑（原名古今谭概）：各部小序“〔子犹曰：……〕”
GUWANG_BATCH = re.compile(r"(【[^】]*】)")
# 花月痕：〔曲牌〕、（科白）以及“《金缕曲》一阕云”式的词牌
HUAYUE_DRAMA = re.compile(r"(〔[^〕]*〕|\([^()]*\)|（[^（）]*）|《[^》]{2,6}》(?=词?一?[阕首]|词云|词曰))")
PEACH_DRAMA = re.compile(r"(〔[^〕]*〕|【[^】]*】|\([^()]*\)|（[^（）]*）)")
ERKE_STAGE = re.compile(r"(〈（[^〉]*）〉|〔[^〕]*〕|【[^】]*】)")
PEACH_TUNES = {"鹧鸪天", "皂罗袍"}
WESTERN_STAGE = re.compile(r"扮|科|(?:云|唱|下|上|上开|上去|念|念曰|白|了|坐|叫|起发)$")
WESTERN_STAGE_EXTRA = {"洁叫了，住", "红见仆人", "见夫人", "歌曰"}


def _verse_like(o):
    return len(o) >= 8 and "“" not in o and "”" not in o and all(len(x) <= 9 for x in re.split(r"[，。！？；、]", o))


def _lyric_like(o):
    """曲词：分句平均不超过 9 字。"""
    parts = [x for x in re.split(r"[，。！？；、]", o) if x]
    return len(o) >= 8 and len(parts) >= 3 and sum(map(len, parts)) / len(parts) <= 9


def hyh_verse(o, prev_poem=False):
    """花月痕：书中的诗多以“…”引出，首行带引号，通用的 is_poem 认不全。整段是五言或七言诗句（至少两句，或紧接在诗行之后）才居中。"""
    t = o.strip().lstrip("“‘").rstrip("”’")
    if not 5 <= len(t) <= 64 or re.search(r"[“”：（）〔〕]", t):
        return False
    clauses = [x for x in re.split(r"[，。！？；、]", t) if x]
    return (len(clauses) >= 2 or prev_poem) and all(len(x) in (5, 7) for x in clauses)


def is_poem(o, prev, prev_poem=False, nxt=""):
    """红楼梦等：诗词曲联在原文里没有单独标记。以“/”分行的短行段落，紧接在“念道：”“联云：”“正是：”等引语之后的无引号短段，
    紧接在诗行之后的无引号短段，以及曲牌名（短标题，后面紧跟曲词），视为诗歌（含对联、曲），页面居中。“下回分解”之类的回末套语不算。"""
    segs = o.split("/")
    if len(segs) > 1:
        if "下回" in o or re.search(r"[道曰笑说][：:]“", o):
            return False
        return max(len(re.sub(r"\s*[—―]+.*$", "", x)) for x in segs) <= 40
    if len(o) <= 10 and not re.search(r"[，。！？；：“”、]", o) and nxt and "/" not in nxt and _lyric_like(nxt):
        return True    # 曲牌名
    if prev_poem and len(o) <= 200 and not re.search(r"却说|且说|话说|看官|只见|当下", o) and _lyric_like(o) and len(prev) <= 10 and not re.search(r"[，。！？；：“”、]", prev):
        return True    # 曲牌名之后的曲词
    if len(o) >= 60 or "“" in o or "”" in o or "下回" in o or "且听" in o:
        return False
    if prev and re.search(r"(诗|词|曰|云|歌|赞|联|道|是|如|念|唱)[：:—]+$", prev):
        return True
    return prev_poem and bool(re.search(r"[，。！？；]$", o)) and all(len(x) in (5, 7) or "兮" in x for x in re.split(r"[，。！？；]", o) if x)


def _verse_seg(x):
    return (len(x) <= 40 and re.search(r"[，。！？；]$", x) and not re.search(r"[“”‘’「」『』：]", x)
            and "下回" not in x and all(4 <= len(y) <= 9 for y in re.split(r"[，。！？；]", x) if y))


def split_poem_runs(o):
    """正文里夹着的整行诗（连续两行以上，如回首诗、回末对联）：返回 [(是否诗, 文本), ...]；没有则 None。"""
    segs = o.split("/")
    flags = [bool(_verse_seg(x)) for x in segs]
    out, i = [], 0
    while i < len(segs):
        j = i
        while j < len(segs) and flags[j] == flags[i]:
            j += 1
        out.append([flags[i] and j - i >= 2, "/".join(segs[i:j])])
        i = j
    merged = []
    for isp, t in out:
        if merged and merged[-1][0] == isp:
            merged[-1][1] += "/" + t
        else:
            merged.append([isp, t])
    return merged if any(m[0] for m in merged) and len(merged) > 1 else None


_ORPHAN = re.compile(r"[\s…⋯□.。)）」』’”〉：；，、！？\]〕]*")


def sent_units(text):
    """切句；只剩标点、省略号或缺字符的残片，并入上一句（与 split_pairs 的配对一致）。"""
    sents = []
    for s in split_sents(text):
        if sents and _ORPHAN.fullmatch(s):
            sents[-1] += s
        else:
            sents.append(s)
    return sents


def drama_html(text, stage_book=None):
    out = []
    pattern = GUJIN_COMMENT if stage_book == "gujintangai" else GUWANG_BATCH if stage_book == "guwangyan" else HUAYUE_DRAMA if stage_book == "huayuehen" else PEACH_DRAMA if stage_book in PAREN_STAGE_BOOKS else {"erke": ERKE_STAGE}.get(stage_book, DRAMA)
    for i, part in enumerate(pattern.split(text)):
        if i % 2:
            label = part[1:-1].strip()
            tune = part.startswith("【") or (stage_book == "erke" and part.startswith("〔"))
            if stage_book == "xixiangji" and tune:
                tune = not (WESTERN_STAGE.search(label) or label in WESTERN_STAGE_EXTRA)
            elif stage_book in ("guwangyan", "gujintangai"):      # 行内批语、小序整体为小字灰体
                tune = False
            elif stage_book == "huayuehen":      # 书中穿插的曲：〔曲牌〕为曲牌，（…）为科白
                tune = part.startswith(("〔", "《"))
            elif stage_book == "taohuashan":
                tune = tune or label in PEACH_TUNES or bool(re.fullmatch(r"鼓词[一二三四五六七八九十]+", label))
            cls = "cp" if tune else "sd"
            label_html = esc(part).replace("/", "<br>") if stage_book else esc(part)
            if stage_book == "gujintangai":      # 〔〕留在文本里（保持原文），但不显示
                label_html = f'<i class="br">〔</i>{esc(part[1:-1])}<i class="br">〕</i>'
            out.append(f'<span class="{cls}">{label_html}</span>')
        else:
            out.append(esc(part).replace("/", "<br>"))
    return "".join(out)


def circ_sup(h, on):
    """原站正文里的圆圈数字注号（①②…）显示为上标。"""
    return CIRC1.sub(lambda m: f'<sup class="n" data-n="{circ_num(m.group())}"></sup>', h) if on else h


def table_html(t):
    def cell(tag, c):
        return f"<{tag}>" + "<br>".join(esc(x) for x in c.split("／")) + f"</{tag}>"
    head = ""
    if t["head"]:
        head = "<thead><tr>" + "".join(cell("th", c) for c in t["head"]) + "</tr></thead>"
    body = "".join("<tr>" + "".join(cell("td", c) for c in r) + "</tr>" for r in t["rows"])
    cap = f"<h4 class=\"tcap\">{esc(t['cap'])}</h4>" if t["cap"] else ""
    return f'{cap}<div class="biao-wrap"><table class="biao{" biao-n" if len(t["rows"][0] if t["rows"] else []) >= 10 else ""}">{head}<tbody>{body}</tbody></table></div>'


toc_written = set()
_N = "[0-9０-９一二三四五六七八九十百零〇两]"
_UNIT = {"部分": "部"}
_SUB_FIRST = re.compile(rf"^第{_N}+(部分|[部编卷篇集辑章回话讲课节幕场段])")
_SUB_LEAD = re.compile(rf"^([卷部编篇]){_N}+")
_SUB_PAREN = re.compile(rf"^[（(]\s*(?:{_N}+|[IVXLivxl]+)\s*[）)]")
_SUB_NUMBERED = re.compile(rf"^({_N}+|[IVXLivxl]+)(?:[、．.]|\s|$)")


def sub_kind(t):
    """标题的“样式”：第#章、第#部、一（中文序号）、1（阿拉伯序号）……；没有编号的标题归为 u。"""
    m = _SUB_FIRST.match(t)
    if m:
        return "第#" + _UNIT.get(m.group(1), m.group(1))
    m = _SUB_LEAD.match(t)
    if m:
        return m.group(1) + "#"
    if _SUB_PAREN.match(t):      # （一）（二）（1）（2）：各自是“一、”“1.”之下的一级
        return "pa" if re.match(r"^[（(]\s*[0-9０-９]", t) else "pc"
    if t[:1] in "「『":      # 「特立独行」这类带引号的小标题：归为一类，挂在前面的无编号标题之下
        return "q"
    m = _SUB_NUMBERED.match(t)
    if m:
        c = m.group(1)[0]
        return "ar" if c in "0123456789０１２３４５６７８９" else "ro" if c in "IVXLivxl" else "cn"
    return "u"


def sub_pure(t):
    return bool(re.fullmatch(rf"(?:{_N}+|[IVXLivxl]+)[、．.]?", t))


_PART_KINDS = {"第#部", "第#编", "第#卷", "第#篇", "卷#", "部#", "编#", "篇#"}
_TAIL_TITLE = re.compile(r"^(?:结语|结论|后记|跋|附录|尾声|致谢|余论|代跋|译后记|注释|参考文献|索引|关于|作者|译者|编者|出版说明|年表|年谱|附)")


_COMPOUND = re.compile(rf"^(第{_N}+(?:部分|[部编卷篇集辑])|尾声|序幕|终曲)\s*(第{_N}+(?:部分|[部编卷篇集辑章回话讲课节幕场段]).*)$")


def split_compound(items):
    """“第一部 第一章”“第一卷 第一部”这类双层编号的标题拆成两级：前一半（第一部）只在首次出现时写一次，
    其后只写后一半（第一章）。items 与 sub_toc_html 的相同，返回拆开后的新列表。"""
    out, prev = [], None
    for k, h, t in items:
        m = _COMPOUND.match(t)
        if not m or m.group(1) == m.group(2)[:len(m.group(1))]:
            out.append((k, h, t))
            if not sub_pure(t):      # 夹在中间的单纯序号（一、二……）不打断“同一部”
                prev = None
            continue
        head, rest = m.group(1), m.group(2)
        if head != prev:
            out.append((k, esc(head), head))
            prev = head
        out.append((k, h.replace(esc(head), "", 1).lstrip(" 　") or esc(rest), rest))
    return out


_BOOKEND = re.compile(r"^(?:序章|终章|楔子|尾章)(?:[\s　]|$)")
_FRONT_TITLE = re.compile(r"(?:序|前言|引言|导言|导论|导读|说明|题记|代序|自序|译序|译者序|跋|后记)$")


def infer_sub_depths(titles):
    """按各节标题出现的先后推导每个标题的层级（返回与 titles 等长的列表）：新样式出现时，作为前一个样式的下一级；
    出现过的样式再出现，回到它那一级。无编号标题通常是顶层（序、后记等）；
    但出现在“第N部分”之类分部标题之后的无编号标题，是该部的下一级，直到下一个分部或结语、附录等篇末部分；
    紧跟在无编号标题后的单纯序号（一、二、三）才作它的下一级。"""
    depth, stack, part, out, last_u = {}, [], None, [], ""
    kinds = {sub_kind(t) for t in titles}
    chap = next((k for k in ("第#章", "第#回") if k in kinds), None)
    for t in titles:
        k = sub_kind(t)
        if k == "u" and chap and _BOOKEND.match(t):      # “序章”“终章”与各章并列
            k = chap
        if k == "u":
            if part and not _TAIL_TITLE.match(t):
                out.append(depth[part] + 1)
                continue
            stack, part, last_u = ["u"], None, t
            depth.setdefault("u", 1)
            out.append(1)
            continue
        if k in stack:
            del stack[stack.index(k) + 1:]
        else:
            if stack and stack[-1] == "u" and ((not sub_pure(t) and k not in ("q", "ar")) or _FRONT_TITLE.search(last_u)):      # “译本序”之后的一、二、三是正文章节，不是序的下一级
                stack = []
            stack.append(k)
        depth.setdefault(k, len(stack))
        out.append(depth[k])
        if k in _PART_KINDS:
            part = k
    return out


def sub_toc_html(items, numeric):
    """左侧目录里当前页的小目录。items=[(节序号, 显示html, 原标题)]。
    层级由 infer_sub_depths 按本页各节标题的先后顺序推出（一个目录页常是独立的一部书，不跨页推）；每深一层缩进一级、字号再小一级；
    全是数字或没有层级的小目录仍按原来的平铺。"""
    flat = (f'<ul class="sub{" num" if numeric else ""}">' + "".join(f'<li><a href="#e{k}">{h}</a></li>' for k, h, _t in items) + "</ul>")
    if numeric:
        return flat
    items = split_compound(items)
    ds = infer_sub_depths([t for _k, _h, t in items])
    rank = {d: i + 1 for i, d in enumerate(sorted(set(ds)))}      # 本页只用到的层级，压成连续的 1、2、3…
    root, stack = [], []
    for (k, h, t), d in zip(items, ds):
        node = {"k": k, "h": h, "n": sub_pure(t), "d": rank[d], "c": []}
        while stack and stack[-1]["d"] >= node["d"]:
            stack.pop()
        (stack[-1]["c"] if stack else root).append(node)
        stack.append(node)

    def li(x):
        return f'<li><a href="#e{x["k"]}">{x["h"]}</a>' + (render(x["c"], "lv") if x["c"] else "") + "</li>"

    def render(nodes, cls):
        if nodes and all(x["n"] and not x["c"] for x in nodes):
            return f'<ul class="{"sub num" if cls == "sub" else "num"}">' + "".join(li(x) for x in nodes) + "</ul>"
        out, run = [], []

        def flush():
            if run:      # 连续的单纯序号（一、二、三……）排成一行行的格子，不竖排
                out.append('<li class="numrow"><ul class="num">' + "".join(li(x) for x in run) + "</ul></li>")
                run.clear()
        for x in nodes:
            if x["n"] and not x["c"]:
                run.append(x)
            else:
                flush()
                out.append(li(x))
        flush()
        return f'<ul class="{cls}">' + "".join(out) + "</ul>"
    return render(root, "sub")


TOC_JS = """(function(){var D=__DATA__;var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
"""


def overlay_notes(bslug, slug, secs):
    """白话小说（只有原文的几十部）的自撰题解与注释：sources/<书>/notes/<页>.json = {"题解": "…", "注": ["词语：解释", ...]}。
    每条注挂到原文里含该词语的段（从上一条所在段起往后找，找不到再从头找），所以注的顺序最好随原文顺序。"""
    f = ROOT / "sources" / bslug / "notes" / f"{slug}.json"
    if not f.exists():
        return
    d = json.loads(f.read_text(encoding="utf8"))
    guide = [g.strip() for g in d.get("题解", "").split("\n") if g.strip()]
    assert guide, (bslug, slug, "缺题解")
    secs[0]["intro"].extend(guide)
    chunks = [c for s_ in secs for c in s_["chunks"] if "tbl" not in c]
    i = 0
    for note in d.get("注", []):
        word = note.split("：", 1)[0].strip() if "：" in note else ""
        assert word, (bslug, slug, "注格式应为“词语：解释”", note[:20])
        for k in list(range(i, len(chunks))) + list(range(0, i)):
            if word in chunks[k]["o"].replace("/", ""):
                chunks[k]["notes"].extend(split_notes(note.strip()))
                i = k
                break
        else:
            raise AssertionError((bslug, slug, "注的词语不在本回原文里", word))


def overlay_gloss(bslug, slug, secs):
    """给只有原文页的书叠加逐句白话：sources/<书>/gloss/<页>__<起始段号>.json = {"start": 起始段号, "白话": ["句白话¦句白话", ...]}，
    每个元素对应该页第 start+k 个原文段（段序同 tools/gloss_book.py show 所列），段内每个以。！？；结束的原文句对应一句，¦ 分隔。"""
    d = ROOT / "sources" / bslug / "gloss"
    files = sorted(d.glob(f"{slug}__*.json")) + ([d / f"{slug}.json"] if (d / f"{slug}.json").exists() else [])
    if not files:
        return
    chunks = [c for s_ in secs for c in s_["chunks"] if "tbl" not in c and not c.get("subh")]      # 篇内小标题不配白话
    for f in files:
        data = json.loads(f.read_text(encoding="utf8"))
        start = data.get("start", 0)
        for k, tr in enumerate(data["白话"]):
            c = chunks[start + k]
            sents, parts = split_sents(c["o"]), tr.split("¦")
            assert len(parts) == len(sents) and all(x.strip() for x in parts), (bslug, slug, start + k, "句数", len(sents), len(parts))
            # 段末孤立的“……”等残片会被 split_pairs 并入上一句，此类段退回整段悬浮，不算错
            assert [o for o, _t in split_pairs(c["o"], tr)] == sents or _ORPHAN.fullmatch(sents[-1]), (bslug, slug, start + k, "会退回整段悬浮")
            c["t"] = tr


def build_poetry(bslug, spec):
    r = "../../"
    base = text_dir(bslug)
    btitle = spec["title"]
    pages = []
    for slug, title in spec["pages"]:
        if slug is None:
            pages.append((None, title, []))
            continue
        files = sorted((base / slug).glob("*.txt")) if (base / slug).exists() else []
        pages.append((slug, title, files))
    avail = [i for i, (_, _, f) in enumerate(pages) if f]
    cells, total = [], 0
    skip_dup = None
    for i, (slug, title, files) in enumerate(pages):
        if slug is None:
            wide = ' style="grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get("wide_index") else ""
            nxt = pages[i + 1] if i + 1 < len(pages) else None
            if nxt and nxt[0] and nxt[1] == title and nxt[2]:       # 编名页与分组标题同名：分组标题本身链到该页，不再重复一条目录
                cells.append(f'</ul><h3 class="grp"><a href="{nxt[0]}.html">{esc(title)}</a></h3><ul class="vols"{wide}>')
                skip_dup = nxt[0]
            else:
                cells.append(f'</ul><h3 class="grp">{esc(title)}</h3><ul class="vols"{wide}>')
            continue
        if not files:
            status = "阙" if slug in spec.get("missing_slugs", ()) else "亡" if slug in spec.get("lost_slugs", ()) else "待整理"
            cells.append(f'<li class="todo"><span>{esc(title)}<small>{status}</small></span></li>')
            continue
        secs = parse_poems(files)
        overlay_notes(bslug, slug, secs)
        overlay_gloss(bslug, slug, secs)
        stage_book = bslug if bslug in STAGE_BOOKS and (bslug != "taohuashan" or slug.startswith("p")) else None
        if (bslug, slug) == ("erke", "040"):
            stage_book = bslug
        paragraph_style = "dr" if stage_book or not spec.get("prose") else ({"huayuehen": "nv sdi", "guwangyan": "nv gwy", "gujintangai": "nv sdi"}.get(bslug, "nv"))
        dstyle = stage_book or (bslug if bslug in ("huayuehen", "guwangyan", "gujintangai") else None)      # 花月痕：正文里穿插的曲牌、科白也显示为小字灰体
        nchunk = sum(1 for s in secs for c in s["chunks"] if "tbl" not in c)
        total += len(secs) if spec.get("count_entries") else nchunk
        cnt = (spec["count"](secs) if "count" in spec else
               (None if spec.get("no_count") else (len(secs), spec.get("unit2", spec.get("unit", "节")))))
        small = f"<small>{cnt[0]}{cnt[1]}</small>" if cnt and cnt[0] > 1 else ""
        index_label = spec.get("page_options", {}).get(slug, {}).get("index_label")
        if index_label:
            small = f"<small>{esc(index_label)}</small>"
        if slug == skip_dup:
            skip_dup = None
        else:
            cells.append(f'<li class="ok"><a href="{slug}.html">{title_h(title)}{small}</a></li>')
        uid = 0
        body_secs = []
        for si, sec in enumerate(secs, 1):
            parts = [f'<section class="entry" id="e{si}">']
            multi = len(secs) > 1 or bool(spec.get("sub_single"))      # 选本：卷内只有一篇也列子目录条目、正文加子标题
            parts.append(f'<h3>{ed_plain(esc(sec["title"]))}</h3>' if multi and sec["title"] != title and not (bslug == "gujintangai" and sec["title"] == "正文") else "")
            entry_source = spec.get("section_sources", {}).get(slug, {}).get(sec["title"])
            if entry_source:
                label = esc(entry_source.get("label", "维基文库"))
                revision = entry_source.get("revision")
                version = f"（修订版本 {esc(revision)}）" if revision else ""
                credit = f'；原文据<a href="{esc(entry_source["url"])}">{label}</a>{version}'
                if is_wiki_source(entry_source["url"]):
                    credit = f'<span hidden>{credit}</span>'
                parts.append(f'<p class="hint source-note">原署／材料归属：{esc(entry_source["author"])}{credit}。</p>')
            if sec["intro"]:
                uid += 1
                items = "".join(f"<p>{esc(x)}</p>" for x in sec["intro"])
                parts.append(
                    f'<button class="note-btn" type="button" aria-expanded="false" aria-controls="n{uid}">'
                    f'<span class="caret">▸</span> 题解</button><div class="notes intro-box" id="n{uid}" hidden>{items}</div>')
            prev_o, prev_poem = "", False
            ed_state = [False]
            held_cn = []          # 花月痕：曲牌段的注释，并入随后的曲词段
            held_cn_open = False   # 正处在“科白/曲牌 → 曲词”的连排中
            chunks_ = sec["chunks"]
            for ci, ch in enumerate(chunks_):
                if ch.get("img"):
                    _cap = ch.get("cap") or ""
                    parts.append(f'<figure class="fig"><a href="img/{esc(ch["img"])}" target="_blank" rel="noopener"><img src="img/{esc(ch["img"])}" alt="{esc(_cap)}" loading="lazy" decoding="async"></a>' + (f'<figcaption>{esc(_cap)}</figcaption>' if _cap else "") + '</figure>')
                    continue
                if "tbl" in ch:
                    parts.append(table_html(ch["tbl"]))
                    continue
                if ch.get("diagram"):
                    parts.append(f'<pre class="source-diagram" style="max-width:100%;overflow-x:auto">{esc(ch["o"])}</pre>')
                    continue
                if ch.get("subh"):      # 篇内小标题：与节标题同样式，不进目录
                    parts.append(f'<h3 class="subh" id="e{si}h{ci}">{ed_plain(esc(ch["o"]))}</h3>')
                    continue
                chunk_start = len(parts)
                _tune = lambda c: "o" in c and bool(re.fullmatch(r"〔[^〕]*〕", c["o"].strip()))
                _stage = lambda c: "o" in c and bool(re.fullmatch(r"（[^）]*）", c["o"].strip()))
                # 花月痕：（科白）+〔曲牌〕+曲词 视作同一行：前两者靠左、曲词接其后，注号连续、注释合成一组
                lead_tune = bslug == "huayuehen" and (_tune(ch) or (_stage(ch) and ci + 1 < len(chunks_) and _tune(chunks_[ci + 1])))
                follow_tune = bslug == "huayuehen" and not lead_tune and bool(held_cn_open)
                pg = spec.get("ping_paras", {}).get(slug, 0)
                pg = pg if isinstance(pg, list) else [0, pg]
                pstyle = paragraph_style + (" ping" if pg[0] <= ci < pg[0] + pg[1] else "") + (" tl" if lead_tune else " tn" if follow_tune else "")      # 花月痕：曲牌靠左，曲词接在其后      # 姑妄言：回前卷评，小字灰体
                src_marks = bool(spec.get("source_markers"))
                if src_marks:
                    anchors, chunk_notes = [], ch["notes"]
                else:
                    anchors, chunk_notes = anchor_notes([ch["o"]], ch["notes"])
                at = [a[1] for a in anchors if a is not None]
                tail = sum(1 for a in anchors if a is None)
                is_p = ch.get("verse") or bool(bslug in ("huayuehen", "chanzhenyishi") and hyh_verse(ch["o"], prev_poem)) or bool(bslug != "huayuehen" and spec.get("center_poems") and ch["t"] is None and is_poem(ch["o"], prev_o, prev_poem, chunks_[ci + 1]["o"] if ci + 1 < len(chunks_) and "o" in chunks_[ci + 1] else ""))
                poem = (" poem cen" if bslug in ("taohuashan", "classic_list", "yinshuici", "taoyuanmingji") else " poem") if is_p else ""
                prev_o, prev_poem = ch["o"], is_p
                if ch["t"] is None:
                    runs = split_poem_runs(ch["o"]) if spec.get("center_poems") and not poem else None
                    if runs:
                        pos = 0
                        for ri, (isp, txt) in enumerate(runs):
                            end = pos + len(txt)
                            ins = [max(q - pos, 0) for q in at if q <= end]
                            at = [q for q in at if q > end]
                            body = drama_html(mark_text(txt, ins), dstyle)
                            if ri == len(runs) - 1:
                                body += NOTE_MARK * tail
                            parts.append(f'<p class="v {pstyle}{" poem" if isp else ""}">{circ_sup(body, src_marks)}</p>')
                            pos = end + 1
                    else:
                        body = drama_html(mark_text(ch["o"], at), dstyle)
                        if spec.get("ed_notes"):
                            body = ed_html(body, ed_state)
                        body += NOTE_MARK * tail
                        parts.append(f'<p class="v {pstyle}{poem}{" quote" if ch.get("quote") else ""}">{circ_sup(body, src_marks)}</p>')
                else:
                  spans = ""
                  pairs = marked_pairs(ch["o"], ch["t"], at)
                  if pairs is None:        # 极少数对不齐：该段注释记到段末
                      tail += len(at)
                      pairs = split_pairs(ch["o"], ch["t"])
                  if spec.get("unaligned_translation_details") and not has_sentence_pairs(ch):
                      parts.append(f'<p class="v nv">{drama_html(ch["o"])}</p>'
                                   f'<details class="translation-draft"><summary>段落白话</summary>'
                                   f'<p>{esc(ch["t"])}</p></details>')
                      pairs = []
                  if spec.get("strict_pairs"):
                      original_sents = sent_units(ch["o"])
                      if (len(original_sents) != len(ch["t"].split("¦"))
                              or [o.replace(NOTE_MARK, "") for o, _t in pairs] != original_sents):
                          raise ValueError(f"{bslug}/{slug}: 原文与白话必须逐句对应，不能整段回退")
                  year_bold = bslug == "oubeishihua" and sec["title"] == "陆放翁年谱"      # 年谱：每条开头的年份加粗
                  for pi_, (o2, t2) in enumerate(pairs):
                      if o2.startswith("/"):
                          spans += "<br>"
                          o2 = o2[1:]
                      shown = drama_html(o2, dstyle) if dstyle else poem_orig(o2)      # 戏曲：科白、曲牌在悬浮句内也显示为小字灰体
                      if year_bold and pi_ == 0:
                          shown = YEAR_LEAD.sub(lambda m_: f'<b class="yr">{m_.group(1)}</b>', shown, count=1)
                      spans += f'<span class="s" tabindex="0" data-t="{esc(t2)}">{ed_html(shown, ed_state)}</span>'
                  if pairs:
                      spans += NOTE_MARK * tail
                      label = ch["o"].strip() if bslug == "hanfeizi" else ""
                      if bslug == "guanzi" and re.fullmatch(r"右[^，。；：！？]{1,12}", ch["o"].strip()):
                          parts.append(f'<p class="v end-marker">{spans}</p>')
                      elif label == "右经":
                          parts.append(f'<p class="hf-end-marker">{spans}</p>')
                      elif re.fullmatch(r"说[一二三四五六七八九十]+", label):
                          parts.append(f'<h3 class="hf-example-heading">{spans}</h3>')
                      elif bslug in ("wulinjiushi", "changwuzhi", "yuanye"):      # 地名/条目名单列一行加粗，其后的解释缩进，分清层次
                          is_name = len(ch["o"]) <= (12 if bslug == "wulinjiushi" else 14) and not re.search(r"[。，；：！？“”]" if bslug != "wulinjiushi" else r"[。，；：！？、（“]", ch["o"])
                          parts.append(f'<p class="v {"wl-n" if is_name else "wl-d"}">{spans}</p>')
                      elif ch.get("verse"):
                          parts.append(f'<p class="v {pstyle}{poem}">{spans}</p>')
                      else:
                          parts.append(f'<p class="v">{spans}</p>')
                if lead_tune and not held_cn_open:          # 连排的科白/曲牌/曲词放进同一个块，与上下段分开
                    parts.insert(chunk_start, '<div class="tchain">')
                num = 1 + (len(held_cn) if (lead_tune or follow_tune) and held_cn_open else 0)      # 连排各段视作一段，注号接着排
                for k in range(chunk_start, len(parts)):
                    parts[k], num = number_marks(parts[k], num)
                if lead_tune:
                    held_cn = held_cn + list(chunk_notes)
                    held_cn_open = True
                    chunk_notes = []
                elif follow_tune:
                    chunk_notes = held_cn + list(chunk_notes)
                    held_cn, held_cn_open = [], False
                    parts.append("</div>")
                if chunk_notes:
                    uid += 1
                    if src_marks:     # 原站注释前的圆圈数字改为纯数字序号（无序号的补充说明不编号）
                        li = ""
                        for n in chunk_notes:
                            m = CIRC_LEAD.match(n)
                            li += f'<li data-n="{circ_num(m.group(1))}">{esc(n[m.end():])}</li>' if m else f"<li>{esc(n)}</li>"
                    else:
                        li = "".join(f"<li>{esc(n)}</li>" for n in chunk_notes)
                    note_html = (
                        f'<button class="note-btn" type="button" aria-expanded="false" aria-controls="n{uid}">'
                        f'<span class="caret">▸</span> 注释（{len(chunk_notes)}）</button><ul class="notes plain{" src" if src_marks else ""}" id="n{uid}" hidden>{li}</ul>')
                    parts.append(note_html)
            if held_cn_open:
                parts.append("</div>")
            if si == len(secs) and spec.get("page_tails", {}).get(slug):      # 页末另起一行的附注/链接
                parts.append(spec["page_tails"][slug])
            parts.append("</section>")
            body_secs.append("\n".join(x for x in parts if x))
        single = bool(spec.get("single_page")) and len(pages) == 1     # 只有一个目录条目：书的首页直接就是阅读页
        toc = ""
        if spec.get("side_toc", True):
            # 全书总目录每本书只存一份 toc.js，页面里只留空位、本页的小目录和当前页文件名，由 toc.js 在页面里填入（省下每页重复的整份目录）
            data, sub = [], ""
            for sl, tt, page_files in pages:
                if sl is None:
                    data.append(["g", tt])
                elif sl == slug:
                    if spec.get("sub_toc", True):
                        labels = spec.get("sub_labels", {}).get(slug)
                        subs = [(k, s_) for k, s_ in enumerate(secs, 1) if not (s_["title"] == title and (not s_["chunks"] or spec.get("skip_lead_toc"))) and not (bslug == "gujintangai" and s_["title"] == "正文") and not (spec.get("sub_single") and s_["title"] == title)]
                        numeric = (sum(1 for _k, s_ in subs if s_["title"].isdigit()) * 2 > len(subs) and not spec.get("sub_vertical")
                                   and not any(s_["title"].startswith("第") for _k, s_ in subs))      # 有“第N章”时序号作下一级
                        items = []
                        for k, s_ in subs:
                            items.append((k, ed_plain(esc(labels[k - 1] if labels and k - 1 < len(labels) else s_["title"])), s_["title"]))
                            for ci_, c_ in enumerate(s_["chunks"]):      # 篇内带编号的小标题（一、二、（一）、第一章……）也进目录
                                if c_.get("subh") and sub_kind(c_["o"]) != "u":
                                    items.append((f"{k}h{ci_}", ed_plain(esc(c_["o"])), c_["o"]))
                        if len(items) >= (1 if spec.get("sub_single") else 2):
                            sub = sub_toc_html(items, numeric)
                    data.append(["l", ("index" if single else sl) + ".html", title_h(tt)])
                    cur_entry = data[-1]
                elif page_files:
                    data.append(["l", f"{sl}.html", title_h(tt)])
                else:
                    status = "阙" if sl in spec.get("missing_slugs", ()) else "亡" if sl in spec.get("lost_slugs", ()) else "待整理"
                    data.append(["x", f"{tt}（{status}）"])
            toc_ver = hashlib.md5(json.dumps(data, ensure_ascii=False).encode("utf8")).hexdigest()[:8]      # 目录内容变了就换一个版本号，避免浏览器沿用旧 toc.js
            if bslug not in toc_written:
                toc_written.add(bslug)
                (BOOKS_OUT / bslug).mkdir(parents=True, exist_ok=True)
                (BOOKS_OUT / bslug / "toc.js").write_text(TOC_JS.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":"))), encoding="utf8")
            toc = (f'<details class="toc side bk" open data-cur="{"index" if single else slug}.html"><summary>总目录</summary><ul></ul>'
                   f'<template>{sub}</template><noscript><p><a href="index.html">全书目录</a></p></noscript></details>'
                   f'<script src="toc.js?v={toc_ver}"></script>')
            if spec.get("own_toc"):      # 丛书里每页是一本书：每本书单独一个目录下拉框，只列本书自己的目录（不把全丛书的书名都列进来）
                toc = (f'<details class="toc side bk" open data-cur="{slug}.html"><summary>目录</summary>'
                       f'<ul><li class="cur"><a href="{cur_entry[1]}" aria-current="page">{cur_entry[2]}</a>{sub}</li></ul></details>')
            if single and not sub:      # 全书只有一页、页内又无小目录：左侧不放只有一条的总目录
                toc = ""
        elif secs:
            tocs = [(k, s) for k, s in enumerate(secs, 1) if not (s["title"] == title and not s["chunks"])]
            numeric = sum(1 for _k, s in tocs if s["title"].isdigit()) * 2 > len(tocs)
            if numeric:
                toc = ('<details class="toc" open><summary>本页目录</summary><ul class="num">'
                       + "".join(f'<li><a href="#e{k}">{esc(s["title"])}</a></li>' for k, s in tocs)
                       + "</ul></details>")
            else:
                toc = ('<details class="toc" open><summary>本页目录</summary><ol>'
                       + "".join(f'<li><a href="#e{k}">{esc(s["title"])}</a></li>' for k, s in tocs)
                       + "</ol></details>")
        prev_i = max([j for j in avail if j < i], default=None)
        next_i = min([j for j in avail if j > i], default=None)
        prev_h = (f'<a href="{pages[prev_i][0]}.html">← {esc(pages[prev_i][1])}</a>' if prev_i is not None
                  else '<span class="off">&nbsp;</span>')
        next_h = (f'<a href="{pages[next_i][0]}.html">{esc(pages[next_i][1])} →</a>' if next_i is not None
                  else '<span class="off">&nbsp;</span>')
        source = spec.get("page_sources", {}).get(slug)
        page_options = spec.get("page_options", {}).get(slug, {})
        revision_note = f'（修订版本 {esc(source["revision"])}）' if source and source.get("revision") else ""
        source_note = (f'{esc(source.get("prefix", "原文据"))}<a href="{esc(source["url"])}">{esc(source.get("label", "维基文库"))}</a>整理{revision_note}；{esc(source.get("after", ""))}'
                       if source else ("本页题解为编者自撰；" if slug == "tijie" and bslug in ("xixiangji", "xiyouji", "shuihuzhuan", "sanguoyanyi", "roupotuan", "zuozhuan") else "原文依所标明底本整理；"))
        if spec.get("omit_source_credit"):
            source_note = ""
        elif source and is_wiki_source(source["url"]):
            source_note = f'<span hidden>{source_note}</span>'
        if page_options.get("no_tip", spec.get("no_tip")):
            hint = ""
            foot_text = "注释为编者自撰，仅供辅助阅读，以原文为准。"
            if spec.get("original_only"):
                hint = "原文阅读版；白话与注释待整理。条目编号为整理者所加。"
                foot_text = spec.get("original_footer", "保留原站校勘记及缺文标记；尚未据影印本逐字校勘。")
        else:
            hint = ""
            foot_text = "白话译文、注释、题解为编者自撰，仅供辅助阅读，以原文为准。"
        if bslug in NOTES_ONLY:
            hint, foot_text = "", "注释、题解为编者自撰，仅供辅助阅读，以原文为准。"
        hint = page_options.get("reading_hint", spec.get("reading_hint", hint))
        foot_text = page_options.get("footer", foot_text)
        if single:
            head = f"""{crumbs(top_crumbs(bslug, r) + [(btitle, None)])}
<h1>{esc(btitle)}<small>{esc(spec["author"])}</small></h1>
{intro_html(bslug)}"""
            pager = ""
        else:
            head = f"""{crumbs(top_crumbs(bslug, r) + [(btitle, "index.html"), (title.replace("〈", "").replace("〉", ""), None)])}
<h1>{title_h(title)}<small>{esc(btitle)}</small>{('<small>' + esc(spec["page_authors"][slug]) + '</small>') if spec.get("page_authors", {}).get(slug) else ""}</h1>"""
            pager = f'<nav class="pager">{prev_h}<a href="index.html">目录</a>{next_h}</nav>'
        body = f"""<header class="top">
{head}
{f'<p class="hint">{hint}</p>' if hint else ""}
</header>
<main class="reading-layout{"" if toc else " solo"}">
{toc}
<div class="reading-content">
{chr(10).join(body_secs)}
{pager}
</div>
</main>
<div id="tip" role="tooltip" hidden></div>
<footer>{source_note}{foot_text}</footer>"""
        out = BOOKS_OUT / bslug / ("index.html" if single else f"{slug}.html")
        out.parent.mkdir(parents=True, exist_ok=True)
        _img_src = ROOT / "sources" / bslug / "img"
        if _img_src.is_dir() and bslug not in _IMG_DONE:      # 书里的插图（图片：行）：每次构建同步一遍
            import shutil
            _IMG_DONE.add(bslug)
            shutil.copytree(_img_src, BOOKS_OUT / bslug / "img", dirs_exist_ok=True)
        out.write_text(page(btitle if single else f'{title.replace("〈", "").replace("〉", "")}·{btitle}', body, r, True), encoding="utf8")
        if single and (BOOKS_OUT / bslug / f"{slug}.html").exists():
            (BOOKS_OUT / bslug / f"{slug}.html").unlink()
    if spec.get("single_page") and len(pages) == 1:
        return total
    intro_credit = ""
    if WIKI_INTRO.get(bslug, {}).get("verbatim") and not spec.get("omit_source_credit"):
        url = esc(WIKI_INTRO[bslug]["url"])
        visibility = "" if spec.get("visible_intro_credit") else " hidden"
        label = "简介据维基文库" if spec.get("visible_intro_credit") else "维基文库"
        intro_credit = (f'<span{visibility}> · <a href="{url}">{label}</a> · '
                        '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a></span>')
    entry_search = entry_empty = entry_script = ""
    if spec.get("entry_search"):       # 目录页内的篇目搜索框（只过滤本页的篇目，不跳转）
        entry_search = (f'<div class="book-search" role="search" aria-label="搜索篇目">\n<label for="entry-search">搜索篇名或作者</label>\n'
                        '<div class="search-row"><input type="search" id="entry-search" placeholder="例如：赤壁、苏轼、赋" autocomplete="off" '
                        'aria-controls="entry-list"><button type="button" id="entry-clear">清空</button></div>\n'
                        '<p class="search-status" id="entry-status" role="status" aria-live="polite"></p>\n</div>\n')
        entry_empty = '<p class="search-empty" id="entry-empty" hidden>没有找到匹配的篇目，请换个关键词。</p>'
        entry_script = '<script src="../../assets/entry-search.js" defer></script>'
    body = f"""<header class="top">
{crumbs(top_crumbs(bslug, "../../") + [(btitle, None)])}
<h1>{esc(btitle)}<small>{esc(spec["author"])}</small></h1>
{intro_html(bslug)}
</header>
<main>{entry_search}<section class="part"><ul class="vols"{' id="entry-list"' if spec.get('entry_search') else ''}{' style="grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get('wide_index') else ''}>{"".join(cells)}</ul>{entry_empty}</section>{entry_script}</main>
<footer>{esc(spec.get("index_footer", f'已整理 {total} {spec.get("summary_unit", "节")}。'))}{intro_credit}</footer>"""
    (BOOKS_OUT / bslug).mkdir(parents=True, exist_ok=True)
    (BOOKS_OUT / bslug / "index.html").write_text(page(btitle, body, "../../"), encoding="utf8")
    for old_slug, target in spec.get("page_redirects", {}).items():
        redirect = f'<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="refresh" content="0; url={esc(target)}"><link rel="canonical" href="{esc(target)}"><title>{esc(btitle)}·合并阅读</title></head><body><h1>合并阅读</h1><p>本篇已合入统一阅读页：<a href="{esc(target)}">打开本篇</a></p></body></html>'
        (BOOKS_OUT / bslug / (old_slug + ".html")).write_text(redirect, encoding="utf8")
    return total


# 书名首字的拼音首字母，供首页字母索引使用；新增书目若首字不在表内，build 会报错提醒补充。
INITIAL = {"历": "L", "中": "Z", "宋": "S", "李": "L", "张": "Z", "红": "H", "蒲": "P", "二": "E", "佛": "F", "哥": "G", "献": "X", "九": "J", "聆": "L", "论": "L", "马": "M", "名": "M", "暮": "M", "人": "R", "三": "S", "肖": "X", "遇": "Y", "左": "Z", "大": "D", "劳": "L", "百": "B", "3": "S", "世": "S", "俄": "E", "托": "T", "现": "X", "那": "N", "马": "M", "国": "G", "王": "W", "吴": "W", "中": "Z", "甲": "J", "汉": "H", "红": "H"}
INITIAL.setdefault("道", "D")
INITIAL.setdefault("走", "Z")
INITIAL.setdefault("谎", "H")
INITIAL.setdefault("笔", "B")
INITIAL.setdefault("狱", "Y")
INITIAL.setdefault("灵", "L")
INITIAL.setdefault("伪", "W")
INITIAL.setdefault("隆", "L")
INITIAL.setdefault("菲", "F")
INITIAL.setdefault("羊", "Y")
INITIAL.setdefault("米", "M")
INITIAL.setdefault("空", "K")
INITIAL.setdefault("漂", "P")
INITIAL.setdefault("泰", "T")
INITIAL.setdefault("月", "Y")
INITIAL.setdefault("山", "S")
INITIAL.setdefault("密", "M")
INITIAL.setdefault("图", "T")
INITIAL.setdefault("伊", "Y")
INITIAL.setdefault("于", "Y")
INITIAL.setdefault("贵", "G")
INITIAL.setdefault("西", "X")
INITIAL.setdefault("英", "Y")
INITIAL.setdefault("毛", "M")
INITIAL.setdefault("总", "Z")
INITIAL.setdefault("巨", "J")
INITIAL.setdefault("寻", "X")
INITIAL.setdefault("天", "T")
INITIAL.setdefault("在", "Z")
INITIAL.setdefault("刀", "D")
INITIAL.setdefault("兰", "L")
INITIAL.setdefault("作", "Z")
INITIAL.setdefault("书", "S")
INITIAL.setdefault("生", "S")
INITIAL.setdefault("果", "G")
INITIAL.setdefault("狐", "H")
INITIAL.setdefault("猎", "L")
INITIAL.setdefault("了", "L")
INITIAL.setdefault("青", "Q")
INITIAL.setdefault("蛤", "H")
INITIAL.setdefault("农", "N")
INITIAL.setdefault("普", "P")
INITIAL.setdefault("黑", "H")
INITIAL.setdefault("阿", "A")
INITIAL.setdefault("蒙", "M")
INITIAL.setdefault("玛", "M")
INITIAL.setdefault("浪", "L")
INITIAL.setdefault("暴", "B")
INITIAL.setdefault("昂", "A")
INITIAL.setdefault("恶", "E")
INITIAL.setdefault("布", "B")
INITIAL.setdefault("基", "J")
INITIAL.setdefault("加", "J")
INITIAL.setdefault("侠", "X")
INITIAL.setdefault("雾", "W")
INITIAL.setdefault("董", "D")
INITIAL.setdefault("巴", "B")
INITIAL.setdefault("老", "L")
INITIAL.setdefault("尼", "N")
INITIAL.setdefault("奥", "A")
INITIAL.setdefault("匹", "P")
INITIAL.setdefault("博", "B")
INITIAL.setdefault("狄", "Z")
INITIAL.setdefault("游", "Y")
INITIAL.setdefault("意", "Y")
INITIAL.setdefault("德", "D")
INITIAL.setdefault("远", "Y")
INITIAL.setdefault("双", "S")
INITIAL.setdefault("小", "X")
INITIAL.setdefault("艰", "J")
INITIAL.setdefault("荒", "H")
INITIAL.setdefault("圣", "S")
INITIAL.setdefault("1", "Y")
INITIAL.setdefault("美", "M")
INITIAL.setdefault("人", "R")
INITIAL.setdefault("川", "C")
INITIAL.setdefault("波", "B")
INITIAL.setdefault("芥", "J")
INITIAL.setdefault("太", "T")
INITIAL.setdefault("岛", "D")
INITIAL.setdefault("安", "A")
INITIAL.setdefault("渡", "D")
INITIAL.setdefault("田", "T")
INITIAL.setdefault("永", "Y")
INITIAL.setdefault("森", "S")
INITIAL.setdefault("林", "L")
INITIAL.setdefault("王", "W")
INITIAL.setdefault("莫", "M")
INITIAL.setdefault("鲁", "L")
INITIAL.setdefault("萨", "S")
INITIAL.setdefault("七", "Q")
INITIAL.setdefault("理", "L")
INITIAL.setdefault("金", "J")
INITIAL.setdefault("一", "Y")
INITIAL.setdefault("乱", "L")
INITIAL.setdefault("光", "G")
INITIAL.setdefault("乾", "Q")
INITIAL.setdefault("清", "Q")
INITIAL.setdefault("崇", "C")
INITIAL.setdefault("万", "W")
INITIAL.setdefault("嘉", "J")
INITIAL.setdefault("朱", "Z")
INITIAL.setdefault("忽", "H")
INITIAL.setdefault("成", "C")
INITIAL.setdefault("武", "W")
INITIAL.setdefault("唐", "T")
INITIAL.setdefault("隋", "S")
INITIAL.setdefault("晋", "J")
INITIAL.setdefault("孙", "S")
INITIAL.setdefault("曹", "C")
INITIAL.setdefault("刘", "L")
INITIAL.setdefault("秦", "Q")
INITIAL.setdefault("苏", "S")
INITIAL.setdefault("乞", "Q")
INITIAL.setdefault("目", "M")
INITIAL.setdefault("积", "J")
INITIAL.setdefault("等", "D")
INITIAL.setdefault("诗", "S")
INITIAL.setdefault("话", "H")
INITIAL.setdefault("司", "S")
INITIAL.setdefault("明", "M")
INITIAL.setdefault("通", "T")
INITIAL.setdefault("魏", "W")
INITIAL.setdefault("认", "R")
INITIAL.setdefault("科", "K")
INITIAL.setdefault("知", "Z")
INITIAL.setdefault("法", "F")
INITIAL.setdefault("康", "K")
INITIAL.setdefault("监", "J")
INITIAL.setdefault("新", "X")
INITIAL.setdefault("财", "C")
INITIAL.setdefault("文", "W")
INITIAL.setdefault("2", "E")
INITIAL.setdefault("冈", "G")
INITIAL.setdefault("尹", "Y")
INITIAL.setdefault("古", "G")
INITIAL.setdefault("北", "B")
INITIAL.setdefault("林", "L")
INITIAL.setdefault("活", "H")
INITIAL.setdefault("将", "J")
INITIAL.setdefault("喜", "X")
INITIAL.setdefault("四", "S")
INITIAL.setdefault("白", "B")
INITIAL.setdefault("窗", "C")
INITIAL.setdefault("楚", "C")
INITIAL.setdefault("杀", "S")
INITIAL.setdefault("霸", "B")
INITIAL.setdefault("妻", "Q")
INITIAL.setdefault("赖", "L")
INITIAL.setdefault("弃", "Q")
INITIAL.setdefault("狗", "G")
INITIAL.setdefault("沉", "C")
INITIAL.setdefault("未", "W")
INITIAL.setdefault("酒", "J")
INITIAL.setdefault("地", "D")
INITIAL.setdefault("风", "F")
INITIAL.setdefault("蓝", "L")
INITIAL.setdefault("桑", "S")
INITIAL.setdefault("春", "C")
INITIAL.setdefault("京", "J")
INITIAL.setdefault("香", "X")
INITIAL.setdefault("玉", "Y")
INITIAL.setdefault("组", "Z")
INITIAL.setdefault("浮", "F")
INITIAL.setdefault("又", "Y")
INITIAL.setdefault("蜀", "S")
INITIAL.setdefault("铁", "T")
INITIAL.setdefault("受", "S")
INITIAL.setdefault("我", "W")
INITIAL.setdefault("荷", "H")
INITIAL.setdefault("旋", "X")
INITIAL.setdefault("洗", "X")
INITIAL.setdefault("台", "T")
INITIAL.setdefault("星", "X")
INITIAL.setdefault("旧", "J")
INITIAL.setdefault("南", "N")
INITIAL.setdefault("艳", "Y")
INITIAL.setdefault("狂", "K")
INITIAL.setdefault("黄", "H")
INITIAL.setdefault("吉", "J")
INITIAL.setdefault("长", "C")
INITIAL.setdefault("原", "Y")
INITIAL.setdefault("曾", "Z")
INITIAL.setdefault("异", "Y")
INITIAL.setdefault("碧", "B")
INITIAL.setdefault("惹", "R")
INITIAL.setdefault("鹿", "L")
INITIAL.setdefault("莎", "S")
INITIAL.setdefault("射", "S")
INITIAL.setdefault("儿", "E")
INITIAL.setdefault("胡", "H")
INITIAL.setdefault("半", "B")
INITIAL.setdefault("亚", "Y")
INITIAL.setdefault("马", "M")
INITIAL.setdefault("勃", "B")
INITIAL.setdefault("卡", "K")
INITIAL.setdefault("名", "M")
INITIAL.setdefault("余", "Y")
INITIAL.setdefault("寒", "H")
INITIAL.setdefault("雍", "Y")
INITIAL.setdefault("东", "D")
INITIAL.setdefault("村", "C")
INITIAL.setdefault("夏", "X")


def build_collection(slug):
    """多级目录页（三言二拍 → 三言/二拍 → 各书）：简介 + 下一级条目的卡片。"""
    c = COLLECTIONS[slug]
    cards = []
    for k0 in c["children"]:
        k = DUP_OF.get(k0, k0) if not isinstance(k0, dict) else k0
        if isinstance(k, dict):              # 占位条目：目录里列出，但还没有内容，不带链接
            tag = f'<span class="vol">{esc(k["label"])}</span>' if k.get("label") else ""
            cards.append(f'<li class="pending"><div>{tag}<strong>{esc(k["title"])}</strong><span>{esc(k["author"])}</span><p>{esc(k["intro"])}</p></div></li>')
            continue
        if k in COLLECTIONS:
            title, author, intro = COLLECTIONS[k]["title"], COLLECTIONS[k]["author"], COLLECTIONS[k]["card_intro"]
        else:
            title, author, intro = POETRY[k]["title"], POETRY[k]["author"], BOOK_INTRO[k]
            for sep in ("·", "——", "："):        # 卡片标题不重复所在目录的名字：“世界短篇小说精品文库·中国卷”→“中国卷”
                if title.startswith(c["title"] + sep):
                    title = title[len(c["title"]) + len(sep):]
            if title.endswith("（" + c["title"] + "）"):
                title = title[:-len(c["title"]) - 2]
        vol = c.get("labels", {}).get(k0)
        tag = f'<span class="vol">{esc(vol)}</span>' if vol else ""
        cards.append(f'<li><a href="../{k}/index.html">{tag}<strong>{esc(title)}</strong><span>{esc(author)}</span><p>{esc(intro)}</p></a></li>')
    body = f"""<header class="top">
{crumbs([("现代文库", "../../index.html")] + PARENT_CRUMBS.get(slug, []) + [(c["title"], None)])}
<h1>{esc(c["title"])}<small>{esc(c["author"])}</small></h1>
<p class="intro">{esc(c["intro"])}</p>
</header>
<main><ul class="books">{"".join(cards)}</ul></main>
<footer>本页简介为编者自撰。</footer>"""
    (BOOKS_OUT / slug).mkdir(parents=True, exist_ok=True)
    (BOOKS_OUT / slug / "index.html").write_text(page(c["title"], body, "../../"), encoding="utf8")


def build_home():
    def card(href, b):
        first = b["title"].lstrip("《")[0]
        if first.isascii() and first.isdigit():      # 书名以阿拉伯数字开头的归“0-9”
            letter = "0-9"
        else:
            assert first in INITIAL, f"首页字母索引缺少“{first}”的拼音首字母（build.py INITIAL）"
            letter = INITIAL[first]
        return (f'<li data-letter="{letter}"><a href="books/{href}/index.html"><strong>{esc(b["title"])}</strong>'
                f'<span>{esc(b["author"])}</span><p>{esc(b["intro"])}</p></a></li>')
    cards = ("".join(card(b["slug"], b) for b in BOOKS) + "".join(card(k, v) for k, v in POETRY.items() if k not in COLLECTION_OF)
             + "".join(card(k, dict(c, intro=c["home_intro"])) for k, c in COLLECTIONS.items() if "parent" not in c))
    letters = "".join(f'<button type="button" class="letter" data-letter="{c}" aria-pressed="false">{c}</button>'
                      for c in ["0-9"] + list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    body = f"""<header class="top"><h1>现代文库<small>现代著作的整理本</small></h1></header>
<main>
<div class="book-search" role="search" aria-label="搜索书籍">
<label for="book-search">搜索书名、作者或简介</label>
<div class="search-row"><input type="search" id="book-search" placeholder="例如：亡国、帝王、李祖德" autocomplete="off" aria-controls="book-list"><button type="button" id="search-clear">清空</button></div>
<div class="letters" id="letter-bar" role="group" aria-label="按书名首字拼音首字母浏览">{letters}</div>
<p class="search-status" id="search-status" role="status" aria-live="polite"></p>
</div>
<ul class="books" id="book-list">{cards}</ul>
<nav class="pager" id="pager" aria-label="分页"></nav>
<p class="search-empty" id="search-empty" hidden>没有找到匹配的书籍，请换个关键词。</p>
<script src="assets/search.js?v={_hl.md5((ROOT / "assets" / "search.js").read_bytes()).hexdigest()[:8]}" defer></script>
</main>"""
    (ROOT / "index.html").write_text(page("现代文库", body, ""), encoding="utf8")


if __name__ == "__main__":
    for b in BOOKS:
        build_book(b)
    for _k, _v in POETRY.items():
        build_poetry(_k, _v)
    for _k in COLLECTIONS:
        build_collection(_k)
    build_home()
    print("done", dict(ANCHOR_STATS))
