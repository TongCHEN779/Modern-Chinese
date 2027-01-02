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
    at = getattr(note, "pos", None)
    if at is not None:                  # “注号：”已从原文里的注号得到位置
        return 0, at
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
BOOK_PAGES |= {"dulasizuopinji", "alice_walker"}
BOOK_PAGES |= {"wangshuo_zuopin", "macfarlane_zuopin", "kapuscinski_zuopin", "amado_zuopin", "calvino_zuopin", "llosa_zuopin"}
BOOK_PAGES |= {"ertonghua", "dumas", "gogol", "maugham", "dickens", "wilde", "maupassant", "moliere"}
BOOK_PAGES |= {k for k in ("yuhuazuopinji", "wangxiaobozuopinji", "moyanzuopinji", "maerkesizuopinji", "mishimazuopinji",
                           "murakamizuopinji", "kawabatayasunarizuopinji", "jiechuanlongzhijiezuopinji", "natsumesosekizuopinji", "daoqitengcunzuopinji", "anbugongfangzuopinji",
                           "dubianchunyizuopinji",
                           "tianshanhuadaizuopinji",
                           "yongjinghefengzuopinji",
                           "senouwaizuopinji",
                           "linfumeizizuopinji",
                           "taizaizhizuopinji", "higashinozuopinji")}

