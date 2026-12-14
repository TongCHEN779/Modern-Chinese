"""OCR 暂存文件的通用后处理。

merge_wrapped：OCR 对缩进的整块引文（题词、书信、小说引文等）不合并行，每个版面行成了一个短“段落”，
网页上就是一串宽度不对的短段。这里把这类连续的短行（多数不以句末标点收尾）并成一段 引：（缩进块）。
"""
import re

END = tuple("。！？”’）」』…—；：.!?\")")


def _cjk_ratio(t):
    return sum(1 for c in t if "一" <= c <= "鿿") / max(len(t), 1)


def _ok(l):
    if not l.startswith("原："):
        return False
    t = l[2:]
    return 10 <= len(t) <= 45 and not t.startswith("〔") and _cjk_ratio(t) >= 0.4


BODY = ("原：", "引：", "诗：")


def merge_wrapped(lines, anchors=None, explicit=False, quote=True):
    """lines: 一节的暂存行；anchors: {n: (para, pre)}（para 是正文行（原/引/诗）的序号）。返回 (新 lines, 新 anchors)。
    explicit=False：靠文字猜（连续短行、多数不以句末标点收尾）；explicit=True：暂存文件已按版面缩进标出 引： 行，只做合并。
    quote=False：靠文字猜出来的逐行成段块并成普通段 原：（小说、剧本、演讲里的折行正文，不是引文）；版面标出的 引： 不受影响。"""
    out, remap, k_old, k_new = [], {}, 0, 0
    in_notes = False
    i, n = 0, len(lines)

    def emit_group(group, joiner_prefix="引："):
        nonlocal k_old, k_new
        for q in range(len(group)):
            remap[k_old + q] = k_new
        k_old += len(group)
        k_new += 1
        out.append(joiner_prefix + "".join(x[2:] for x in group))

    while i < n:
        l = lines[i]
        if l == "小题：注释":
            in_notes = True
        if not in_notes and explicit and l.startswith("引："):
            j = i + 1
            while j < n and lines[j].startswith("引："):
                # 上一行以句末标点收尾且比再上一行短得多：上一段在这里结束，另起一段
                if lines[j - 1].endswith(END) and len(lines[j - 1]) < 0.8 * (len(lines[j - 2]) if j - 2 >= i else len(lines[j - 1]) + 1) :
                    break
                j += 1
            emit_group(lines[i:j])
            i = j
            continue
        if not in_notes and _ok(l):
            j = i
            while j < n and _ok(lines[j]):
                j += 1
            run = lines[i:j]
            if not run[-1].endswith(END) and j < n and lines[j].startswith("原：") and len(lines[j]) - 2 < 10 and lines[j].endswith(END) and not lines[j].startswith("原：〔"):
                run.append(lines[j]); j += 1      # 块的最后一行常常很短（“时，规定了她自己。”）
            wrapped = [x for x in run if not x.endswith(END)]
            if len(wrapped) >= 2 and len(wrapped) * 2 >= len(run):
                first = next(q for q, x in enumerate(run) if not x.endswith(END))
                last = max(q for q, x in enumerate(run) if not x.endswith(END))
                end = min(last + 1, len(run) - 1)
                for x in run[:first]:
                    out.append(x); remap[k_old] = k_new; k_old += 1; k_new += 1
                emit_group(run[first:end + 1], "引：" if quote else "原：")
                for x in run[end + 1:]:
                    out.append(x); remap[k_old] = k_new; k_old += 1; k_new += 1
                i = j
                continue
        if l.startswith(BODY):
            remap[k_old] = k_new
            k_old += 1
            k_new += 1
        out.append(l)
        i += 1
    if anchors:
        anchors = {nn: ((remap.get(p, p) if p is not None else None), pre) for nn, (p, pre) in anchors.items()}
    return out, anchors


def join_full(lines, anchors=None):
    """版面行宽几乎一致（话剧、书信等整段按版面行折行）的节：一行写满了行宽、又不以句末标点收尾，就并入下一行。
    行宽 W 取本节 18–45 字之间最常见的行长（要求足够多）。返回 (新 lines, 新 anchors)。"""
    import collections
    body = [l for l in lines if l.startswith("原：") and not l.startswith("原：〔")]
    cnt = collections.Counter(len(l) - 2 for l in body)
    best = max(range(18, 46), key=lambda w: cnt[w] + cnt[w - 1], default=None)
    if best is None or cnt[best] + cnt[best - 1] < max(8, 0.05 * len(body)):
        return lines, anchors
    W = best
    out, remap, k_old, k_new, in_notes = [], {}, 0, 0, False
    for l in lines:
        if l == "小题：注释":
            in_notes = True
        merge = (not in_notes and out and out[-1].startswith("原：") and l.startswith("原：") and not l.startswith("原：〔")
                 and W - 4 <= len(out[-1]) - 2 <= W + 2 and not out[-1].endswith(END))
        if l.startswith(BODY):
            remap[k_old] = k_new - 1 if merge else k_new
            k_old += 1
            if not merge:
                k_new += 1
        if merge:
            out[-1] += l[2:]
        else:
            out.append(l)
    if anchors:
        anchors = {nn: ((remap.get(p, p) if p is not None else None), pre) for nn, (p, pre) in anchors.items()}
    return out, anchors


