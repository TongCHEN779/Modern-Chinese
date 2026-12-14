#!/usr/bin/env python3
"""勃朗特诗全编（河北教育版《勃朗特两姐妹全集》第6、7、8卷）：按版面把诗切成 # 诗题 / 诗： 行，输出到 OCR/bronte/stage。
诗题＝比同页正文大的字（常以首行作题，带引号）；页脚注释、日期、题献写成 原：〈…〉（小字灰体）。只读 json 版面，本机运行，文本不经过 Claude。
用法：python3 tools/bronte_poems.py [暂存名 ...]（缺省全部）
"""
import json
import re
import sys
from pathlib import Path

ROOT = "/Users/tchen/Documents/Python/OCR/cluster/勃朗特三姐妹（Charlotte Brontë & Emily Brontë & Anne Brontë）/"
OUT = Path("/Users/tchen/Documents/Python/OCR/bronte/stage")
JOBS = {
    "夏洛蒂诗全编（上）": ("勃朗特两姐妹全集（第6卷，夏洛蒂·勃朗特诗全编上）", 26, 409, {}),
    "夏洛蒂诗全编（下）": ("勃朗特两姐妹全集（第7卷，夏洛蒂·勃朗特诗全编下）", 20, 349, {20: "理性"}),
    "艾米莉诗全编": ("勃朗特两姐妹全集（第8卷，艾米莉·勃朗特诗全编）", 33, 436, {}),
}
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
HEAD = re.compile(r"勃朗特.{0,3}姐妹全集|诗全编|^PDG$|^\d{1,3}$")


def clean_title(t):
    t = re.sub(r"[" + CIRC + r"]", "", t).strip()
    t = re.sub(r"[\s.…·]+$", "", t)
    t = t.strip("“”\"‘’「」 ")
    return {"性理": "理性"}.get(t, t)      # 竖排题被反着读



def page_items(folder, p):
    f = Path(ROOT + folder) / "json" / f"p{p:04d}.json"
    if not f.exists():
        return []
    j = json.load(open(f))
    v = [(t.strip(), b) for t, b in zip(j["texts"], j["boxes"]) if t.strip()]
    v = [(t, b) for t, b in v if not (b[1] < 330 and HEAD.search(t)) and not (b[3] - b[1] > 150 and b[3] - b[1] > 2.5 * (b[2] - b[0]))]
    v = [(t, b) for t, b in v if not (t.isdigit() and b[1] < 330)]
    return sorted(v, key=lambda x: x[1][1])


def run(name):
    folder, a, z, first = JOBS[name]
    secs, cur = [], None
    for p in range(a, z + 1):
        v = page_items(folder, p)
        if not v:
            continue
        hs = sorted(b[3] - b[1] for t, b in v if len(t) >= 4)
        med = hs[len(hs) // 2] if hs else 50
        if p in first and cur is None:
            cur = [first[p], []]
            secs.append(cur)
        i = 0
        while i < len(v):
            t, b = v[i]
            h = b[3] - b[1]
            if h >= 1.35 * med and len(t) <= 40 and not t.startswith(tuple(CIRC)):
                title = clean_title(t)
                while i + 1 < len(v) and v[i + 1][1][3] - v[i + 1][1][1] >= 1.35 * med and v[i + 1][1][1] - b[3] < 1.5 * h:     # 长题折成两行
                    i += 1
                    title += clean_title(v[i][0])
                    b = v[i][1]
                if len(re.findall(r"[一-鿿]", title)) >= 2:
                    cur = [title, []]
                    secs.append(cur)
            elif cur is not None:
                if t.startswith(tuple(CIRC)) or (b[1] > 2150 and h < 0.92 * med and len(t) > 8):
                    cur[1].append("原：〈" + t + "〉")
                elif re.fullmatch(r"[\d\s年月日.，,]{4,}", t) or re.fullmatch(r"\d{4}年.{0,10}", t):
                    cur[1].append("原：〈" + re.sub(r"\s+", "", t) + "〉")
                else:
                    cur[1].append("诗：" + re.sub(r"[" + CIRC + r"]", "", t))
            i += 1
    secs = [s for s in secs if s[1]]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.txt").write_text("\n".join("# " + t + "\n" + "\n".join(L) for t, L in secs) + "\n", encoding="utf8")
    print(name, len(secs), "首", sum(len(L) for _, L in secs), "行")


if __name__ == "__main__":
    for n in sys.argv[1:] or list(JOBS):
        run(n)