POETRY = {
    "lvsimian_qinhanshi": _annotated_scan_spec("lvsimian_qinhanshi", "秦汉史", "吕思勉 著"),
    "lvsimian_lixue": _annotated_scan_spec("lvsimian_lixue", "理学纲要", "吕思勉 著"),
    "yezi_xiaoshuo": _scan_spec("yezi_xiaoshuo", "叶紫小说经典", "叶紫 著"),
    "yezi_sanwen": _scan_spec("yezi_sanwen", "叶紫散文", "叶紫 著"),
    "linhuixiang_wenhuarenlei": _annotated_scan_spec("linhuixiang_wenhuarenlei", "文化人类学", "林惠祥 著"),
    "yeqi_chaoshengzhe": _scan_spec("yeqi_chaoshengzhe", "朝圣者的灵魂", "［爱尔兰］叶芝 著，王家新 编选，裘小龙、王家新等 译"),
    "sanxiajian": _scan_spec("sanxiajian", "三侠剑", "张杰鑫 著"),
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
    "nobel_1949": _scan_spec("nobel_1949", "我弥留之际", "［美］威廉·福克纳 著，李文俊 译"),
    "nobel_1948": _scan_spec("nobel_1948", "四个四重奏", "［英］托·斯·艾略特 著，裘小龙 译"),
    "nobel_1947": _scan_spec("nobel_1947", "田园交响曲", "［法］安德烈·纪德 著，李玉民 译"),
    "nobel_1946": _scan_spec("nobel_1946", "荒原狼", "［德］赫尔曼·黑塞 著，姜乙 译"),
    "nobel_1945": _scan_spec("nobel_1945", "柔情", "［智利］加·米斯特拉尔 著，赵振江、陈孟 译"),
    "nobel_1944b": _scan_spec("nobel_1944b", "漫长的旅行", "［丹麦］约翰内斯·延森 著，林桦 译"),
    "nobel_1944a": _scan_spec("nobel_1944a", "希默兰的故事", "［丹麦］约翰内斯·延森 著，张梦真 译"),
    "nobel_1939": _scan_spec("nobel_1939", "少女西丽亚", "［芬兰］弗兰斯·埃米尔·西兰帕 著"),
    "nobel_1938": _scan_spec("nobel_1938", "大地", "［美］赛珍珠 著，王逢振 等译"),
    "nobel_1937": _scan_spec("nobel_1937", "蒂博一家", "［法］马丹·杜伽尔 著，郑克鲁 译"),
    "nobel_1936b": _scan_spec("nobel_1936b", "奥尼尔集（1932—1943）", "［美］尤金·奥尼尔 著，汪义群、梅绍武、屠珍、龙文佩、王德明、申慧辉 译"),
    "nobel_1936a": _scan_spec("nobel_1936a", "天边外", "［美］尤金·奥尼尔 著，荒芜 译"),
    "nobel_1934": _scan_spec("nobel_1934", "六个寻找剧作家的角色", "［意］皮兰德娄 著，吴喆 译"),
    "nobel_1933": _scan_spec("nobel_1933", "米嘉之恋", "［俄］蒲宁 著，王虹霓 译"),
    "nobel_1932": _scan_spec("nobel_1932", "福尔赛世家", "［英］约翰·高尔斯华绥 著，周煦良 译"),
    "nobel_1931": _scan_spec("nobel_1931", "荒原与爱情", "［瑞典］卡尔费尔德 著，董铮铮 译"),
    "nobel_1930": _scan_spec("nobel_1930", "巴比特", "［美］辛克莱·路易斯 著，丰海利 译"),
    "nobel_1929": _scan_spec("nobel_1929", "魔山", "［德］托马斯·曼 著，钱鸿嘉 译"),
    "nobel_1928": _scan_spec("nobel_1928", "克里斯汀的一生", "［挪］西格丽德·温塞特 著，谢幕娟、王玲楠 译"),
    "nobel_1927": _scan_spec("nobel_1927", "创造进化论", "［法］昂利·柏格森 著，肖聿 译"),
    "nobel_1926": _scan_spec("nobel_1926", "邪恶之路", "［意］格拉齐娅·黛莱达 著，董铮铮 译"),
    "nobel_1925": _scan_spec("nobel_1925", "圣女贞德", "［爱尔兰］萧伯纳 著，胡仁源、李丽霞 译"),
    "nobel_1924": _scan_spec("nobel_1924", "农夫", "［波兰］莱蒙特 著，王冠、曹晨 译"),
    "nobel_1922": _scan_spec("nobel_1922", "不该爱的女人", "［西班牙］贝纳文特（Jacinto Benavente） 著，张彩霞 译"),
    "nobel_1919": _scan_spec("nobel_1919", "伊玛果", "［瑞士］施皮特勒 著，谷香裕 译"),
    "nobel_1916": _scan_spec("nobel_1916", "查理国王的人马", "［瑞典］海顿斯坦姆 著，董铮铮 译"),
    "nobel_1906": _scan_spec("nobel_1906", "青春的诗", "［意大利］卡尔杜齐 著，王连文 译"),
    "nobel_1923": _scan_spec("nobel_1923", "朝圣者的灵魂", "［爱尔兰］叶芝 著，王家新 编选，裘小龙、王家新等 译"),
    "nobel_1921b": _scan_spec("nobel_1921b", "苔依丝", "［法］法朗士 著，伦静、朱春晔 译"),
    "nobel_1921a": _scan_spec("nobel_1921a", "法朗士小说选", "［法］法朗士 著，郝运、萧甘 译"),
    "nobel_1920e": _scan_spec("nobel_1920e", "爱的奴隶", "［挪］克努特·汉姆生 等著，裴显亚 译"),
    "nobel_1920d": _scan_spec("nobel_1920d", "汉姆生文集（第四卷）：《漂泊的人》", "［挪威］汉姆生 著，刘洪谔 译"),
    "nobel_1920c": _scan_spec("nobel_1920c", "汉姆生文集（第三卷）：《大地的成长》", "［挪威］汉姆生 著，李葆真 译"),
    "nobel_1920b": _scan_spec("nobel_1920b", "汉姆生文集（第二卷）：《神秘》", "［挪威］汉姆生 著，石琴娥 译"),
    "nobel_1920a": _scan_spec("nobel_1920a", "汉姆生文集（第一卷）：《饥饿》《牧羊神》《格莱恩之死》《维多丽娅》", "［挪威］汉姆生 著，裴显亚、任吉生 译"),
    "nobel_1917b": _scan_spec("nobel_1917b", "磨坊血案", "［丹麦］耶勒鲁普 著，吴裕康 译"),
    "nobel_1917a": _scan_spec("nobel_1917a", "幸运儿彼尔", "［丹麦］彭托皮丹 著，史慎微、余生 译"),
    "nobel_1915": _scan_spec("nobel_1915", "约翰·克利斯朵夫", "［法］罗曼·罗兰 著，傅雷 译"),
    "nobel_1913b": _scan_spec("nobel_1913b", "戈拉", "［印度］泰戈尔 著，刘寿康 译"),
    "nobel_1913a": _scan_spec("nobel_1913a", "吉檀迦利", "［印度］泰戈尔 著，冰心 译"),
    "nobel_1912": _scan_spec("nobel_1912", "豪普特曼戏剧三种", "［德］豪普特曼 著，韩世钟、章鹏高、章国锋 译"),
    "nobel_1911": _scan_spec("nobel_1911", "花的智慧", "［比］梅特林克（Maurice Maeterlinck） 著，谭立德、周国强 译"),
    "nobel_1910": _scan_spec("nobel_1910", "特雷庇姑娘", "［德］保尔·海泽 著，杨武能 译"),
    "nobel_1909b": _scan_spec("nobel_1909b", "尼尔斯骑鹅历险记", "［瑞典］塞尔玛·拉格洛芙（Selma Lagerlöf） 著，石琴娥 译"),
    "nobel_1909a": _scan_spec("nobel_1909a", "阿尔奈先生的钱", "［瑞典］拉格洛夫（Selma Lagerlöf） 著，杨永范 译"),
    "nobel_1908": _scan_spec("nobel_1908", "生活的意义与价值", "［德］鲁道夫·奥伊肯（Rudolf Eucken） 著，万以 译"),
    "nobel_1907": _scan_spec("nobel_1907", "吉卜林短篇小说选", "［英］吉卜林（Rudyard Kipling） 著，文美惠 译"),
    "nobel_1905e": _scan_spec("nobel_1905e", "第三个女人", "［波］显克微支 著，汤真 译"),
    "nobel_1905d": _scan_spec("nobel_1905d", "涅曼河畔", "［波］奥若什科娃 著，施友松 译"),
    "nobel_1905c": _scan_spec("nobel_1905c", "孤雁泪", "［波兰］奥西斯歌女士（Eliza Orzeszkowa） 著，钟宪民 译"),
    "nobel_1905b": _scan_spec("nobel_1905b", "十字军骑士", "［波兰］亨利克·显克微支 著，陈冠商 译"),
    "nobel_1905a": _scan_spec("nobel_1905a", "你往何处去", "［波］显克维奇 著，张振辉 译"),
    "nobel_1904b": _scan_spec("nobel_1904b", "米赫尔", "［法］弗雷德里克·米斯特拉尔 著，王连文 译"),
    "nobel_1904a": _scan_spec("nobel_1904a", "伟大的牵线人", "［西班牙］何塞·埃切加赖 著，沈石岩 等译"),
    "nobel_1903": _scan_spec("nobel_1903", "挑战的手套", "［挪威］比昂松 著，常力、裴显亚 译"),
    "nobel_1902": _scan_spec("nobel_1902", "罗马风云", "［德］特奥多尔·蒙森 著，王建、王炳钧 等译"),
    "nobel_1901": _scan_spec("nobel_1901", "孤独与沉思", "［法］苏利·普吕多姆 著，胡小跃 译"),
    "dickens": {**_scan_spec("dickens", "狄更斯（Charles Dickens）", "［英］查尔斯·狄更斯（Charles Dickens） 著"), "subh_toc": ("p26", "p27", "p28", "p29", "p30", "p33"), "toc_parts": {"p34": ("我们的教区", "场景特写", "人物", "故事")}},
    "maugham": _scan_spec("maugham", "毛姆（William Somerset Maugham）", "［英］毛姆（William Somerset Maugham） 著"),
    "gogol": {**_scan_spec("gogol", "果戈理（Nikolai Gogol）", "［俄］果戈理（Nikolai Gogol） 著"), "subh_toc": ("p03", "p04", "p17")},
    "dumas": _scan_spec("dumas", "大仲马（Alexandre Dumas）", "［法］大仲马（Alexandre Dumas） 著"),
    "moliere": _scan_spec("moliere", "莫里哀（Molière）", "［法］莫里哀（Molière） 著"),
    "maupassant": _scan_spec("maupassant", "莫泊桑（Guy de Maupassant）", "［法］莫泊桑（Guy de Maupassant） 著"),
    "wilde": {**_scan_spec("wilde", "王尔德（Oscar Wilde）", "［英］奥斯卡·王尔德（Oscar Wilde） 著"), "subh_toc": ("p29",)},
    "ertonghua": _scan_spec("ertonghua", "俄罗斯童话集", "［俄］普希金（Alexander Pushkin）、阿法纳西耶夫（Aleksandr Afanasyev）、托尔斯泰（Leo Tolstoy）等 著，任溶溶、潘稼民、吴承均、余振、边人等 译"),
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
    "lvsimian_qinhanshi": "吕思勉所著断代史，1947年开明书店版。叙秦、两汉、三国的政治军事史，并分章考述社会组织、等级、生计、实业、生活、制度、学术、宗教。",
    "lvsimian_lixue": "吕思勉概述宋明理学的著作：自哲学与理学之原、源流派别，历叙周敦颐、邵雍、张载、二程、朱熹、陆九渊、浙学、阳明学及明代诸儒，附学术年表与导读。",
    "yezi_xiaoshuo": "中国现代小说经典文库叶紫卷。收中篇《星》《丰收》《火》、短篇《电网外》《山村一夜》《偷莲》等二十余篇及未完长篇《菱》。",
    "yezi_sanwen": "收叶紫散文、日记、书信、杂文、评论三十余篇，如《夜雨飘流的回忆》《古渡头》《病中日记》《行军掉队记》《丰收》自序等。",
    "linhuixiang_wenhuarenlei": "林惠祥著。分人类学总论、文化人类学略史、原始物质文化、社会组织、宗教、艺术、语言文字七篇，概述文化人类学的学派与原始文化。",
    "yeqi_chaoshengzhe": "《叶芝文集》卷一：叶芝抒情诗与诗剧选。",
    "sanxiajian": "清末民初评书武侠小说，讲金镖胜英立镖局、率群侠除寇的故事。",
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
    "nobel_1949": "福克纳长篇小说：本德仑一家运送艾迪的棺木回杰弗生安葬，五十九节内心独白由十五位叙述者轮流讲述。",
    "nobel_1948": "艾略特诗选，收《普鲁弗洛克》《荒原》《空心人》《灰星期三》《四个四重奏》等，附授奖辞与受奖演说。",
    "nobel_1947": "纪德的三部小说：《帕吕德》《田园交响曲》和《忒修斯》。",
    "nobel_1946": "独居的中年人哈里·哈勒自认一半是人、一半是荒原狼，在爵士乐、舞厅与魔术剧院中重新面对自我。",
    "nobel_1945": "智利诗人米斯特拉尔诗选，含《绝望》《柔情》《有刺的树》《葡萄压榨机》四集选诗及译本前言、授奖辞、受奖辞。",
    "nobel_1944b": "收《漫长的旅行》选译（《失去的土地》《冰原》）与《希默兰的故事》十三篇，附授奖词、受奖演说等。",
    "nobel_1944a": "丹麦作家延森以故乡希默兰的农人为题材的短篇故事集，收八篇。",
    "nobel_1939": "贫家少女西丽亚短促的一生，映出一个芬兰农家的衰落与内战年代的乡村。",
    "nobel_1938": "《大地》三部曲（《大地》《儿子们》《分家》），写农民王龙一家三代与土地的离合。",
    "nobel_1937": "以蒂博家两兄弟昂图瓦纳与雅克的成长为主线，写到第一次世界大战爆发和结束的长河小说。",
    "nobel_1936b": "奥尼尔晚期剧作结集，收《啊，荒野！》《送冰的人来了》《长日入夜行》《月照不幸人》等八部剧本及附录。",
    "nobel_1936a": "奥尼尔的三幕剧：农家兄弟阴差阳错互换了人生道路，理想与现实由此一并落空。",
    "nobel_1934": "收《六个寻找剧作家的角色》《亨利四世》两部剧作，附授奖词、致答辞、作家作品介绍与年表。",
    "nobel_1933": "收中篇小说《米嘉之恋》与《乡村》：一写青年无望的爱情，一写兄弟二人眼中的俄国乡村。",
    "nobel_1932": "三部曲《有产业的人》《骑虎》《出租》，写伦敦中产阶级福尔赛家族几代人的财产、婚姻与衰落。",
    "nobel_1931": "瑞典诗人卡尔费尔德的诗选，以达拉那乡土、自然与爱情为题材，弗里多林的形象贯穿其间。",
    "nobel_1930": "二十年代美国中等城市的地产经纪人巴比特，在成功、从众与一度的反叛之间打转。",
    "nobel_1929": "青年汉斯·卡斯托尔普到达沃斯山上的疗养院探望表兄，原定三周，一住七年。",
    "nobel_1928": "《花环》《女主人》《十字架》三部曲，写十四世纪挪威女子克里斯汀由少女、主妇到暮年的一生。",
    "nobel_1927": "从生命进化出发，考察机械论与目的论、本能与智力，提出以“绵延”和生命冲动理解创造性进化。",
    "nobel_1926": "撒丁岛佣工彼特罗爱上主家女儿玛丽亚，情欲与嫉恨把他一步步引向歧途的长篇小说。",
    "nobel_1925": "萧伯纳历史剧《圣女贞德》，附喜剧《卖花女》与作者年表。",
    "nobel_1924": "波兰农村史诗，按秋、冬、春、夏四季分为四部，写丽卜卡村农民的土地、劳作与爱欲。",
    "nobel_1922": "收《不该爱的女人》《利害关系》两部剧作，附诺贝尔奖颁奖辞与作者年表。",
    "nobel_1919": "诺贝尔文学奖得主施皮特勒的长篇小说：诗人维德返乡，在现实与幻想中的女神伊玛果之间挣扎。",
    "nobel_1916": "以瑞典国王查理十二世及其部下在大北方战争中的命运为线索的历史小说。",
    "nobel_1906": "意大利诗人卡尔杜齐诗选，分五辑，附颁奖辞、生平与创作、获奖经过及作品年表。",
    "nobel_1923": "《叶芝文集》卷一：叶芝抒情诗与诗剧选。",
    "nobel_1921b": "法朗士小说《苔依丝》与童话《蜜蜂公主》合集。",
    "nobel_1921a": "收长篇《波纳尔之罪》《诸神渴了》和短篇小说十一篇。",
    "nobel_1920e": "挪威现代短篇小说选，收毕约逊、汉姆生、温塞特等作家的三十三篇作品，并附作者简介。",
    "nobel_1920d": "长篇小说《漂泊的人》：渔村青年艾德瓦尔特与朋友奥古斯特的漂泊生涯。",
    "nobel_1920c": "长篇小说《大地的成长》：艾萨克在荒原上垦殖立家的故事。",
    "nobel_1920b": "长篇小说《神秘》：外来客纳吉尔在一座滨海小城度过的一个夏天。",
    "nobel_1920a": "汉姆生早期小说四种：《饥饿》《牧羊神》《格莱恩之死》《维多丽娅》。",
    "nobel_1917b": "丹麦磨坊主与女仆、伙计之间的情欲纠葛酿成血案，凶手终在良知折磨下悔罪的长篇小说。",
    "nobel_1917a": "牧师之子彼尔离家去哥本哈根求学创业，在追逐成功与寻找自我之间辗转一生的长篇小说。",
    "nobel_1915": "以音乐家约翰·克利斯朵夫从出生到逝世的一生为主线，写他同逆境、社会与艺术谎言及内心敌人的搏斗。",
    "nobel_1913b": "泰戈尔长篇小说，写印度民族觉醒年代青年戈拉的信仰与爱情。",
    "nobel_1913a": "泰戈尔献给神明的抒情散文诗集，共 103 首，冰心译。",
    "nobel_1912": "德国剧作家豪普特曼的三部代表剧作：《织工》《海狸皮大衣》《群鼠》。",
    "nobel_1911": "梅特林克的随笔集，从植物传种的机巧谈到时间、道德、战争与死亡。",
    "nobel_1910": "1910年诺贝尔文学奖得主保尔·海泽的中短篇小说集，收九篇。",
    "nobel_1909b": "顽皮男孩尼尔斯变成拇指大的小人儿，骑着家鹅随大雁周游瑞典的长篇童话，全书五十五章。",
    "nobel_1909a": "收《阿尔奈先生的钱》《一个庄园的故事》《普初加里的皇帝》三部中长篇小说。",
    "nobel_1908": "生命哲学家奥伊肯检讨宗教、唯心主义与自然主义等人生解答，主张独立的精神生活。",
    "nobel_1907": "收《丛林之书》与印度题材小说等短篇十九篇，附译本前言和诺贝尔文学奖授奖词。",
    "nobel_1905e": "收《过大草原记》《第三个女人》两个爱情中篇：美国西部移民车队中的恋情，与一位画家成名前后的生活。",
    "nobel_1905d": "以一八六三年一月起义后的涅曼河畔为背景，写地主庄园与农民村落的生活与爱情的波兰长篇小说。",
    "nobel_1905c": "丧夫的玛尔妲带着幼女在华沙四处求职谋生，写旧时代女子缺乏自立能力的悲剧。",
    "nobel_1905b": "以波兰、立陶宛与十字军条顿骑士团的冲突为背景、以格隆瓦尔德大战收束的历史长篇小说。",
    "nobel_1905a": "以尼禄时代的罗马为背景，写贵族青年维尼茨尤斯与基督徒少女莉吉亚的爱情和早期基督徒遭受迫害的长篇历史小说。",
    "nobel_1904b": "普罗旺斯语长篇叙事诗，十二章，讲述富家少女米赫尔与编筐青年文森的爱情悲剧。",
    "nobel_1904a": "收《不是精神失常就是品德圣洁》《伟大的牵线人》《溅血濯耻》三部剧作。",
    "nobel_1903": "挪威作家比昂松的剧本与小说选集，收《挑战的手套》《超越人力》等三部剧本和四篇小说。",
    "nobel_1902": "蒙森《罗马史》第三卷第五部：从苏拉之死到塔普苏斯之战，恺撒军事君主制的建立。",
    "nobel_1901": "首届诺贝尔文学奖得主苏利·普吕多姆的诗选与《沉思集》。",
    "dickens": "十五部长篇（《匹克威克外传》《大卫·考坡菲》《双城记》《远大前程》等）、圣诞故事与中短篇、《博兹特写集》及游记；同一作品只取一个译本。",
    "maugham": "收《人性的枷锁》《刀锋》《寻欢作乐》等长篇，五十余篇短篇，戏剧、游记、读书随笔与传记；按体裁分类，同一作品只留一个译本。",
    "gogol": "收《狄康卡近乡夜话》《密尔格拉得》《彼得堡故事》《死魂灵》、戏剧、文论与书简，另有《果戈理传》《生活中的果戈理》及评论集。",
    "dumas": "大仲马长篇历史小说《三个火枪手》《二十年后》《基督山伯爵》《玛戈王后》《黑郁金香》等二十余部，另有两部回忆录。",
    "moliere": "莫里哀戏剧作品集：《伪君子》《堂·璜》《愤世嫉俗》《吝啬鬼》等喜剧，《贵人迷》《没病找病》等喜剧芭蕾，及悲喜剧、庆典记述，附序跋、年谱与评价。",
    "maupassant": "收《一生》《漂亮朋友》等长篇七部，《羊脂球》《伊韦特》等中篇，约285篇短篇及随笔游记；按体裁与写作年代编排，同篇只取一个译本。",
    "wilde": "收《道连·格雷的画像》、剧作、诗选、评论与随笔、《狱中记》及艾尔曼《王尔德传》等；按体裁分类，同一作品只留一个译本。",
    "ertonghua": "俄罗斯民间童话与文学童话选集：阿法纳西耶夫等整理的民间童话、谢德林与迦尔洵等的文学童话、普希金童话诗与《小驼马》、托尔斯泰寓言；同篇只留一个译本。另收布拉托夫编《苏联民间童话选》全书，俄罗斯以外各民族的童话归入“苏联民间童话”。",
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
# 版权期内的书只在本地阅读：源目录在 .gitignore 里，公开仓库构建时不存在，这里按 meta.json 的 local 项自动登记
LOCAL_BOOKS = {}
for _p in sorted((ROOT / "sources").glob("*/meta.json")):
    _m = json.loads(_p.read_text(encoding="utf8"))
    if _m.get("local"):
        _slug = _p.parent.name
        LOCAL_BOOKS[_slug] = _m
        POETRY[_slug] = _scan_spec(_slug, _m["title"], _m["author"])
        BOOK_INTRO[_slug] = _m["intro"]

for _k, _v in POETRY.items():
    _v["intro"] = WIKI_INTRO[_k]["text"] if WIKI_INTRO.get(_k, {}).get("verbatim") and not _v.get("home_intro_own") else BOOK_INTRO[_k]


TIJIE_LINKS = {}

# 两个榜单共有的书只建一个页面：键是被合并的书名（不再单独生成），值是保留的那一本；合集页里的卡片链到保留的那本
DUP_OF = {"jjxk_exiang": "qqb_wx_exiang", "jjxk_chidu": "qqb_wx_chidu", "jjxk_luandan": "qqb_wx_luandan", "jjxk_duoyu": "qqb_zz_7", "jjxk_jingli": "taofen_jingli", "jjxk_songyuan": "zhxd_03", "jjxk_xiqu": "zhxd_04", "yyhd_tixiao": "bnbz_21", "yyhd_yuli": "zw100_59", "hushi_changshiji": "bnbz_06", "hushi_zhexueshidagang": "zhxd2_16", "wangmeng_huodongbian": "bnbz_91", "wjr_guaixianzhuang": "bnbz_03", "zw100_01": "bnbz_09", "zw100_02": "bnbz_29", "zw100_03": "bnbz_38", "zw100_04": "bnbz_46", "zw100_05": "bnbz_55", "zw100_06": "bnbz_27", "zw100_07": "bnbz_28", "zw100_08": "bnbz_73", "zw100_09": "bnbz_40", "zw100_10": "bnbz_04", "zw100_12": "bnbz_15", "zw100_13": "bnbz_01", "zw100_14": "bnbz_51", "zw100_15": "bnbz_75", "zw100_16": "bnbz_08", "zw100_17": "bnbz_31", "zw100_18": "bnbz_93", "zw100_19": "bnbz_45", "zw100_20": "bnbz_88", "zw100_21": "bnbz_74", "zw100_25": "bnbz_79", "zw100_27": "bnbz_21", "zw100_32": "bnbz_02", "zw100_38": "bnbz_98", "zw100_62": "bnbz_20", "zw100_68": "bnbz_84", "zw100_92": "bnbz_90", "zw100_95": "bnbz_03"}


COLLECTIONS = {
    "lvsimian_zuopin": {
        "title": "吕思勉作品", "author": "吕思勉 著", "children": ["zgtongshi_sx", "lvsimian_xianqin", "lvsimian_qinhanshi", "zgminzushi", "zhongguozhiduxs", "lvsimian_lixue", "lvsimian_lishiyanjiufa", "lvsimian_shixue4", "lvsimian_shitongping", "sanguoshihua"],
        "home_intro": "吕思勉的通史、断代史、专史、史学著作与通俗史话。",
        "card_intro": "吕思勉的通史、断代史、专史、史学著作与通俗史话。",
        "intro": "吕思勉的通史、断代史、专史、史学著作与通俗史话。据扫描件识别整理，尚未逐字校对。",
    },
    "fusinian_zuopin": {
        "title": "傅斯年作品", "author": "傅斯年 著", "children": ["sixiangxueshushilun", "shiliaolunlue", "renshengwentifaduan"],
        "home_intro": "傅斯年的学术论著与时评杂文。",
        "card_intro": "傅斯年的学术论著与时评杂文。",
        "intro": "傅斯年的学术论著与时评杂文。据扫描件识别整理，尚未逐字校对。",
    },
    "yezi_zuopin": {
        "title": "叶紫作品", "author": "叶紫 著", "children": ["yezi_xiaoshuo", "yezi_sanwen"],
        "home_intro": "叶紫的小说与散文。",
        "card_intro": "叶紫的小说与散文。",
        "intro": "叶紫的小说与散文。据扫描件识别整理，尚未逐字校对。",
    },
    "linhuixiang_zuopin": {
        "title": "林惠祥作品", "author": "林惠祥 著", "children": ["linhuixiang_wenhuarenlei", "taiwanfanzu"],
        "home_intro": "林惠祥的人类学与民族学著作。",
        "card_intro": "林惠祥的人类学与民族学著作。",
        "intro": "林惠祥的人类学与民族学著作。据扫描件识别整理，尚未逐字校对。",
    },
    "yeqi_zuopin": {
        "title": "叶芝作品", "author": "［爱尔兰］叶芝（William Butler Yeats） 著", "children": ["yeqi_chaoshengzhe", "yeqi_jingzhong", "yeqi_zhihui", "yeqi_shuqingshi"],
        "home_intro": "《叶芝文集》三卷（抒情诗与诗剧、自传与日记、书信与文论）及《叶芝抒情诗精选》。",
        "card_intro": "《叶芝文集》三卷（抒情诗与诗剧、自传与日记、书信与文论）及《叶芝抒情诗精选》。",
        "intro": "《叶芝文集》三卷（抒情诗与诗剧、自传与日记、书信与文论）及《叶芝抒情诗精选》。据扫描件识别整理，尚未逐字校对。",
    },
    "fangbeichen_zuopin": {
        "title": "方北辰作品", "author": "方北辰 著", "children": ["fangbeichen_yuanshao", "fangbeichen_lvbu", "fangbeichen_liubei", "fangbeichen_sunquan", "fangbeichen_caopi", "fangbeichen_simayi", "fangbeichen_mingjiang"],
        "home_intro": "方北辰的三国人物传记与《三国名将》。",
        "card_intro": "方北辰的三国人物传记与《三国名将》。",
        "intro": "三国史学者方北辰的通俗史学著作：袁绍、吕布、刘备、孙权、曹丕、司马懿六部人物传记，以及《三国名将：一个历史学家的排行榜》。",
    },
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
    "nuobeierwenxuejiang": {
        "title": "诺贝尔文学奖", "author": "历届获奖作家作品", "children": ["nobel_1901", "nobel_1902", "nobel_1903", "nobel_1904a", "nobel_1904b", "nobel_1905a", "nobel_1905b", "nobel_1905c", "nobel_1905d", "nobel_1905e", "nobel_1906", "nobel_1907", "nobel_1908", "nobel_1909a", "nobel_1909b", "nobel_1910", "nobel_1911", "nobel_1912", "nobel_1913a", "nobel_1913b", "nobel_1915", "nobel_1916", "nobel_1917a", "nobel_1917b", "nobel_1919", "nobel_1920a", "nobel_1920b", "nobel_1920c", "nobel_1920d", "nobel_1920e", "nobel_1921a", "nobel_1921b", "nobel_1922", "nobel_1923", "nobel_1924", "nobel_1925", "nobel_1926", "nobel_1927", "nobel_1928", "nobel_1929", "nobel_1930", "nobel_1931", "nobel_1932", "nobel_1933", "nobel_1934", "nobel_1936a", "nobel_1936b", "nobel_1937", "nobel_1938", "nobel_1939", "nobel_1944a", "nobel_1944b", "nobel_1945", "nobel_1946", "nobel_1947", "nobel_1948", "nobel_1949"],
        "labels": {"nobel_1901": "1901 年", "nobel_1902": "1902 年", "nobel_1903": "1903 年", "nobel_1904a": "1904 年", "nobel_1904b": "1904 年", "nobel_1905a": "1905 年", "nobel_1905b": "1905 年", "nobel_1905c": "1905 年", "nobel_1905d": "1905 年", "nobel_1905e": "1905 年", "nobel_1906": "1906 年", "nobel_1907": "1907 年", "nobel_1908": "1908 年", "nobel_1909a": "1909 年", "nobel_1909b": "1909 年", "nobel_1910": "1910 年", "nobel_1911": "1911 年", "nobel_1912": "1912 年", "nobel_1913a": "1913 年", "nobel_1913b": "1913 年", "nobel_1915": "1915 年", "nobel_1916": "1916 年", "nobel_1917a": "1917 年", "nobel_1917b": "1917 年", "nobel_1919": "1919 年", "nobel_1920a": "1920 年", "nobel_1920b": "1920 年", "nobel_1920c": "1920 年", "nobel_1920d": "1920 年", "nobel_1920e": "1920 年", "nobel_1921a": "1921 年", "nobel_1921b": "1921 年", "nobel_1922": "1922 年", "nobel_1923": "1923 年", "nobel_1924": "1924 年", "nobel_1925": "1925 年", "nobel_1926": "1926 年", "nobel_1927": "1927 年", "nobel_1928": "1928 年", "nobel_1929": "1929 年", "nobel_1930": "1930 年", "nobel_1931": "1931 年", "nobel_1932": "1932 年", "nobel_1933": "1933 年", "nobel_1934": "1934 年", "nobel_1936a": "1936 年", "nobel_1936b": "1936 年", "nobel_1937": "1937 年", "nobel_1938": "1938 年", "nobel_1939": "1939 年", "nobel_1944a": "1944 年", "nobel_1944b": "1944 年", "nobel_1945": "1945 年", "nobel_1946": "1946 年", "nobel_1947": "1947 年", "nobel_1948": "1948 年", "nobel_1949": "1949 年"},
        "home_intro": "历届诺贝尔文学奖获奖作家作品的中译本，按获奖年份排列。现收 1901—1923 年三十四种。",
        "intro": "按获奖年份排列的诺贝尔文学奖获奖作家作品中译本，只收中文本。现收 1901—1949 年的作品。",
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
    "mingrenmingzhuan": {
        "title": "世界名人名家名传", "author": "宋长琨、张志军、安增龙 主编",
        "children": [f"mrmz_{n:02d}" for n in range(1, 65)],
        "labels": {f"mrmz_{n:02d}": f"第{n}卷" for n in range(1, 65)},
        "home_intro": "中共中央党校出版社 2000 年版人物传记丛书，从苏格拉底、孔子到比尔·盖茨，全套六十四卷。",
        "intro": "《世界名人名家名传》由宋长琨、张志军、安增龙主编，中共中央党校出版社 2000 年 4 月出版，全套六十四卷，按哲学家、政治家、文学家、艺术家、科学家、企业家等分卷收录中外名人传记。据扫描件识别整理，尚未逐字校对。",
    },
    "kierkegaardwenji": {
        "title": "克尔凯郭尔文集", "author": "［丹麦］索伦·克尔凯郭尔 著",
        "children": [f"kekg_{n:02d}" for n in range(1, 11)],
        "labels": {f"kekg_{n:02d}": f"第{n}卷" for n in range(1, 11)},
        "home_intro": "中国社会科学出版社版克尔凯郭尔著作中译：《论反讽概念》《非此即彼》《哲学片断》《畏惧与颤栗》等十卷。",
        "intro": "《克尔凯郭尔文集》，中国社会科学出版社出版。这里收全部十卷。据扫描件与电子版整理，尚未逐字校对，希腊文识别错误较多。",
    },
    "zhonghuaguben": {
        "title": "中华孤本", "author": "金锋 主编",
        "children": [f"zhgb_{n:02d}" for n in range(1, 17)],
        "labels": {f"zhgb_{n:02d}": f"第{n}卷" for n in range(1, 17)},
        "home_intro": "内蒙古人民出版社版古籍丛刊十六卷，宋元明清各书，多附白话译文。",
        "intro": "《中华孤本》丛刊由金锋主编，内蒙古人民出版社出版，十六卷，按宋、元、明、清分卷收古籍（所收多为传世通行之书）。据扫描件识别整理，尚未逐字校对。",
    },
    "lieningquanji": {
        "title": "列宁全集", "author": "［苏］列宁 著",
        "children": [f"lnqj_{n:02d}" for n in range(1, 40)],
        "labels": {f"lnqj_{n:02d}": f"第{n}卷" for n in range(1, 40)},
        "home_intro": "人民出版社中文第一版，全三十九卷。",
        "intro": "《列宁全集》中文第一版，中共中央马克思恩格斯列宁斯大林著作编译局译，人民出版社出版，共三十九卷。原书繁简混排，这里统一为简体；部分表格和图式保留原书页图。据扫描件识别整理，尚未逐字校对。",
    },
    "fengzhi": {
        "title": "冯至作品集", "author": "冯至 著", "children": ["fengzhi_shige", "fengzhi_sanwen", "fengzhi_yanjiu", "fengzhi_shuxin", "fengzhi_yizuo"],
        "home_intro": "冯至的诗、文、论著、书信与译作，分五类。",
        "card_intro": "冯至的诗歌、散文小说、研究论著、书信与译作，据《冯至全集》《冯至译文全集》整理。",
        "intro": "冯至的诗歌、散文小说、研究论著、书信与译作，据《冯至全集》《冯至译文全集》整理。 据扫描件识别整理，尚未逐字校对。",
    },
    "fengzhi_shige": {
        "title": "诗歌", "author": "冯至 著", "parent": "fengzhi", "children": ["fz_zuorizhige", "fz_beiyou", "fz_shisihangji", "fz_xijiaoji", "fz_shinianshichao", "fz_jiwaishi"],
        "home_intro": "从《昨日之歌》《北游》《十四行集》到后期诗作与诗剧。",
        "card_intro": "从《昨日之歌》《北游》《十四行集》到后期诗作与诗剧。",
        "intro": "从《昨日之歌》《北游》《十四行集》到后期诗作与诗剧。",
    },
    "fengzhi_sanwen": {
        "title": "散文与小说", "author": "冯至 著", "parent": "fengzhi", "children": ["fz_shanshui", "fz_wuzixu", "fz_dongou", "fz_zaoqisanwen", "fz_gushi", "fz_xuanjisanwen", "fz_lixieyang", "fz_wentan"],
        "home_intro": "《山水》《伍子胥》以及历年散文、故事与随笔。",
        "card_intro": "《山水》《伍子胥》以及历年散文、故事与随笔。",
        "intro": "《山水》《伍子胥》以及历年散文、故事与随笔。",
    },
    "fengzhi_yanjiu": {
        "title": "研究与论著", "author": "冯至 著", "parent": "fengzhi", "children": ["fz_dufuzhuan", "fz_shiyuyichan", "fz_deguowenxue", "fz_lungede", "fz_nuowalisi", "fz_xueshu"],
        "home_intro": "《杜甫传》、德国文学与歌德研究及其他论文。",
        "card_intro": "《杜甫传》、德国文学与歌德研究及其他论文。",
        "intro": "《杜甫传》、德国文学与歌德研究及其他论文。",
    },
    "fengzhi_shuxin": {
        "title": "书信·自传·年谱", "author": "冯至 著", "parent": "fengzhi", "children": ["fz_shuxin", "fz_zizhuan"],
        "home_intro": "书信、自传与年谱。",
        "card_intro": "书信、自传与年谱。",
        "intro": "书信、自传与年谱。",
    },
    "fengzhi_yizuo": {
        "title": "译作", "author": "冯至 译", "parent": "fengzhi", "children": ["fz_yishi", "fz_haine", "fz_dongtian", "fz_shenmei", "fz_shifengxin", "fz_maisite", "fz_gedenianpu", "fz_haerci", "fz_yuanfang", "fz_jiwaiyiwen"],
        "home_intro": "歌德、海涅、席勒、里尔克等德语文学译作。",
        "card_intro": "歌德、海涅、席勒、里尔克等德语文学译作。",
        "intro": "歌德、海涅、席勒、里尔克等德语文学译作。",
    },
    "qianxuantong": {
        "title": "钱玄同文集", "author": "钱玄同 著", "children": ["qxt_wenxuegeming", "qxt_suiganlu", "qxt_guoyu", "qxt_yinyun", "qxt_jingxue"],
        "home_intro": "钱玄同论文学革命、国语运动、文字音韵与古史经学的文章及随感录。",
        "card_intro": "钱玄同论文学革命、国语运动、文字音韵与古史经学的文章及随感录。",
        "intro": "钱玄同论文学革命、汉字改革与国语运动、文字音韵、古史经学的文章及随感录，据中国人民大学出版社1999年版整理。注音字母识别多误，整表处保留原书页图。尚未逐字校对。",
    },
    "liuheng": {
        "title": "刘恒自选集", "author": "刘恒 著", "children": ["liuheng_heidexue", "liuheng_xiaoyaosong", "liuheng_canghebairimeng", "liuheng_xuzheng", "liuheng_gourideliangshi", "liuheng_judou"],
        "home_intro": "刘恒的长篇、中短篇小说与电影剧本。",
        "card_intro": "刘恒的长篇、中短篇小说与电影剧本。",
        "intro": "刘恒的长篇小说、中短篇小说与电影剧本，据《刘恒自选集》整理。据扫描件识别整理，尚未逐字校对。",
    },
    "wenyiduo": {
        "title": "闻一多全集", "author": "闻一多 著", "children": ["wenyiduo_hongzhu", "wenyiduo_jiwaishi", "wenyiduo_yishi", "wenyiduo_shipiping", "wenyiduo_lvshi", "wenyiduo_shenhua", "wenyiduo_tangshi", "wenyiduo_zawen", "wenyiduo_qinghua", "wenyiduo_jiwaiwen", "wenyiduo_shuxin"],
        "home_intro": "闻一多的诗、诗文论、古典研究、译作与书信。",
        "card_intro": "闻一多的诗、诗文论、古典研究、译作与书信。",
        "intro": "闻一多的诗歌、译作、诗文评论、古典研究、杂文与书信，据开明版《闻一多全集》重印本及几种选本整理。《死水》《古典新义》站内另有单册。出自开明版的部分标点由第二次识别补入，错误较多。尚未逐字校对。",
    },
    "peifei": {
        "title": "裴斐文集", "author": "裴斐 著", "children": ["peifei_wenxueyuanli", "peifei_libaishilun", "peifei_shiyuanqingbian", "peifei_lidu", "peifei_wenyuancihuang", "peifei_lunyu", "peifei_dushifenqi", "peifei_libaixuanji"],
        "home_intro": "裴斐的文学理论、李杜研究、《论语》讲评与李白选注。",
        "card_intro": "裴斐的文学理论、李杜研究、《论语》讲评与李白选注。",
        "intro": "裴斐的文学理论、古代诗歌研究、《论语》讲评与李白诗文选注，据《裴斐文集》六卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "jinyi": {
        "title": "靳以作品", "author": "靳以 著", "children": ["jinyi_qianxi", "jinyi_qiuhua", "jinyi_chuncao", "jinyi_duanpian", "jinyi_sanwen", "jinyi_renshibaitu", "jinyi_tonggencao"],
        "home_intro": "靳以的长篇《前夕》、中短篇小说与散文。",
        "card_intro": "靳以的长篇《前夕》、中短篇小说与散文。",
        "intro": "靳以的长篇小说《前夕》、中短篇小说与散文，据《靳以选集》五卷与《同根草》整理。据扫描件识别整理，尚未逐字校对。",
    },
    "zhonglihe": {
        "title": "钟理和全集", "author": "钟理和 著", "children": ["zhonglihe_duanpian1", "zhonglihe_duanpian2", "zhonglihe_jiazhutao", "zhonglihe_men", "zhonglihe_yu", "zhonglihe_lishan", "zhonglihe_weiwangao", "zhonglihe_zaoqi", "zhonglihe_sanwen", "zhonglihe_minjian", "zhonglihe_riji", "zhonglihe_shujian"],
        "home_intro": "钟理和的小说、散文、日记与书简。",
        "card_intro": "钟理和的小说、散文、日记与书简。",
        "intro": "台湾作家钟理和的小说、散文、日记、书简及所收集的民间歌谣，据《钟理和全集》八册整理。据扫描件识别整理，尚未逐字校对。",
    },
    "yinguangxi": {
        "title": "殷光熹文集", "author": "殷光熹 著", "children": ["yinguangxi_shijing", "yinguangxi_shisao", "yinguangxi_chuci_zhuping", "yinguangxi_chuci_luncong", "yinguangxi_tangsongci", "yinguangxi_songci_tanmei", "yinguangxi_songshi_shangxi", "yinguangxi_wenxue_sanlun", "yinguangxi_mobosang", "yinguangxi_wenyuan"],
        "home_intro": "殷光熹的诗经楚辞与唐宋诗词研究及散论。",
        "card_intro": "殷光熹的诗经楚辞与唐宋诗词研究及散论。",
        "intro": "殷光熹的《诗经》《楚辞》、唐宋诗词研究、莫泊桑小说赏析及文学散论，据《殷光熹文集》八卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "wofoshanren": {
        "title": "我佛山人文集", "author": "吴趼人 著", "children": ["wjr_guaixianzhuang", "wjr_jiuming", "wjr_hutu", "wjr_xiapian", "wjr_youcan", "wjr_facai", "wjr_shehui", "wjr_shitou", "wjr_tongshi", "wjr_liangjin", "wjr_yunnan", "wjr_henhai", "wjr_jieyu", "wjr_qingbian", "wjr_dianshu", "wjr_xixiang", "wjr_duanpian", "wjr_zhentan", "wjr_shengmo", "wjr_biji", "wjr_zhaji", "wjr_yanji", "wjr_qiaopi", "wjr_xiaolin", "wjr_xinxiaoshi", "wjr_huaji", "wjr_zengfang", "wjr_wulie", "wjr_shigao", "wjr_zawen", "wjr_waibian"],
        "home_intro": "吴趼人的长篇与短篇小说、笔记、笑话、戏曲与诗文。",
        "card_intro": "吴趼人的长篇与短篇小说、笔记、笑话、戏曲与诗文。",
        "intro": "清末小说家吴趼人的小说、笔记、寓言笑话、戏曲与诗文，据《我佛山人文集》八卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "chengzhaocai": {
        "title": "成兆才全集", "author": "成兆才 著", "children": ["chengzhaocai_1", "chengzhaocai_2", "chengzhaocai_3", "chengzhaocai_4"],
        "home_intro": "评剧创始人成兆才的剧本，四卷。",
        "card_intro": "评剧创始人成兆才的剧本，四卷。",
        "intro": "评剧创始人之一成兆才的剧本，据《成兆才全集》四卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "xuzhimo": {
        "title": "徐志摩全集", "author": "徐志摩 著", "children": ["xzm_zhimodeshi", "xzm_feilengcui", "xzm_menghuji", "xzm_yunyou", "xzm_jiwaishi", "xzm_yishi", "xzm_wenjia", "xzm_wenyi", "xzm_wenbing", "xzm_wending", "xzm_bubian", "xzm_yiwen", "xzm_lunpan", "xzm_mansfield", "xzm_yiduanpian", "xzm_wotihai", "xzm_mali", "xzm_biankungang", "xzm_yiju", "xzm_shuxin", "xzm_riji"],
        "home_intro": "徐志摩的诗、散文、小说、戏剧、译作、书信与日记。",
        "card_intro": "徐志摩的诗、散文、小说、戏剧、译作、书信与日记。",
        "intro": "徐志摩的诗歌、散文、小说、戏剧、译作、书信与日记，据上海书店版《徐志摩全集》及中国致公出版社版诗文卷整理。出自前者的标点由识别补入，错误较多。尚未逐字校对。",
    },
    "zhouxunchu": {
        "title": "周勋初文集", "author": "周勋初 著", "children": ["zhouxunchu_jiugexinkao", "zhouxunchu_hanfeizizhaji", "zhouxunchu_hanfei", "zhouxunchu_wenshizhuan", "zhouxunchu_wenxindiaolongjiexi", "zhouxunchu_wenxuepipingxiaoshi", "zhouxunchu_wenshitanwei", "zhouxunchu_wenshizhixin", "zhouxunchu_gaoshinianpu", "zhouxunchu_shixianlibai", "zhouxunchu_tangshiwenxian", "zhouxunchu_bijixiaoshuokaosuo", "zhouxunchu_bijixiaoshuoxulu", "zhouxunchu_dangdaixueshu", "zhouxunchu_xixuedongjian", "zhouxunchu_wuweiji"],
        "home_intro": "周勋初的先秦、唐代文学与文论研究及随笔，七卷。",
        "card_intro": "周勋初的先秦、唐代文学与文论研究及随笔，七卷。",
        "intro": "周勋初的《九歌》《韩非子》研究、文论史、唐代诗人与笔记小说研究及随笔，据《周勋初文集》七卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "yudafu": {
        "title": "郁达夫全集", "author": "郁达夫 著", "children": ["ydf_duanpian", "ydf_miyang", "ydf_ruonvzi", "ydf_gudu", "ydf_sanwen", "ydf_youji", "ydf_zizhuan", "ydf_zawen1", "ydf_zawen2", "ydf_wenlun1", "ydf_wenlun2", "ydf_xiaoshuolun", "ydf_xijulun", "ydf_wenxuegaishuo", "ydf_shici", "ydf_yiwen", "ydf_shuxin", "ydf_riji"],
        "home_intro": "郁达夫的小说、散文、游记、杂文、文论、诗词、译作、书信与日记。",
        "card_intro": "郁达夫的小说、散文、游记、杂文、文论、诗词、译作、书信与日记。",
        "intro": "郁达夫的小说、散文、游记、杂文、文论、诗词、译作、书信与日记，据《郁达夫全集》十二卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "shizhecun": {
        "title": "施蛰存全集", "author": "施蛰存 著", "children": ["shizhecun_shangyuandeng", "shizhecun_jiangjundetou", "shizhecun_meiyuzhixi", "shizhecun_shannvrenxingpin", "shizhecun_xiaozhenji", "shizhecun_jiwaixiaoshuo", "shizhecun_jianggan", "shizhecun_sanwen1", "shizhecun_sanwen2", "shizhecun_xuba", "shizhecun_riji", "shizhecun_shuxin", "shizhecun_tangshibaihua", "shizhecun_cihua", "shizhecun_shuijingzhu", "shizhecun_huanyuji", "shizhecun_manshu", "shizhecun_jigulu", "shizhecun_jinshiconghua", "shizhecun_jinshixuba", "shizhecun_tangbei", "shizhecun_xinshi", "shizhecun_beishanloushi", "shizhecun_weiqier", "shizhecun_wenshizalun", "shizhecun_yunjianbiezhi", "shizhecun_shiyilu"],
        "home_intro": "施蛰存的小说、散文、诗、唐诗与词学研究、金石著作、日记与书简。",
        "card_intro": "施蛰存的小说、散文、诗、唐诗与词学研究、金石著作、日记与书简。",
        "intro": "施蛰存的小说、散文、诗、唐诗与词学研究、金石碑帖著作、日记与书简，据《施蛰存全集》十卷整理。第七卷扫描件缺后半部分。据扫描件识别整理，尚未逐字校对。",
    },
    "quqiubai": {
        "title": "瞿秋白文集", "author": "瞿秋白 著", "children": ["qqb_wx_exiang", "qqb_wx_chidu", "qqb_wx_wenyi", "qqb_wx_luandan", "qqb_wx_kulou", "qqb_wx_eguowenxue", "qqb_wx_xiaobona", "qqb_wx_shige", "qqb_wx_shuxin", "qqb_wx_wenyilun", "qqb_wx_yuyan", "qqb_wx_latinhua", "qqb_wx_xianshi", "qqb_wx_yilun", "qqb_wx_yizuo", "qqb_wx_gaoerji", "qqb_wx_gaoerjilunwen", "qqb_zz_1", "qqb_zz_2", "qqb_zz_3", "qqb_zz_4", "qqb_zz_5", "qqb_zz_6", "qqb_zz_7", "qqb_zz_8"],
        "home_intro": "瞿秋白的文学著译与政治理论著作。",
        "card_intro": "瞿秋白的文学著译与政治理论著作。",
        "intro": "瞿秋白的散文、诗歌、文艺论著、译作与政治理论著作，据《瞿秋白文集》文学编第一至五卷与政治理论编八卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "wangzuoliang": {
        "title": "王佐良全集", "author": "王佐良 著", "children": ["wangzuoliang_yingguowenxueshi", "wangzuoliang_yingguoshishi", "wangzuoliang_langmanshige", "wangzuoliang_sanwenliubian", "wangzuoliang_wenxueshilunji", "wangzuoliang_wenxuelunwenji", "wangzuoliang_shaxuxulun", "wangzuoliang_webster", "wangzuoliang_affinity", "wangzuoliang_beginning", "wangzuoliang_wentixue", "wangzuoliang_fanyi", "wangzuoliang_lunshifanyi", "wangzuoliang_yingshijingjie", "wangzuoliang_wuwennongmo", "wangzuoliang_mingpian", "wangzuoliang_zhaolan", "wangzuoliang_fengge", "wangzuoliang_zhonglou", "wangzuoliang_fengjingxian", "wangzuoliang_yiwen", "wangzuoliang_shiji", "wangzuoliang_pengsi", "wangzuoliang_sugelan", "wangzuoliang_yingguoshixuan", "wangzuoliang_leiyu"],
        "home_intro": "王佐良的英国文学史、诗史、翻译与文体研究、散文、诗作和译诗。",
        "card_intro": "王佐良的英国文学史、诗史、翻译与文体研究、散文、诗作和译诗。",
        "intro": "王佐良的英国文学史与诗史、比较文学、翻译和文体研究、散文、诗作与译作，据《王佐良全集》十二卷整理。部分内容未收。据扫描件识别整理，尚未逐字校对。",
    },
    "taofen": {
        "title": "韬奋全集", "author": "邹韬奋 著", "children": ["taofen_wen1927", "taofen_zhiyezhidao", "taofen_shuji", "taofen_wen1929", "taofen_wen1931", "taofen_xiaoyanlun1", "taofen_wen1932", "taofen_xinxiang1", "taofen_renwu", "taofen_shiye", "taofen_wen1933", "taofen_xiaoyanlun2", "taofen_xinxiang2", "taofen_manbi", "taofen_xiaoyanlun3", "taofen_pingzong1", "taofen_pingzong2", "taofen_wen1936", "taofen_pingzong3", "taofen_dazhong", "taofen_tanbai", "taofen_wen1937", "taofen_zhanwang", "taofen_jingli", "taofen_yiyu", "taofen_1938", "taofen_jibian", "taofen_zaiji", "taofen_1939", "taofen_1940", "taofen_shiyeguanli", "taofen_kangzhan", "taofen_duikang", "taofen_huannan", "taofen_1941", "taofen_gaizao", "taofen_kexue", "taofen_zhiyejiaoyu", "taofen_zhinengceyan", "taofen_zhiyezhidao_yi", "taofen_zhiyexinli", "taofen_minben", "taofen_zishu", "taofen_yingnv", "taofen_nvzi", "taofen_gaoerji", "taofen_dushu", "taofen_cong", "taofen_sulian", "taofen_shehui", "taofen_yiwen"],
        "home_intro": "邹韬奋的时评、专集、游记、书信与译作。",
        "card_intro": "邹韬奋的时评、专集、游记、书信与译作。",
        "intro": "邹韬奋的报刊文章、各专集、海外通讯、信箱与译作，据上海人民出版社1995年版《韬奋全集》十四卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "zhouzhenfu": {
        "title": "周振甫文集", "author": "周振甫 著", "children": ["zhouzhenfu_maoshici", "zhouzhenfu_luxunshi", "zhouzhenfu_fengge", "zhouzhenfu_shipin", "zhouzhenfu_shicilihua", "zhouzhenfu_aiguoshici", "zhouzhenfu_renjiancihua", "zhouzhenfu_zhanji", "zhouzhenfu_wenzhanglihua", "zhouzhenfu_xiaoshuolihua", "zhouzhenfu_tanyiluduben", "zhouzhenfu_zhouyi", "zhouzhenfu_wenlunmanbi", "zhouzhenfu_xiucixueshi", "zhouzhenfu_xueguwen", "zhouzhenfu_zhongguowenzhangxueshi", "zhouzhenfu_wenlunsanji", "zhouzhenfu_wenxindiaolongyizhu", "zhouzhenfu_wenxindiaolongshuyu", "zhouzhenfu_taoyuanming", "zhouzhenfu_lishangyin", "zhouzhenfu_suxun", "zhouzhenfu_guwenxuanzhu", "zhouzhenfu_shiwenqianshi", "zhouzhenfu_yanfusixiangshuping", "zhouzhenfu_yanfushiwenxuan", "zhouzhenfu_tansitongwenxuan"],
        "home_intro": "周振甫的诗词文章例话、古典文论译注、诗文选注与修辞学史。",
        "card_intro": "周振甫的诗词文章例话、古典文论译注、诗文选注与修辞学史。",
        "intro": "周振甫的诗词、文章、小说例话，古典文论与经典译注，诗文选注，中国文章学史与修辞学史等，据《周振甫文集》十卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "wangmeng": {
        "title": "王蒙文存", "author": "王蒙 著", "children": ["wangmeng_qingchunwansui", "wangmeng_huodongbian", "wangmeng_ansha", "wangmeng_lianai", "wangmeng_shitai", "wangmeng_chouchu", "wangmeng_kuanghuan", "wangmeng_zaiyili", "wangmeng_xindaluren", "wangmeng_zhongpian1", "wangmeng_zhongpian2", "wangmeng_duanpian1", "wangmeng_duanpian2", "wangmeng_duanpian3", "wangmeng_weixing", "wangmeng_yixiaoshuo", "wangmeng_sanwen1", "wangmeng_sanwen2", "wangmeng_baogao", "wangmeng_shige", "wangmeng_jiutishi", "wangmeng_yishi", "wangmeng_yudushujie", "wangmeng_hongloumeng", "wangmeng_lishangyin", "wangmeng_jiangyan", "wangmeng_fangtan", "wangmeng_duihualu", "wangmeng_chuangzuotan", "wangmeng_wenyizatan", "wangmeng_pinglun", "wangmeng_xuba", "wangmeng_zonglun", "wangmeng_daiyan"],
        "home_intro": "王蒙的长篇与中短篇小说、散文、诗歌、评论、讲演与访谈。",
        "card_intro": "王蒙的长篇与中短篇小说、散文、诗歌、评论、讲演与访谈。",
        "intro": "王蒙的长篇、中短篇与微型小说、散文杂文、诗歌与译作、《红楼梦》与李商隐研究、讲演访谈与文学评论，据人民文学出版社《王蒙文存》二十三卷整理。部分卷扫描缺页。尚未逐字校对。",
    },
    "taoxingzhi": {
        "title": "陶行知全集", "author": "陶行知 著", "children": ["taoxingzhi_jiaoyugaizao", "taoxingzhi_wen1", "taoxingzhi_taolunji", "taoxingzhi_zhaifu", "taoxingzhi_wen2", "taoxingzhi_gumiao", "taoxingzhi_puji", "taoxingzhi_xiaoxiansheng", "taoxingzhi_pujixubian", "taoxingzhi_pujisanbian", "taoxingzhi_dazhongjiaoyu", "taoxingzhi_wen3", "taoxingzhi_yucai", "taoxingzhi_wen4", "taoxingzhi_qianzike", "taoxingzhi_laoshaotong", "taoxingzhi_kexue", "taoxingzhi_yingwen", "taoxingzhi_yishi", "taoxingzhi_7_shige1933", "taoxingzhi_7_xuji", "taoxingzhi_7_bieji", "taoxingzhi_7_sanji", "taoxingzhi_7_shige1936", "taoxingzhi_7_jiwai", "taoxingzhi_8_zhixingshuxin", "taoxingzhi_8_shuxin", "taoxingzhi_9_shuxin", "taoxingzhi_11_wen", "taoxingzhi_11_shi", "taoxingzhi_11_shuxin", "taoxingzhi_11_yingwen"],
        "home_intro": "陶行知的教育论著、时评、诗歌与书信。",
        "card_intro": "陶行知的教育论著、时评、诗歌与书信。",
        "intro": "教育家陶行知的教育论著、课本读物、时评杂文、诗歌、书信与译作，据《陶行知全集》卷一至九及补遗整理。卷十手稿影印未收。据扫描件识别整理，尚未逐字校对。",
    },
    "zhengzhenduo": {
        "title": "郑振铎全集", "author": "郑振铎 著", "children": ["zhengzhenduo_jiating", "zhengzhenduo_quhuozhe", "zhengzhenduo_guigongtang", "zhengzhenduo_duanpian", "zhengzhenduo_huobaoju", "zhengzhenduo_xuezhao", "zhengzhenduo_zhanhao", "zhengzhenduo_jiwaishi", "zhengzhenduo_shanzhong", "zhengzhenduo_haiyan", "zhengzhenduo_xixing", "zhengzhenduo_zheju", "zhengzhenduo_sanwen", "zhengzhenduo_zawen", "zhengzhenduo_wenxuezalun", "zhengzhenduo_tangdao", "zhengzhenduo_gudai", "zhengzhenduo_xiaoshuo", "zhengzhenduo_xiqu", "zhengzhenduo_ciqu", "zhengzhenduo_zalun", "zhengzhenduo_xinziliao", "zhengzhenduo_gudianwenlun", "zhengzhenduo_manbu", "zhengzhenduo_xuba", "zhengzhenduo_jiezhong", "zhengzhenduo_chatubenwenxueshi", "zhengzhenduo_wenxuedagang", "zhengzhenduo_ertongwenxuelun", "zhengzhenduo_tonghua", "zhengzhenduo_ertonggushi", "zhengzhenduo_ertongshige", "zhengzhenduo_ertongyiwen", "zhengzhenduo_yishuwenlun", "zhengzhenduo_mukehuashi", "zhengzhenduo_wenwukaogu", "zhengzhenduo_fajueshi", "zhengzhenduo_waiguowenxuewenlun", "zhengzhenduo_eguowenxueshilue", "zhengzhenduo_taigeerzhuan", "zhengzhenduo_shuxin", "zhengzhenduo_ouxingriji", "zhengzhenduo_qiushurilu", "zhengzhenduo_riji", "zhengzhenduo_tiba", "zhengzhenduo_lianaigushi", "zhengzhenduo_xilashenhua", "zhengzhenduo_huisema", "zhengzhenduo_shaning", "zhengzhenduo_eguoduanpian", "zhengzhenduo_taigeershixuan", "zhengzhenduo_gaojiasuo", "zhengzhenduo_minsuxue", "zhengzhenduo_zayi"],
        "home_intro": "郑振铎的创作、文学史与研究论著、书信日记与译作。",
        "card_intro": "郑振铎的创作、文学史与研究论著、书信日记与译作。",
        "intro": "郑振铎的小说、诗文、中国文学研究、文学史、儿童文学、艺术考古论著、书信日记与译作，据《郑振铎全集》二十卷整理。《中国俗文学史》站内另有单册。据扫描件识别整理，尚未逐字校对。",
    },
    "hushi": {
        "title": "胡适文集", "author": "胡适 著", "children": ["hushi_zhexueshidagang", "hushi_woxinyang", "hushi_sishizishu", "hushi_xinwenxue", "hushi_koushu", "hushi_xianfunianbiao", "hushi_wencun1", "hushi_wencun2", "hushi_wencun3", "hushi_wencun4", "hushi_renquan", "hushi_nanyou", "hushi_mingxue", "hushi_zhonggu_changbian", "hushi_zhonggu_xiaoshi", "hushi_zhangshizhai", "hushi_cuishu", "hushi_daidongyuan", "hushi_qibaishi", "hushi_dingwenjiang", "hushi_huairen", "hushi_guoyu", "hushi_baihua", "hushi_xuba", "hushi_jiushigao", "hushi_changshihou", "hushi_zaonian", "hushi_jiwai_yuyan", "hushi_jiwai_lishi", "hushi_jiwai_zhexue", "hushi_jiwai_chanzong", "hushi_jiwai_shuijingzhu", "hushi_jiwai_zawen", "hushi_shilun1", "hushi_shilun2", "hushi_shilun3", "hushi_yanjiang", "hushi_jiwaishi", "hushi_buyi_wenlun", "hushi_buyi_cilun", "hushi_buyi_hongxue", "hushi_riji", "hushi_shuxin1", "hushi_shuxin2", "hushi_shuxin3", "hushi_changshiji"],
        "home_intro": "胡适的文存、学术专著、时论、演讲、诗文、日记与书信选。",
        "card_intro": "胡适的文存、学术专著、时论、演讲、诗文、日记与书信选。",
        "intro": "胡适的文存、哲学史与文学史专著、考证、传记、时论、演讲、诗词、日记与书信选，主要据北京大学出版社版《胡适文集》十二卷整理，并据另一套选本补收。《尝试集》《中国哲学史大纲》站内另有单册。尚未逐字校对。",
    },
    "tangjunyi": {
        "title": "唐君毅全集", "author": "唐君毅 著", "children": ["tangjunyi_zaoqiwengao", "tangjunyi_zhongxibijiao", "tangjunyi_renshengtiyan", "tangjunyi_daodeziwo", "tangjunyi_zhihuidaode", "tangjunyi_xinwurensheng", "tangjunyi_aiqingfuyin", "tangjunyi_qingnianyuxuewen", "tangjunyi_tiyanxubian", "tangjunyi_bingliqiankun", "tangjunyi_zhesijilu", "tangjunyi_wenhuajingshen", "tangjunyi_wenhuayushijie", "tangjunyi_renwenchongjian", "tangjunyi_zhongguorenwen", "tangjunyi_wenhuayishi", "tangjunyi_zhonghuarenwen", "tangjunyi_dongxiwenhua", "tangjunyi_xinya", "tangjunyi_zongjiao", "tangjunyi_daolun", "tangjunyi_yuanxing", "tangjunyi_yuandao1", "tangjunyi_yuandao2", "tangjunyi_yuandao3", "tangjunyi_yuanjiao", "tangjunyi_zhexuegailun", "tangjunyi_shengmingcunzai", "tangjunyi_zhongguogudaizhexue", "tangjunyi_zhongxizhexue", "tangjunyi_yingwen", "tangjunyi_zhitingguangshu", "tangjunyi_shujian", "tangjunyi_riji", "tangjunyi_nianpu"],
        "home_intro": "新儒家学者唐君毅的哲学与文化论著、书信、日记及年谱。",
        "card_intro": "新儒家学者唐君毅的哲学与文化论著、书信、日记及年谱。",
        "intro": "唐君毅的哲学专著、文化论著、书信与日记，附何仁富、汪丽华所撰年谱，据九州出版社版《唐君毅全集》第一至三十二卷、第三十四卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "yingzhaowang": {
        "title": "鹰爪王", "author": "郑证因 著", "children": ["yzw_1", "yzw_2", "yzw_3", "yzw_4"],
        "home_intro": "民国技击小说代表作。",
        "card_intro": "民国技击小说代表作。",
        "intro": "郑证因的长篇技击小说《鹰爪王》，全七十三回，分四册。据扫描件识别整理，尚未逐字校对。",
    },
    "kant": {
        "title": "康德著作全集", "author": "［德］康德 著", "children": ["kant_huoli", "kant_ziranshi", "kant_v1_lunwen", "kant_v2_lunwen1", "kant_zhengju", "kant_mei", "kant_meng", "kant_v2_lunwen2", "kant_xingshi", "kant_chuncui2", "kant_chuncui1", "kant_daolun", "kant_dianji", "kant_chushi", "kant_shijian", "kant_panduanli", "kant_zongjiao", "kant_daode", "kant_xueke", "kant_renleixue", "kant_yongjiuheping", "kant_faxian", "kant_lishi", "kant_zhexue", "kant_shuping", "kant_luojixue", "kant_dili", "kant_jiaoyuxue"],
        "home_intro": "康德著作九卷。",
        "card_intro": "康德著作九卷。",
        "intro": "康德的三大批判及其他专著、论文，据李秋零主编《康德著作全集》九卷整理。据扫描件识别整理，尚未逐字校对。",
    },
    "sidalinquanji": {
        "title": "斯大林全集", "author": "［苏］斯大林 著", "children": ["stalin_01", "stalin_02", "stalin_03", "stalin_04", "stalin_05", "stalin_06", "stalin_07", "stalin_08", "stalin_09", "stalin_10", "stalin_11", "stalin_12", "stalin_13"],
        "home_intro": "《斯大林全集》十三卷。",
        "card_intro": "《斯大林全集》十三卷。",
        "intro": "据人民出版社版《斯大林全集》第一至十三卷整理。原扫描为繁体竖排，标点系机器按页图补入，引用请核对原书。据扫描件识别整理，尚未逐字校对。",
    },
    "makesiquanji": {
        "title": "马克思恩格斯全集", "author": "［德］马克思、恩格斯 著", "children": ["makesi_01", "makesi_02", "makesi_03", "makesi_04", "makesi_05", "makesi_06", "makesi_07", "makesi_08", "makesi_09", "makesi_10", "makesi_11", "makesi_12", "makesi_13", "makesi_15", "makesi_17", "makesi_19"],
        "home_intro": "《马克思恩格斯全集》部分卷次。",
        "card_intro": "《马克思恩格斯全集》部分卷次。",
        "intro": "据人民出版社版《马克思恩格斯全集》整理，现收第一至十三、十五、十七、十九卷。据扫描件识别整理，尚未逐字校对。",
    },
    "jiujixinkan": {
        "title": "旧籍新刊", "author": "蒋廷黻、陈嘉庚、梁启超等 著", "children": ["jjxk_dbwhs", "jjxk_jhgl", "jjxk_nqhyl", "jjxk_puxue", "jjxk_qdxsgl", "jjxk_wjslw", "jjxk_xsx", "jjxk_zgjds", "jjxk_zglsyjf", "jjxk_exiang", "jjxk_chidu", "jjxk_luandan", "jjxk_duoyu", "jjxk_jingli", "jjxk_songyuan", "jjxk_xiqu"],
        "home_intro": "近代史著与回忆录重刊。",
        "card_intro": "近代史著与回忆录重刊。",
        "intro": "《旧籍新刊》丛书所收史著、学术著作与回忆录，部分书目链接到站内已有版本。据扫描件识别整理，尚未逐字校对。",
    },
    "minjianwenxuejikan": {
        "title": "民间文学集刊", "author": "上海文化出版社等 编", "children": ["mjwx_01", "mjwx_02", "mjwx_03", "mjwx_04", "mjwx_05", "mjwx_06", "mjwx_07", "mjwx_08", "mjwx_09", "mjwx_10"],
        "home_intro": "民间故事、歌谣与研究文章。",
        "card_intro": "民间故事、歌谣与研究文章。",
        "intro": "《民间文学集刊》第一至十本。据扫描件识别整理，尚未逐字校对。",
    },
    "yuyanxuexuanyi": {
        "title": "语言学论文选译", "author": "中国科学院语言研究所等 编", "children": ["yyxxy_01", "yyxxy_02", "yyxxy_03", "yyxxy_04"],
        "home_intro": "语言学译文四辑。",
        "card_intro": "语言学译文四辑。",
        "intro": "《语言学论文选译》第一至四辑。据扫描件识别整理，尚未逐字校对。",
    },
    "hanzufengsushi": {
        "title": "汉族风俗史", "author": "徐杰舜 主编", "children": ["hzfs_1", "hzfs_2", "hzfs_3", "hzfs_4", "hzfs_5"],
        "home_intro": "从先秦到民国的汉族风俗。",
        "card_intro": "从先秦到民国的汉族风俗。",
        "intro": "《汉族风俗史》五卷。据扫描件识别整理，尚未逐字校对。",
    },
    "yuemantang": {
        "title": "越缦堂读书记", "author": "李慈铭 著", "children": ["ymt_jing", "ymt_shi", "ymt_zi", "ymt_ji", "ymt_cong"],
        "home_intro": "晚清学者李慈铭的读书札记。",
        "card_intro": "晚清学者李慈铭的读书札记。",
        "intro": "据辽宁教育出版社整理本，按经、史、子、集及丛书分编。据扫描件识别整理，尚未逐字校对。",
    },
    "wulinfangxiangzhi": {
        "title": "武林坊巷志", "author": "丁丙 辑", "children": ["wlfx_1", "wlfx_2", "wlfx_3", "wlfx_4", "wlfx_05", "wlfx_07", "wlfx_08"],
        "home_intro": "清末杭州坊巷掌故总汇。",
        "card_intro": "清末杭州坊巷掌故总汇。",
        "intro": "按坊巷辑录杭州史料。现收第一至五、七、八册，缺第六册。据扫描件识别整理，尚未逐字校对。",
    },
    "maozedongpingdian": {
        "title": "毛泽东评点", "author": "毛泽东 评点", "children": ["mzdpd_zhexue", "mzdpd_24shi", "mzdpd_lsrw", "mzdpd_sxzz", "mzdpd_shizhuanjicheng", "mzdpd_wenfujicheng", "mzdpd_shicijicheng", "mzdpd_cifu", "mzdpd_yuanqu", "mzdpd_guwen", "mzdpd_dushi", "mzdpd_tangshi", "mzdpd_songci", "mzdpd_shici", "mzdpd_mc1", "mzdpd_mc2", "mzdpd_mc3", "mzdpd_xs1", "mzdpd_xs2", "mzdpd_sanqu"],
        "home_intro": "毛泽东读诗文史书的批注与相关赏析。",
        "card_intro": "毛泽东读诗文史书的批注与相关赏析。",
        "intro": "毛泽东批注、圈阅的哲学、史书、诗词文赋与小说，以及各家赏析。据扫描件识别整理，尚未逐字校对。",
    },
    "yuanyanghudie": {
        "title": "鸳鸯蝴蝶派经典", "author": "秦瘦鸥、张恨水、徐枕亚、李涵秋等 著", "children": ["yyhd_qiuhaitang", "yyhd_xinqiuhaitang", "yyhd_tixiao", "yyhd_yuli", "yyhd_fengyuelou_1", "yyhd_fengyuelou_2", "yyhd_fengyuelou_3", "yyhd_fengyuelou_4", "yyhd_guodujing_1", "yyhd_guodujing_2", "yyhd_guodujing_3", "yyhd_hongxing", "yyhd_renjiandiyu"],
        "home_intro": "民国通俗言情小说。",
        "card_intro": "民国通俗言情小说。",
        "intro": "《鸳鸯蝴蝶派八大经典作》中收录的作品。据扫描件识别整理，尚未逐字校对。",
    },
    "qixiajingzhong": {
        "title": "奇侠精忠全传", "author": "赵焕亭", "children": ["qxjz_1", "qxjz_2", "qxjz_3", "qxjz_4", "qxjz_5"],
        "home_intro": "赵焕亭长篇武侠小说，五卷二百一十八回，以清乾嘉间名将杨遇春事迹为干。",
        "card_intro": "赵焕亭长篇武侠小说，五卷二百一十八回，以清乾嘉间名将杨遇春事迹为干。",
        "intro": "赵焕亭长篇武侠小说《奇侠精忠全传》，五卷二百一十八回。以清乾嘉间名将杨遇春事迹为干，写群侠习艺、平苗、平教乱的始末。",
    },
    "hzlz": {
        "title": "还珠楼主小说全集", "author": "还珠楼主 著", "children": ["hzlz_sshz", "hzlz_ssxz", "hzlz_emqa", "hzlz_cmzrzj", "hzlz_wdyrz", "hzlz_wdqn", "hzlz_qcsjx_1", "hzlz_qcsjx_2", "hzlz_qcsjx_3", "hzlz_qcsjx_4", "hzlz_qcsjx_5", "hzlz_qcsjx_6", "hzlz_yhzqj_1", "hzlz_yhzqj_2", "hzlz_yhzqj_3", "hzlz_bsx_1", "hzlz_bsx_2", "hzlz_mhxy", "hzlz_qmssx", "hzlz_llxy", "hzlz_tdz", "hzlz_yryws", "hzlz_hsl_1", "hzlz_hsl_2", "hzlz_hmy", "hzlz_dxdlz_1", "hzlz_dxdlz_2", "hzlz_dsg_1", "hzlz_dsg_2", "hzlz_wlgx", "hzlz_nxymz", "hzlz_hzsw", "hzlz_xgmzz", "hzlz_bsyxp", "hzlz_tsfx", "hzlz_zlxy", "hzlz_dmyx", "hzlz_bhtlj", "hzlz_jxsy", "hzlz_lssy", "hzlz_glyrz", "hzlz_hhe", "hzlz_jm", "hzlz_yxgj", "hzlz_swg", "hzlz_l", "hzlz_yfz", "hzlz_df"],
        "home_intro": "还珠楼主的武侠小说与历史小说，收《青城十九侠》《蛮荒侠隐》《云海争奇记》《蜀山剑侠后传》等，据《还珠楼主小说全集》。",
        "card_intro": "还珠楼主的武侠小说与历史小说，收《青城十九侠》《蛮荒侠隐》《云海争奇记》《蜀山剑侠后传》等，据《还珠楼主小说全集》。",
        "intro": "据《还珠楼主小说全集》整理，收蜀山系列别传、《青城十九侠》等武侠小说及《杜甫》《岳飞传》等历史小说。《蜀山剑侠传》十卷另见“20世纪中文小说100强”。",
    },
}
# 2026-12 批量整理的丛书与多卷本
for _k, _t, _a, _ch, _lb, _in in (
    ("chatumingren", "插图本名人名传丛书", "徐志摩、朱自清、萧红、郁达夫 著", ["ctmr_xuzhimo", "ctmr_zhuziqing", "ctmr_xiaohong", "ctmr_yudafu"], {}, "中国社会科学出版社“插图本名人名传丛书”：从徐志摩、朱自清、萧红、郁达夫本人的文字中选编的自述体传记。"),
    ("wenyicongshu", "文艺丛书", "陶钝、赵树理等 著", ["wycs_xiaoliangkou", "wycs_xiaozhuzi", "wycs_qinfeiji", "wycs_chunzhong", "wycs_xiuhuajin", "wycs_hamahuangdi", "wycs_bianlaoda", "wycs_jinjunmamei"], {}, "通俗读物出版社《文艺丛书》八册：短篇小说、曲艺、民间故事与歌谣。"),
    ("quyixuan", "曲艺选", "百花文艺出版社 编", ["quyi_01", "quyi_02", "quyi_03", "quyi_04", "quyi_05", "quyi_06", "quyi_07", "quyi_08", "quyi_09", "quyi_10"], {}, "百花文艺出版社《曲艺选》十集：京韵大鼓、单弦、相声、天津时调与唱词。"),
    ("zengguofanquanji", "曾国藩全集", "曾国藩 著", ["zgf_01", "zgf_02", "zgf_03", "zgf_04", "zgf_05", "zgf_06", "zgf_07", "zgf_08", "zgf_09", "zgf_10", "zgf_11", "zgf_12"], {}, "辽宁民族出版社《曾国藩全集》十二册：奏稿、诗文钞、书札、杂著、日记类钞、年谱与家书等。"),
    ("zengwenzhengong", "曾文正公全集", "曾国藩 著，李瀚章 编纂，李鸿章 校勘", ["zwzg_1", "zwzg_2", "zwzg_3", "zwzg_4", "zwzg_5", "zwzg_6", "zwzg_7", "zwzg_8"], {}, "吉林人民出版社《曾文正公全集》八部：奏稿、批牍、诗文、书札、杂钞、诗钞、日记与家书。"),
    ("ouyangyuqian", "欧阳予倩作品", "欧阳予倩 著", ["oyyq_juzuoxuan", "oyyq_xiquxuan", "oyyq_lunwenji", "oyyq_xuanji"], {}, "戏剧家欧阳予倩的话剧剧本、戏曲剧本与戏剧论文选集。"),
    ("huajixiaoxi", "滑稽小戏", "张冶儿 等 口述", ["huaji_1", "huaji_2", "huaji_3"], {}, "传统滑稽戏小戏剧本三辑，据艺人口述与记录整理。"),
    ("maodunwenxuejiang", "茅盾文学奖", "魏巍、姚雪垠、路遥等 著", ["mdj_0101", "mdj_0102", "mdj_0103", "mdj_0104_1", "mdj_0104_2", "mdj_0104_3", "mdj_0104_4", "mdj_0104_5", "mdj_0105", "mdj_0106", "mdj_0201", "mdj_0202", "mdj_0203", "mdj_0301", "mdj_0302", "mdj_0303", "mdj_0304", "huoda_butianlie", "huoda_hongchen", "huoda_guoshang", "huoda_qinhuangfuzi", "huoda_bigenglihen", "mdj_0305", "mdj_0306", "mdj_0307", "mdj_0401_1", "mdj_0401_2", "mdj_0401_3", "mdj_0402_1", "mdj_0402_2", "mdj_0402_3", "mdj_0403", "mdj_0404", "mdj_0501", "mdj_0502", "mdj_0503_1", "mdj_0503_2", "mdj_0503_3", "mdj_0504", "mdj_0601", "mdj_0602", "mdj_0603", "mdj_0604", "mdj_0605", "mdj_0606", "mdj_0607", "mdj_0608", "mdj_0701", "mdj_0702", "mdj_0703", "mdj_0704", "mdj_0801", "mdj_0802", "mdj_0803", "mdj_0804", "mdj_0805", "mdj_0806", "mdj_0901", "mdj_0902", "mdj_0903", "mdj_0904", "lipeifu_yangdemen", "lipeifu_chengdedeng", "mdj_0905", "mdj_0906", "mdj_0907", "mdj_1001", "mdj_1002", "mdj_1003", "mdj_1004", "mdj_1005", "mdj_1006", "mdj_1007", "mdj_1101", "mdj_1102", "mdj_1103", "mdj_1104", "mdj_1105", "mdj_1106"], {"mdj_0101": "第一届", "mdj_0102": "第一届", "mdj_0103": "第一届", "mdj_0104_1": "第一届", "mdj_0104_2": "第一届", "mdj_0104_3": "第一届", "mdj_0104_4": "第一届", "mdj_0104_5": "第一届", "mdj_0105": "第一届", "mdj_0106": "第一届", "mdj_0201": "第二届", "mdj_0202": "第二届", "mdj_0203": "第二届", "mdj_0301": "第三届", "mdj_0302": "第三届", "mdj_0303": "第三届", "mdj_0304": "第三届", "huoda_butianlie": "相关作品", "huoda_hongchen": "相关作品", "huoda_guoshang": "相关作品", "huoda_qinhuangfuzi": "相关作品", "huoda_bigenglihen": "相关作品", "mdj_0305": "第三届", "mdj_0306": "第三届", "mdj_0307": "第三届", "mdj_0401_1": "第四届", "mdj_0401_2": "第四届", "mdj_0401_3": "第四届", "mdj_0402_1": "第四届", "mdj_0402_2": "第四届", "mdj_0402_3": "第四届", "mdj_0403": "第四届", "mdj_0404": "第四届", "mdj_0501": "第五届", "mdj_0502": "第五届", "mdj_0503_1": "第五届", "mdj_0503_2": "第五届", "mdj_0503_3": "第五届", "mdj_0504": "第五届", "mdj_0601": "第六届", "mdj_0602": "第六届", "mdj_0603": "第六届", "mdj_0604": "第六届", "mdj_0605": "第六届", "mdj_0606": "第六届", "mdj_0607": "第六届", "mdj_0608": "第六届", "mdj_0701": "第七届", "mdj_0702": "第七届", "mdj_0703": "第七届", "mdj_0704": "第七届", "mdj_0801": "第八届", "mdj_0802": "第八届", "mdj_0803": "第八届", "mdj_0804": "第八届", "mdj_0805": "第八届", "mdj_0806": "第八届", "mdj_0901": "第九届", "mdj_0902": "第九届", "mdj_0903": "第九届", "mdj_0904": "第九届", "lipeifu_yangdemen": "相关作品", "lipeifu_chengdedeng": "相关作品", "mdj_0905": "第九届", "mdj_0906": "第九届", "mdj_0907": "第九届", "mdj_1001": "第十届", "mdj_1002": "第十届", "mdj_1003": "第十届", "mdj_1004": "第十届", "mdj_1005": "第十届", "mdj_1006": "第十届", "mdj_1007": "第十届", "mdj_1101": "第十一届", "mdj_1102": "第十一届", "mdj_1103": "第十一届", "mdj_1104": "第十一届", "mdj_1105": "第十一届", "mdj_1106": "第十一届"}, "第一至十一届茅盾文学奖获奖作品及相关作品，按届次排列。"),
    ("huangjiangnvxia", "荒江女侠", "顾明道 著", ["hjnx_1", "hjnx_2", "hjnx_3", "hjnx_4"], {}, "顾明道的长篇武侠小说《荒江女侠》，四卷。"),
    ("shashibiyaquanji", "莎士比亚全集", "［英］威廉·莎士比亚（William Shakespeare） 著，朱生豪等 译", ["sszy_1", "sszy_2", "sszy_3", "sszy_4", "sszy_5", "sszy_6", "sszy_7", "sszy_8", "sszy_buyi"], {}, "译林出版社《莎士比亚全集（增订本）》八卷，另附其他版本中的序言、传略、年表等补遗。"),
    ("xiaohongquanji", "萧红全集", "萧红 著", ["xiaohong_1", "xiaohong_2", "xiaohong_3", "xiaohong_buyi"], {}, "萧红的小说、散文、诗歌、戏剧与书信，三卷全集另附补遗。"),
):
    COLLECTIONS[_k] = {"title": _t, "author": _a, "children": _ch, "labels": _lb, "home_intro": _in, "card_intro": _in,
                       "intro": _in + "据扫描件识别整理，尚未逐字校对。"}
COLLECTION_OF = {}
for _k in LOCAL_BOOKS:
    if _k.startswith("nobel_"):
        _c = next(c for c in COLLECTIONS.values() if c["title"] == "诺贝尔文学奖")
        _c["children"].append(_k)
        _c["intro"] = re.sub(r"1901—\d{4}", "1901—" + _k[6:10], _c["intro"])
        if "labels" in _c:
            _c["labels"][_k] = _k[6:10] + " 年"
for _c in COLLECTIONS.values():      # 本地登记的书按年份插回原位
    if _c["title"] == "诺贝尔文学奖":
        _c["children"].sort()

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


class Note(str):
    """带确定位置的注释（正文里原有的注号处）。"""
    pos = None


MARK_LEAD = re.compile(r"^(?:[①-⓿❶-❿㉑-㊿]|[®©]|[\[〔［]\s*\d{1,4}\s*[\]〕］]|\d{1,3}[.．、](?!\d)|\d{1,2}(?=[〔《“‘\u4e00-\u9fff])|〔\s*\d{1,4}\s*〕|【\d{1,4}】|（\d{1,3}）|\(\d{1,3}\))")


def bare_ref(n):
    return re.compile(rf"(?:(?<=[。！？；，：”’」）》]){n}(?![\d.．\-—～年月日世纪卷页章节个种次])"
                      rf"|(?<=[\u4e00-\u9fff]){n}(?=[。！？；，]))")


def find_ref(text, mark):
    """正文里与注号 mark 对应的位置 (起点, 长度)；方括号、六角括号、实心括号视为同一编号。"""
    k = text.find(mark)
    if k >= 0:
        return k, len(mark)
    n = re.fullmatch(r"[\[〔【［]\s*(\d+)\s*[\]〕】］]", mark)
    m = n and re.search(rf"[\[〔【［]\s*{n[1]}\s*[\]〕】］]", text)
    d = re.fullmatch(r"(\d{1,3})[.．、]?", mark)
    if d:                               # “1.……”式尾注：正文里的注号是紧跟标点或引号的裸数字
        m = bare_ref(d[1]).search(text)
    return (m.start(), len(m[0])) if m else None


def add_marked_note(chunk, text):
    """“注号：①……”：上一段原文里有同样的注号时，去掉原文中的注号，把注释挂在该处；找不到则照录（含注号）。"""
    m = MARK_LEAD.match(text)
    o = chunk.get("o")
    ref = find_ref(o, m.group(0)) if m and o is not None else None
    if ref is None:
        chunk["notes"].append(Note(text))
        return
    k, size = ref
    size_lead = len(m.group(0))
    chunk["o"] = o[:k] + o[k + size:]
    for old in chunk["notes"]:
        if getattr(old, "pos", None) is not None and old.pos > k:
            old.pos = max(k, old.pos - size)
    note = Note(text[size_lead:].lstrip(" 　：:、.．") or text)
    note.pos = k
    chunk["notes"].append(note)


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
                spk = None
                if o.startswith("**") and "**：" in o:      # 剧本台词：**说话人**：台词；说话人加粗
                    spk, _, rest = o[2:].partition("**：")
                    o = spk + "：" + rest
                elif o.startswith("**") and re.match(r"\*\*[^*]+\*\*(?:[^：]{0,20}：|[　（〔/])", o):      # **说话人**（动作）：台词，或 **说话人**　台词
                    m = re.match(r"\*\*([^*]+)\*\*(.*)$", o, re.S)
                    spk, o = m.group(1), m.group(1) + m.group(2)
                cur["chunks"].append({"o": o, "t": t, "notes": [], **({"spk": spk} if spk else {})})
            elif ln.startswith("引："):      # 独立成段的引文：整段缩进，与正文区分
                cur["chunks"].append({"o": ln[2:].strip(), "t": None, "quote": True, "notes": []})
            elif ln.startswith("小题："):      # 篇内小标题：页内黑体显示，不进目录
                cur["chunks"].append({"o": ln[3:].strip(), "t": None, "subh": True, "notes": []})
            elif ln.startswith("引诗："):      # 引文里的诗行：引文的灰色，同时居中
                cur["chunks"].append({"o": ln[3:].strip(), "t": None, "verse": True, "quote": True, "notes": []})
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
            elif ln.startswith("注号："):
                add_marked_note(cur["chunks"][-1], ln[3:].strip())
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
# 剧本：只在剧本正文页把（…）舞台提示显示为小字灰体（序言、导读里的括号不动）
PLAY_PAGES = {"nobel_2023c": ("p03", "p04", "p05", "p06"), "nobel_2023d": ("p05", "p06", "p07", "p08", "p09")}
PAREN_STAGE_BOOKS.update(PLAY_PAGES)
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
_SUB_FIRST = re.compile(rf"^第{_N}+(部分|[部编卷篇集辑章回话讲课节幕场段项目])")
_SUB_LEAD = re.compile(rf"^([卷部编篇]){_N}+")
_SUB_PAREN = re.compile(rf"^[（(]\s*(?:{_N}+|[IVXLivxl]+)\s*[）)]")
_SUB_NUMBERED = re.compile(rf"^({_N}+|[IVXLivxl]+|[Ⅰ-Ⅻⅰ-ⅻ]+)(?:[、．.]|\s|$)")
_SUB_STEM = re.compile(r"^[甲乙丙丁戊己庚辛壬癸](?:[、．.]|\s)")      # 甲、乙、丙……
_SUB_CAP = re.compile(r"^[壹贰叁肆伍陆柒捌玖拾]+(?:[、．.]|\s)")      # 壹、贰、叁……


def sub_kind(t):
    """标题的“样式”：第#章、第#部、一（中文序号）、1（阿拉伯序号）……；没有编号的标题归为 u。"""
    if re.fullmatch(r"[上中下][册卷部篇]", t):      # 上册/下册、上卷/下卷：与“第#卷”同为分部层，其下的章作下一级
        return "第#卷"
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
    if _SUB_STEM.match(t):
        return "jia"
    if _SUB_CAP.match(t):
        return "cap"
    m = _SUB_NUMBERED.match(t)
    if m:
        c = m.group(1)[0]
        return "ar" if c in "0123456789０１２３４５６７８９" else "cn" if c in "一二三四五六七八九十百零〇两" else "ro"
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
                stack = [part, "u2"]      # 部下的无编号标题（篇名）：其后的“一　标题”“二　标题”是它的下一级
                depth.setdefault("u2", depth[part] + 1)
                continue
            stack, part, last_u = ["u"], None, t
            depth.setdefault("u", 1)
            out.append(1)
            continue
        if k in stack:
            del stack[stack.index(k) + 1:]
        else:
            if stack and stack[-1] == "u" and ((not sub_pure(t) and k not in ("q", "ar", "pa", "pc")) or _FRONT_TITLE.search(last_u)):      # “译本序”之后的一、二、三是正文章节，不是序的下一级
                stack = []
            stack.append(k)
        depth.setdefault(k, len(stack))
        out.append(depth[k])
        if k in _PART_KINDS:
            part = k
    return out


def sub_toc_html(items, numeric, force_child=False):
    """左侧目录里当前页的小目录。items=[(节序号, 显示html, 原标题)]。
    层级由 infer_sub_depths 按本页各节标题的先后顺序推出（一个目录页常是独立的一部书，不跨页推）；每深一层缩进一级、字号再小一级；
    全是数字或没有层级的小目录仍按原来的平铺。"""
    flat = (f'<ul class="sub{" num" if numeric else ""}">' + "".join(f'<li><a href="#e{k}">{h}</a></li>' for k, h, _t in items) + "</ul>")
    if numeric:
        return flat
    items = split_compound(items)
    if force_child:      # 篇内小标题（k 形如 “3h12”）一律作前一个“节”标题的下一级；节标题的层级不受小标题影响
        inner = [isinstance(k_, str) and "h" in k_ for k_, _h, _t in items]
        sec_ds = iter(infer_sub_depths([t for (_k, _h, t), x in zip(items, inner) if not x]))
        ds, top = [], 1
        for x in inner:
            if x:
                ds.append(top + 1)
            else:
                top = next(sec_ds)
                ds.append(top)
    else:
        ds = infer_sub_depths([t for _k, _h, t in items])
    seen = {}      # 节名写成“父标题　子标题”的（如“一、墨家思想　参考资料”）：作父标题的下一级，只显示后半
    for i, (k, h, t) in enumerate(items):
        cut = [j for j, c in enumerate(t) if c == "\u3000" and t[:j] in seen]
        if cut and t[cut[-1] + 1:]:
            head, tail = t[:cut[-1]], t[cut[-1] + 1:]
            ds[i] = ds[seen[head]] + 1
            items[i] = (k, h.split("\u3000", head.count("\u3000") + 1)[-1], tail)
        seen.setdefault(t, i)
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
if(d[0]==='g'){li.className='grp'+(d[3]===2?' sub':'');li.textContent=d[1];
if(d[3]!==2&&D.some(function(e){return e[3]>1}))li.className+=' top';}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[3]>1)li.className='lv'+d[3];
if(d[1]===cur){li.className+=' cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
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
    # 有分组的书，目录里组名作上一级、组内各页缩进一级，页名前重复的组名（或“卷一”“第一部”）省去。
    # 归属以 pages.json 的分组为准（组后面不属于该组的页不缩进）；没有 pages.json 的书，组名之后的页都算组内
    gmap = {}
    if any(sl_ is None for sl_, _t in spec["pages"]):
        pj = ROOT / f"sources/{bslug}/pages.json"
        if pj.exists():
            gmap = {p_[0]: p_[2] for p_ in json.loads(pj.read_text(encoding="utf8")) if len(p_) > 2}
        if not gmap:
            g_ = None
            for sl_, tt_ in spec["pages"]:
                if sl_ is None:
                    g_ = tt_
                else:
                    gmap[sl_] = g_
    # 每个分组都只有一篇同名页时，分组没有意义，目录直接平排
    members = collections.defaultdict(list)
    for sl_, tt_, _f in pages:
        if sl_ is not None and gmap.get(sl_):
            members[gmap[sl_]].append(tt_)
    if members and all(v_ == [g_] for g_, v_ in members.items()):
        pages = [p_ for p_ in pages if p_[0] is not None]
        gmap = {}
    avail = [i for i, (_, _, f) in enumerate(pages) if f]

    def short(sl_, tt_):
        g_ = gmap.get(sl_)
        if g_ and tt_ != g_:
            m_ = re.match(r"((?:卷|第)[一二三四五六七八九十百\d上中下]+[卷部编篇集辑]?)[　 ]", g_)
            for pre in (g_, g_.split("　")[-1], m_.group(1) if m_ else None):
                if pre and tt_.startswith((pre + "　", pre + " ")) and tt_[len(pre):].strip("　 "):
                    return tt_[len(pre):].lstrip("　 ")
        return tt_

    # 页名是“卷一第三章”这类的，再按卷分一级
    num_ = "[一二三四五六七八九十百零〇\\d]+"
    subof = {}
    for sl_, tt_, _f in pages:
        m_ = sl_ is not None and re.match(rf"((?:卷{num_}|第{num_}卷))[　 ]?(?=第{num_}[章节回])", short(sl_, tt_))
        if m_:
            subof[sl_] = (gmap.get(sl_), m_.group(1), m_.end())
    cnt_ = collections.Counter(v_[:2] for v_ in subof.values())
    subof = {k_: v_ for k_, v_ in subof.items() if cnt_[v_[:2]] > 1}
    # sources/<slug>/subgroups.json：{页: 中间一级的名字}（卷、部等）；页名以它开头的，目录里省去
    sj_ = ROOT / f"sources/{bslug}/subgroups.json"
    if sj_.exists():
        for sl_, name_ in json.loads(sj_.read_text(encoding="utf8")).items():
            tt_ = next(t_ for s_, t_, _f in pages if s_ == sl_)
            sh_ = short(sl_, tt_)
            cut_ = len(sh_) - len(sh_[len(name_):].lstrip("　 ")) if sh_.startswith(name_) else (len(sh_) - len(sh_.split(name_, 1)[1]) if name_ in sh_ else 0)
            subof[sl_] = (gmap.get(sl_), name_, cut_)

    def toc_name(sl_, tt_):
        return short(sl_, tt_)[subof[sl_][2]:] if sl_ in subof else short(sl_, tt_)

    cells, total = [], 0
    last_sub, in_grp = None, False
    for i, (slug, title, files) in enumerate(pages):
        if slug is None:
            wide = ' style="grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get("wide_index") else ""
            cells.append(f'</ul><h3 class="grp">{esc(title)}</h3><ul class="vols"{wide}>')
            last_sub, in_grp = None, True
            continue
        if in_grp and gmap and not gmap.get(slug):      # 分组之后不属于任何组的页（附录等）另起一栏，免得看着像末组的
            wide = ' style="margin-top:2.2em;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get("wide_index") else ' style="margin-top:2.2em"'
            cells.append(f'</ul><ul class="vols"{wide}>')
            last_sub, in_grp = None, False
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
        if slug in PLAY_PAGES.get(bslug, ()):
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
        sub_ = subof.get(slug, (None, None))[:2]
        if sub_ != (last_sub or (None, None)):
            wide = ' style="grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get("wide_index") else ""
            cells.append((f'</ul><h4 class="grp">{esc(sub_[1])}</h4>' if sub_[1] else "</ul>") + f'<ul class="vols"{wide}>')
        last_sub = sub_
        cells.append(f'<li class="ok"><a href="{slug}.html">{title_h(toc_name(slug, title))}{small}</a></li>')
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
                        if ch.get("spk") and body.startswith(esc(ch["spk"])):
                            body = f'<strong class="spk">{esc(ch["spk"])}</strong>' + body[len(esc(ch["spk"])):]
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
                      if not t2.strip():      # 夹注单独成句、没有白话：不设悬浮
                          spans += ed_html(shown, ed_state)
                          continue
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
            data, sub, side_sub = [], "", (None, None)
            for pi, (sl, tt, page_files) in enumerate(pages):
                if sl is None:
                    data.append(["g", tt])
                    side_sub = (None, None)
                    continue
                if (sl == slug or page_files) and subof.get(sl, (None, None))[:2] != side_sub:
                    side_sub = subof.get(sl, (None, None))[:2]
                    if side_sub[1]:
                        data.append(["g", side_sub[1]] + (["", 2] if side_sub[0] else []))
                depth = [1 + bool(gmap.get(sl)) + (sl in subof)]
                depth = depth if depth[0] > 1 else []
                if sl == slug:
                    if spec.get("sub_toc", True):
                        labels = spec.get("sub_labels", {}).get(slug)
                        subs = [(k, s_) for k, s_ in enumerate(secs, 1) if not (s_["title"] == title and (not s_["chunks"] or (spec.get("skip_lead_toc") and not (slug in spec.get("subh_toc", ()) and any(c_.get("subh") for c_ in s_["chunks"]))))) and not (bslug == "gujintangai" and s_["title"] == "正文") and not (spec.get("sub_single") and s_["title"] == title)]
                        numeric = (sum(1 for _k, s_ in subs if s_["title"].isdigit()) * 2 > len(subs) and not spec.get("sub_vertical")
                                   and not any(s_["title"].startswith("第") for _k, s_ in subs))      # 有“第N章”时序号作下一级
                        items = []
                        for k, s_ in subs:
                            if not (s_["title"] == title and spec.get("skip_lead_toc")):      # 与页名相同的首节不重复列出，但它里面的小标题照列
                                items.append((k, ed_plain(esc(labels[k - 1] if labels and k - 1 < len(labels) else s_["title"])), "上卷" if s_["title"] in spec.get("toc_parts", {}).get(slug, ()) else s_["title"]))      # toc_parts：没有“卷/部”字样的分组标题，按分部层处理
                            for ci_, c_ in enumerate(s_["chunks"]):      # 篇内带编号的小标题（一、二、（一）、第一章……）也进目录
                                if c_.get("subh") and (sub_kind(c_["o"]) != "u" or slug in spec.get("subh_toc", ())) and not (_FRONT_TITLE.search(s_["title"]) and sub_pure(c_["o"])):      # 序、前言里的“一、二、三”不进目录，免得后面的章被当成它们的下一级
                                    items.append((f"{k}h{ci_}", ed_plain(esc(c_["o"])), c_["o"]))
                        if len(items) >= (1 if spec.get("sub_single") else 2):
                            sub = sub_toc_html(items, numeric, force_child=slug in spec.get("subh_toc", ()))
                    cur_entry = ["l", ("index" if single else sl) + ".html", title_h(toc_name(sl, tt))]
                    data.append(cur_entry + depth)
                elif page_files:
                    data.append(["l", f"{sl}.html", title_h(toc_name(sl, tt))] + depth)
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
INITIAL.setdefault("插", "C")
INITIAL.setdefault("文", "W")
INITIAL.setdefault("曲", "Q")
INITIAL.setdefault("曾", "Z")
INITIAL.setdefault("欧", "O")
INITIAL.setdefault("滑", "H")
INITIAL.setdefault("茅", "M")
INITIAL.setdefault("荒", "H")
INITIAL.setdefault("莎", "S")
INITIAL.setdefault("萧", "X")
INITIAL.setdefault("厚", "H")
INITIAL.setdefault("柔", "R")
INITIAL.setdefault("漫", "M")
INITIAL.setdefault("希", "X")
INITIAL.setdefault("少", "S")
INITIAL.setdefault("蒂", "D")
INITIAL.setdefault("六", "L")
INITIAL.setdefault("福", "F")
INITIAL.setdefault("魔", "M")
INITIAL.setdefault("克", "K")
INITIAL.setdefault("创", "C")
INITIAL.setdefault("邪", "X")
INITIAL.setdefault("不", "B")
INITIAL.setdefault("查", "C")
INITIAL.setdefault("朝", "C")
INITIAL.setdefault("苔", "T")
INITIAL.setdefault("爱", "A")
INITIAL.setdefault("磨", "M")
INITIAL.setdefault("幸", "X")
INITIAL.setdefault("约", "Y")
INITIAL.setdefault("戈", "G")
INITIAL.setdefault("豪", "H")
INITIAL.setdefault("诺", "N")
def title_key(title):
    """书名里参与索引和排序的部分：去掉开头的引号、书名号、括号等符号。"""
    return re.sub(r"^[\W_]+", "", title) or title


for _m in LOCAL_BOOKS.values():
    INITIAL.setdefault(title_key(_m["title"])[0], _m["initial"])
INITIAL.setdefault("花", "H")
INITIAL.setdefault("特", "T")
INITIAL.setdefault("第", "D")
INITIAL.setdefault("涅", "N")
INITIAL.setdefault("十", "S")
INITIAL.setdefault("你", "N")
INITIAL.setdefault("伟", "W")
INITIAL.setdefault("挑", "T")
INITIAL.setdefault("罗", "L")
INITIAL.setdefault("孤", "G")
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
INITIAL.setdefault("狄", "D")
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
INITIAL.setdefault("还", "H")
INITIAL.setdefault("奇", "Q")
INITIAL.setdefault("鸳", "Y")
INITIAL.setdefault("越", "Y")
INITIAL.setdefault("汉", "H")
INITIAL.setdefault("语", "Y")
INITIAL.setdefault("民", "M")
INITIAL.setdefault("斯", "S")
INITIAL.setdefault("鹰", "Y")
INITIAL.setdefault("郑", "Z")
INITIAL.setdefault("陶", "T")
INITIAL.setdefault("韬", "T")
INITIAL.setdefault("瞿", "Q")
INITIAL.setdefault("施", "S")
INITIAL.setdefault("郁", "Y")
INITIAL.setdefault("周", "Z")
INITIAL.setdefault("徐", "X")
INITIAL.setdefault("殷", "Y")
INITIAL.setdefault("钱", "Q")
INITIAL.setdefault("裴", "P")
INITIAL.setdefault("靳", "J")
for _c, _i in (("吕", "L"), ("傅", "F"), ("叶", "Y"), ("林", "L"), ("方", "F")):
    INITIAL.setdefault(_c, _i)
INITIAL.setdefault("钟", "Z")
INITIAL.setdefault("闻", "W")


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


def build_catalog():
    """总目录：全部条目的列表（不带简介），按书名首字拼音首字母分组；多级目录里的书列在所属目录之下。
    直接取自 BOOKS / POETRY / COLLECTIONS，新增条目随构建自动列入。"""
    leaves = set()

    def item(key, b):
        line = f'<a href="../{key}/index.html">{esc(b["title"])}</a><span>{esc(b["author"])}</span>'
        if key not in COLLECTIONS:
            leaves.add(key)
            return f"<li>{line}</li>"
        sub = []
        for k0 in COLLECTIONS[key]["children"]:
            if isinstance(k0, dict):              # 还没有内容的占位条目不列
                continue
            k = DUP_OF.get(k0, k0)
            sub.append(item(k, COLLECTIONS[k] if k in COLLECTIONS else POETRY[k]))
        return f'<li>{line}<ul>{"".join(sub)}</ul></li>'

    def order(entry):
        title = title_key(entry[1]["title"])
        letter = "0-9" if title[0] in "0123456789" else INITIAL[title[0]]
        return letter, title.encode("gb18030")      # GB 编码的常用字区按拼音排列

    top = ([(b["slug"], b) for b in BOOKS] + [(k, v) for k, v in POETRY.items() if k not in COLLECTION_OF]
           + [(k, c) for k, c in COLLECTIONS.items() if "parent" not in c])
    groups = {}
    for key, b in sorted(top, key=order):
        groups.setdefault(order((key, b))[0], []).append(item(key, b))
    jump = "".join(f'<a href="#l{c}">{c}</a>' for c in groups)
    lists = "".join(f'<h3 class="grp" id="l{c}">{c}</h3><ul class="catalog">{"".join(v)}</ul>' for c, v in groups.items())
    body = f"""<header class="top">
{crumbs([("现代文库", "../../index.html"), ("总目录", None)])}
<h1>总目录<small>共 {len(leaves)} 种</small></h1>
</header>
<main><nav class="catalog-jump" aria-label="按首字母跳转">{jump}</nav>{lists}</main>"""
    (BOOKS_OUT / "zongmulu").mkdir(parents=True, exist_ok=True)
    (BOOKS_OUT / "zongmulu" / "index.html").write_text(page("总目录", body, "../../"), encoding="utf8")


def build_home():
    def card(href, b):
        first = title_key(b["title"])[0]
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
<div class="letters" id="letter-bar" role="group" aria-label="按书名首字拼音首字母浏览"><a class="letter-all" href="books/zongmulu/index.html">总目录</a>{letters}</div>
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
    build_catalog()
    build_home()
    print("done", dict(ANCHOR_STATS))

# 给新书分配发布分区（写回 shards.json，随书一起提交；见 tools/shard.py）
if __name__ == "__main__":
    __import__("runpy").run_path(str(ROOT / "tools/shard.py"))["assign"]()
