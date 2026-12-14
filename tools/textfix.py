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
    return 10 <= len(t) <= 38 and not t.startswith("〔") and _cjk_ratio(t) >= 0.4


BODY = ("原：", "引：", "诗：")


def merge_wrapped(lines, anchors=None, explicit=False):
    """lines: 一节的暂存行；anchors: {n: (para, pre)}（para 是正文行（原/引/诗）的序号）。返回 (新 lines, 新 anchors)。
    explicit=False：靠文字猜（连续短行、多数不以句末标点收尾）；explicit=True：暂存文件已按版面缩进标出 引： 行，只做合并。"""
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
        if not in_notes and not explicit and _ok(l):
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
                emit_group(run[first:end + 1])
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
