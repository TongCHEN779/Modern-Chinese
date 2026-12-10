"""把暂存文件里“节末集中注释”（`小题：注释` + `原：〔1〕……`）转成站内格式：注释放在所注段落之后，`注原：词语：解释`。

词语 = 注释开头在本节正文里能连续找到的最长一段（2–16 字；找不到再试 1 字）；找不到的注释（如“本篇最初发表于……”）放在最前或最后一段之后。
用法：from notes_convert import convert_section(lines) -> lines
"""
import re

NUM = re.compile(r"^〔(\d+)〕")
BODY = ("原：", "引：", "诗：")
STATS = {"notes": 0, "placed": 0}
COMMON = set("法国 德国 英国 美国 俄国 作者 指的 一个 这个 当时 以后 以前 他们 我们 他的 我的 并且 因为 所以 但是".split())


def _split(lines):
    for i, l in enumerate(lines):
        if l == "小题：注释":
            return lines[:i], lines[i + 1:]
    return lines, []


def _entries(note_lines):
    """注释行 → 条目文本列表。〔n〕起头的各为一条；其前（作者页脚原注）与后续无编号行：前者各自成条，后者并入上一条。"""
    out, pre, nums = [], [], []
    for l in note_lines:
        t = l[2:] if l.startswith("原：") else l
        m = NUM.match(t)
        if m:
            out.append(NUM.sub("", t, 1).strip())
            nums.append(int(m.group(1)))
        elif out:
            out[-1] += t
        else:
            pre.append(t.strip())
    return pre + out, [None] * len(pre) + nums


def convert_section(lines, anchors=None):
    """anchors: {注释编号 n: (段序号, 标记前的文字)}（由整理者从扫描页面导出的真实标记位置），有则按它定位。"""
    body, note_lines = _split(lines)
    if not note_lines:
        return lines
    entries, numbers = _entries(note_lines)
    anchors = anchors or {}
    texts = [(i, l[2:]) for i, l in enumerate(body) if l.startswith(BODY)]
    att = {}          # body 行号 -> [注原行]
    cur = (0, 0)      # (texts 下标, 位置)
    placed = []
    intro = []
    for e, num in zip(entries, numbers):
        STATS["notes"] += 1
        a = anchors.get(num)
        if a and a[0] is not None and 0 <= a[0] < len(texts):
            ti, pre = a[0], a[1] or ""
            tx = texts[ti][1]
            q = tx.find(pre) if pre else 0
            if q < 0:
                ti2 = next((j for j in range(len(texts)) if pre in texts[j][1]), None)
                if ti2 is not None:
                    ti, tx = ti2, texts[ti2][1]
                    q = tx.find(pre)
            if q >= 0:
                end = q + len(pre)
                term = None
                for k in range(min(len(e), 14), 1, -1):      # 注释自己的开头词若就在标记前，用它作词语
                    c = e[:k]
                    r = pre.rfind(c)
                    if r >= 0 and r + len(c) >= len(pre) - 3 and tx.find(c) + len(c) <= end + 3 and tx.find(c, 0, end) >= 0:
                        end = tx.find(c, max(q + len(pre) - len(c) - 3, 0)) + len(c) if tx.find(c, max(q + len(pre) - len(c) - 3, 0)) >= 0 else end
                        term = c
                        break
                for L in ([] if term else range(3, max(len(pre), 3) + 1)):
                    cand = pre[-L:] if pre else ""
                    if len(cand) < 2:
                        continue
                    if tx.find(cand) + len(cand) == end or L == len(pre):
                        term = cand
                        break
                if term is None:      # 标记在段首：挂在段首几个字上
                    term = tx[:2]
                STATS["placed"] += 1
                rest = e[len(term):] if e.startswith(term) else e
                att.setdefault(texts[ti][0], []).append(f"注原：{term}：{rest.lstrip('：:，。；, 　')}")
                continue
        if re.match(r"本(篇|文|书|集|卷)|此(篇|文|信)", e) and len(intro) < 1:      # 整篇的说明（出处等）：放在标题之后
            intro.append(f"题解：{e}")
            STATS["placed"] += 1
            continue
        hit = None
        for k in range(min(len(e), 16), 0, -1):
            cand = e[:k]
            if k == 1 and (not re.match(r"[一-鿿]", cand) or cand in "指即此本这该按见据参"):
                break
            found = None
            for start in (cur, (0, 0)):
                for ti in range(start[0], len(texts)):
                    p = texts[ti][1].find(cand, start[1] if ti == start[0] else 0)
                    if p >= 0:
                        found = (ti, p + k)
                        break
                if found:
                    break
            if found:
                hit = (found, k)
                break
        if hit and (hit[1] >= 2 or len(e) > 1):
            (ti, pos), k = hit
            cur = (ti, pos)
            STATS["placed"] += 1
            for a, b in (("“", "”"), ("‘", "’"), ("《", "》"), ("（", "）"), ("〈", "〉")):
                if e[:k].count(a) > e[:k].count(b):
                    j = e.find(b, k)
                    if j >= 0 and j - k <= 20:
                        k = j + 1
            term, rest = e[:k], e[k:].lstrip("：:，, 　")
            att.setdefault(texts[ti][0], []).append(f"注原：{term}：{rest}" if rest else f"注原：{term}：")
        else:
            if not texts:
                continue
            anchor = None
            for q in re.findall(r"《[^》]+》|“[^”]+”|‘[^’]+’", e):
                for ti in range(len(texts)):
                    if q in texts[ti][1]:
                        anchor = (ti, q)
                        break
                if anchor:
                    break
            if anchor:
                STATS["placed"] += 1
                att.setdefault(texts[anchor[0]][0], []).append(f"注原：{anchor[1]}：{e}")
                continue
            if re.search(r"篇末|落款|写作日期|写作时间", e[:60]):
                ti = len(texts) - 1
                m = re.match(r"[^，。；：]{2,14}", e)
                term = m.group(0) if m else e[:4]
                att.setdefault(texts[ti][0], []).append(f"注原：{term}：{e[len(term):].lstrip('：:，。；, 　')}")
                continue
            # 找不到开头词语：用注释题目（第一个分句）里最长的、在正文里出现的子串定位；先从上一条注释之后找，再从头找
            m = re.match(r"[^，。；：（(]{2,24}", e)
            subj = m.group(0) if m else e[:8]
            found = None
            for L in range(min(len(subj), 8), 1, -1):
                for a in range(0, len(subj) - L + 1):
                    cand = subj[a:a + L]
                    if L == 2 and (len(subj) > 4 or cand in COMMON):
                        continue
                    for start in (cur, (0, 0)):
                        for ti in range(start[0], len(texts)):
                            q = texts[ti][1].find(cand, start[1] if ti == start[0] else 0)
                            if q >= 0:
                                found = (ti, q + L, cand)
                                break
                        if found:
                            break
                    if found:
                        break
                if found:
                    break
            if found:
                ti, pos, cand = found
                cur = (ti, pos)
                STATS["placed"] += 1
                rest = e[len(cand):] if e.startswith(cand) else e
                att.setdefault(texts[ti][0], []).append(f"注原：{cand}：{rest.lstrip('：:，。；, 　')}")
                continue
            ti = cur[0]      # 实在找不到：放在上一条注释所在段
            term = subj[:14]
            att.setdefault(texts[ti][0], []).append(f"注原：{term}：{e[len(term):].lstrip('：:，。；, 　')}")
    out = []
    if body and body[0].startswith("# "):
        pass
    out.extend(intro)
    for i, l in enumerate(body):
        out.append(l)
        out.extend(att.get(i, []))
    return out
