#!/usr/bin/env python3
"""勃朗特各册：页边竖排的丛书名/书名/章名（“勃朗特三姐妹文集”“简·爱”“第十五章”，OCR 成乱字）被 OCR 的 full.txt 嵌进正文或注释行中间。
按 json 版面找出这些竖排框（高远大于宽），把它们的文字从 full.txt 对应页里删掉，写到 OCR/bronte/src/<册>/full.txt（json 用符号链接）。
只在本机运行，文本不经过 Claude。用法：python3 tools/bronte_clean.py [册 ...]（缺省全部）
"""
import json
import os
import re
import sys

try:
    import opencc
    _t2s = opencc.OpenCC("t2s").convert
except Exception:
    _t2s = lambda x: x
from pathlib import Path

ROOT = Path("/Users/tchen/Documents/Python/OCR/cluster/勃朗特三姐妹（Charlotte Brontë & Emily Brontë & Anne Brontë）")
OUT = Path("/Users/tchen/Documents/Python/OCR/bronte/src")


def vertical(b):
    h, w = b[3] - b[1], b[2] - b[0]
    return h > 150 and h > 2.5 * w


def margin(b, t, W):
    """页边小框：右缘（x0 > 0.84 页宽）或左缘（x1 < 0.085 页宽）的 1~2 字短框——竖排书名/章名被拆成的单字、页码。"""
    return (len(t.strip()) <= 2 or re.fullmatch(r"第\s*[0-9一二三四五六七八九十]{1,3}\s*章", t.strip()) is not None) and (b[0] > 0.84 * W or b[2] < 0.085 * W) and b[2] - b[0] < 130


def clean(name):
    src = ROOT / name
    dst = OUT / name
    dst.mkdir(parents=True, exist_ok=True)
    if (dst / "json").is_symlink():
        os.unlink(dst / "json")
    (dst / "json").mkdir(exist_ok=True)
    text = (src / "full.txt").read_text(encoding="utf8")
    parts = re.split(r"(?m)^(\[p\d+\])", text)      # ['', '[p0001]', '正文', '[p0002]', ...]
    out, n_del, n_cut = [parts[0]], 0, 0
    for i in range(1, len(parts), 2):
        mark, body = parts[i], parts[i + 1]
        p = int(mark[2:-1])
        f = src / "json" / f"p{p:04d}.json"
        if f.exists():
            j = json.load(open(f))
            keep = [i for i, b in enumerate(j["boxes"]) if not vertical(b) and not margin(b, j["texts"][i], j["W"])]      # 版面副本：去掉竖排边栏和页边小框，kawabata_stage 按行合并框时就不会把它们接进正文
            jc = dict(j)
            for k in ("texts", "boxes", "scores"):
                if k in j:
                    jc[k] = [j[k][i] for i in keep]
            json.dump(jc, open(dst / "json" / f"p{p:04d}.json", "w"), ensure_ascii=False)
            for t, b in zip(j["texts"], j["boxes"]):
                t = t.strip()
                if t and vertical(b) and len(t) >= 2:
                    lines = body.split("\n")
                    new = []
                    for l in lines:
                        if l.strip() == t:
                            n_del += 1
                            continue
                        if t in l:
                            l = l.replace(t, "")
                            n_cut += 1
                        new.append(l)
                    body = "\n".join(new)
        if f.exists():      # 右/左页边的零星小框（书名、章名的单字、页码）：OCR 把它们接在页末最后一行（常是脚注行）的末尾
            toks = [t.strip() for t, b in sorted(zip(j["texts"], j["boxes"]), key=lambda x: x[1][1])
                    if margin(b, t, j["W"]) and t.strip() and not t.strip().isdigit()]
            if toks:
                lines = body.split("\n")
                PUN = tuple("。！？”’）」』…；：，、.!?\")）)①②③④⑤⑥⑦⑧⑨⑩")
                for t in [_t2s(x) for x in toks]:      # 每个页边小框的字：整行就是它的删行；否则删“紧跟句末标点/脚注号的行尾”那一处（从页末往前找）
                    for k in range(len(lines) - 1, -1, -1):
                        l = lines[k].rstrip()
                        if l == t:
                            lines[k] = ""
                            n_del += 1
                            break
                        if l.endswith(t) and len(l) > len(t) and (l[-len(t) - 1] in PUN or l[0] in "①②③④⑤⑥⑦⑧⑨⑩⑪⑫"):
                            lines[k] = l[: len(l) - len(t)]
                            n_cut += 1
                            break
                body = "\n".join(lines)
        out += [mark, body]
    full = "".join(out)
    if "书信集" in name:      # 下一封的标题（“7. 致埃伦·纳西”）粘在上一封署名行的末尾：拆成两行
        full = re.sub(r"(?m)^(.*?[^\d\s.．])(\d{1,3}\s*[.．]\s*[致给][^，。\n]{1,25})$", r"\1\n\2", full)
    (dst / "full.txt").write_text(full, encoding="utf8")
    print(name, "整行删", n_del, "行内删", n_cut)


if __name__ == "__main__":
    for n in sys.argv[1:] or [d.name for d in sorted(ROOT.iterdir()) if (d / "full.txt").exists()]:
        clean(n)