def demote_short_quotes(lines, maxlen=30, minlen=12):
    """版面上缩进的孤立短行（不足 maxlen 字、不以句末标点收尾，前后都是普通段）多半是副题、署名、机构名之类，不是引文：改回 原：。
    不足 minlen 字的更不是整块引文；成块的引文总有句末标点或更长，不受影响。行数不变，脚注锚点不用改。"""
    out = []
    for i, l in enumerate(lines):
        if l.startswith("引：") and (len(l) - 2 < minlen or (len(l) - 2 < maxlen and not l.endswith(END) and not l.endswith(("，", "、")))):
            l = "原：" + l[2:]
        out.append(l)
    return out


def join_open(lines, anchors=None, minlen=18):
    """跨页（或跨栏）断开的段落：上一行写了不少字（≥minlen）却没有句末标点（逗号、顿号、无标点），下一行又是普通段，
    说明是同一句话被页边切开，并回去。短行（标题、条目）、冒号结尾的引导句不动。返回 (新 lines, 新 anchors)。"""
    out, remap, k_old, k_new, in_notes = [], {}, 0, 0, False
    for l in lines:
        if l == "小题：注释":
            in_notes = True
        merge = (not in_notes and out and out[-1].startswith("原：") and l.startswith("原：") and not l.startswith("原：〔")
                 and not out[-1].startswith("原：〔") and len(out[-1]) - 2 >= minlen and not out[-1].endswith(END))
        if l.startswith(BODY):
            remap[k_old] = k_new - 1 if merge else k_new
            k_old += 1
            if not merge:
                k_new += 1
        if merge:
            out[-1] += l[2:]
        else:
            out.append(l)
    if anchors:
        anchors = {nn: ((remap.get(p, p) if p is not None else None), pre) for nn, (p, pre) in anchors.items()}
    return out, anchors


def verse_groups(lines, maxlen=20, minlines=2):
    """版面缩进的连续短行（每行 ≤maxlen 字、至少 minlines 行）是诗、歌谣、歌词：改成 诗：一行一句，居中显示；
    长行的缩进块仍是引文（之后由 merge_wrapped 合并）。行数不变，脚注锚点不用改。"""
    out, i, n = list(lines), 0, len(lines)
    while i < n:
        if out[i].startswith("引："):
            j = i
            while j < n and out[j].startswith("引："):
                j += 1
            if j - i >= minlines and all(len(out[q]) - 2 <= maxlen for q in range(i, j)):
                for q in range(i, j):
                    out[q] = "诗：" + out[q][2:]
            i = j
        else:
            i += 1
    return out


def strip_pagemark(s, titles=()):
    """OCR 把页码（“• 6 •”“·12·”“• 3 .”）连同页眉书名（titles）粘进正文行中间：删掉。"""
    pat = r"\s?[•·]\s?\d{1,3}\s?[•·.]\s?" + (("(?:" + "|".join(titles) + ")?") if titles else "")
    return re.sub(pat, "", s)


def strip_title_heads(lines, anchors, title, min_count=6):
    """页眉（篇名，常连着页码）被 OCR 粘进正文行中间：本节里篇名在行中间（非书名号/引号内）出现 ≥min_count 次，就当页眉删掉。
    整行就是篇名的、标题行、小题行不动。脚注锚点的前文同样处理。返回 (新 lines, 新 anchors)。"""
    t = title.strip()
    if len(t) < 3:
        return lines, anchors
    pat = re.compile(r"(?<![《“「‘])" + re.escape(t) + r"\d{0,3}(?![》”」’])")
    cut = lines.index("小题：注释") if "小题：注释" in lines else len(lines)      # 脚注区不动
    ok = lambda q, l: q < cut and l.startswith(BODY) and l[2:].strip() != t and not l.startswith("原：〔")
    hits = sum(len(pat.findall(l[2:])) for q, l in enumerate(lines) if ok(q, l))
    if hits < min_count:
        return lines, anchors
    out = [(l[:2] + pat.sub("", l[2:])) if ok(q, l) else l for q, l in enumerate(lines)]
    if anchors:
        anchors = {n: (p, pat.sub("", pre) if pre else pre) for n, (p, pre) in anchors.items()}
    return out, anchors


_HZN = {c: i for i, c in enumerate("零一二三四五六七八九十")}


def fix_lone_chars(lines, anchors=None):
    """单独成行的一个汉字：
    1) “二”后面紧跟“四年十一月……”：是首字下沉的“二〇〇四年”，补回“〇〇”并并入下一行；
    2) 其余的单字数字（一…十）按递增顺序当章序号，改成 小题：。
    段序号随之重映射（小题不算正文行）。"""
    out, mp, k, j, last = [], {}, 0, 0, 0
    i, n = 0, len(lines)
    while i < n:
        l = lines[i]
        body = l[:2] in ("原", "引", "诗")
        m = re.fullmatch(r"原：([一二三四五六七八九十])", l)
        if m and i + 1 < n and lines[i + 1].startswith("原：") and m.group(1) == "二" and re.match(r"原：[一二三四五六七八九〇]年", lines[i + 1]):
            mp[k] = mp[k + 1] = j
            k += 2
            j += 1
            out.append("原：二〇〇" + lines[i + 1][2:])
            i += 2
            continue
        if m and _HZN[m.group(1)] > last:
            last = _HZN[m.group(1)]
            mp[k] = j
            k += 1
            out.append("小题：" + m.group(1))
            i += 1
            continue
        if body:
            mp[k] = j
            k += 1
            j += 1
        out.append(l)
        i += 1
    if anchors:
        anchors = {nn: ((mp.get(p, p) if p is not None else None), pre) for nn, (p, pre) in anchors.items()}
    return out, anchors
