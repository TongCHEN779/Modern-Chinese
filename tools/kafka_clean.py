#!/usr/bin/env python3
"""卡夫卡书信/家书：OCR 把页码粘在页首第一行前（“555435.致…”“559讲我…”），上一封的“[日期 地点]”行又粘着下一封的标题（“[1902年秋]6. 致…”）。
写一份修过的 full.txt 到 OCR/kafka/src/<册>/（json 用符号链接），供 kafka_jobs.py 使用。只在本机运行，文本不经过 Claude。
用法：python3 tools/kafka_clean.py [册 ...]（缺省全部）"""
import os
import re
import sys
from pathlib import Path

ROOT = Path("/Users/tchen/Documents/Python/OCR/cluster/卡夫卡（Franz Kafka）")
OUT = Path("/Users/tchen/Documents/Python/OCR/kafka/src")
# 册 → 印刷页码与 PDF 页的差（页码 = 页 - 差）
OFFSET = {"卡夫卡全集（第7卷，书信）": 33, "卡夫卡全集（第8卷，家书）": 21, "卡夫卡全集（第9卷，致菲莉斯情书I）": 11, "卡夫卡全集（第10卷，致菲莉斯情书II）": 9}
# 情书：册 → [(起页, 止页, 收信人, 署名正则)]；信与信之间只有“署名行 + 日期行”，按署名行切，在下一封开头插“第N封（日期）”行
SIG_F = r"^(?:(?:你的|您的|竭诚的|永远是?你的|你永远的)?(?:弗兰茨|弗)(?:[·.]?(?:卡夫卡|卡|K\\.?))?(?:博士)?(?:敬?上)?|(?:您的|你的)?[FK]\\.?|(?:您的|你的)?卡夫卡(?:谨?上)?)$"
LETTERS = {"卡夫卡全集（第9卷，致菲莉斯情书I）": [(14, 643, SIG_F)], "卡夫卡全集（第10卷，致菲莉斯情书II）": [(12, 211, SIG_F, True)]}
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_count = {}      # 册 → 最后一封的序号，十卷的情书接着编号


def _head(l):
    t = l.strip()
    return (not t) or t.isdigit() or t.startswith(("卡夫卡全集", "卡夫卡主集", "卡夫卡全集")) or ("情书" in t and len(t) <= 10)


def _date(lines):
    for l in lines[:6]:
        m = re.search(r"(?:19)?(1[2-9])\)?[〕\]］]?\s*[.．]\s*(\d{1,2})\s*[.．]\s*(\d{1,2})", l) or re.search(r"(?:19)?(1[2-9])\)?\s*(\d{1,2})\s*[.．]\s*(\d{1,2})", l)
        if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31:
            return f"19{m.group(1)}年{int(m.group(2))}月{int(m.group(3))}日"
        m = re.search(r"(19\d\d)\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", l)
        if m:
            return f"{m.group(1)}年{int(m.group(2))}月{int(m.group(3))}日"
    return ""


def split_letters(body_by_page, a, b, sig, start):
    """body_by_page: {页: [行]}（原地改）。按署名行切信，在每封开头插入“第N封（日期）”行；返回最后一封的序号。"""
    SIG = re.compile(sig)
    n = start - 1
    pending = True      # 第一封：范围内第一条正文行之前
    for p in range(a, b + 1):
        lines = body_by_page.get(p)
        if lines is None:
            continue
        out, k = [], 0
        foot = next((i for i, l in enumerate(lines) if l.strip() and l.strip()[0] in CIRC), len(lines))      # 页末脚注块起点：标题不能插在它前面
        for i, l in enumerate(lines):
            if pending and i < foot and not _head(l):
                n += 1
                d = _date([x for x in lines[i:] if not _head(x)])
                out.append(f"第{n}封" + (f"（{d}）" if d else ""))
                pending = False
            out.append(l)
            if i < foot and len(l.strip()) <= 14 and SIG.match(l.strip()) and not (i + 1 < len(lines) and SIG.match(lines[i + 1].strip())):
                pending = True
        body_by_page[p] = out
    return n


def clean(name):
    off = OFFSET.get(name)
    src, dst = ROOT / name, OUT / name
    dst.mkdir(parents=True, exist_ok=True)
    if (dst / "json").is_symlink() or (dst / "json").exists():
        (dst / "json").unlink() if (dst / "json").is_symlink() else None
    if not (dst / "json").exists():
        os.symlink(src / "json", dst / "json")
    parts = re.split(r"(?m)^(\[p\d+\])", (src / "full.txt").read_text(encoding="utf8"))
    out, n_pg, n_sp = [parts[0]], 0, 0
    marks = {int(parts[i][2:-1]): parts[i] for i in range(1, len(parts), 2)}
    bodies = {int(parts[i][2:-1]): parts[i + 1].split("\n") for i in range(1, len(parts), 2)}
    if name in LETTERS:
        nxt = 1
        for seg in LETTERS[name]:
            a, b, sig = seg[:3]
            if len(seg) > 3:
                nxt = _count.get("卡夫卡全集（第9卷，致菲莉斯情书I）", 0) + 1
            else:
                nxt = 1 if name.startswith("卡夫卡全集（第10") and a > 200 else nxt
            # 页码先去掉，再切信（页码粘在首行前会影响“首条正文行”的判断）
            for p in range(a, b + 1):
                num = str(p - off)
                ls = bodies.get(p, [])
                seen = 0
                for kk, l in enumerate(ls):
                    if l.strip():
                        seen += 1
                        if seen > 3:
                            break
                        if l.startswith(num) and len(l) > len(num):
                            ls[kk] = l[len(num):]
                            n_pg += 1
                            break
            last = split_letters(bodies, a, b, sig, nxt)
            if a < 200 or "第9卷" in name:
                _count[name] = last
            n_sp += last
        parts = [parts[0]] + [x for p in sorted(marks) for x in (marks[p], "\n".join(bodies[p]))]
        (dst / "full.txt").write_text("".join(parts), encoding="utf8")
        print(name, "去页码", n_pg, "封数", n_sp)
        return
    for i in range(1, len(parts), 2):
        mark, body = parts[i], parts[i + 1]
        p = int(mark[2:-1])
        if off:
            num = str(p - off)
            lines = body.split("\n")
            seen = 0
            for k, l in enumerate(lines):
                if not l.strip():
                    continue
                seen += 1
                if seen > 3:
                    break
                if l.startswith(num) and len(l) > len(num):
                    lines[k] = l[len(num):]
                    n_pg += 1
                    break
            body = "\n".join(lines)
        body, n = re.subn(r"(?m)^(.+?[^\d\s.．])\s*(\d{1,3}\s*[.．]\s*致[^，。\n]{2,28})$", r"\1\n\2", body)
        n_sp += n
        out += [mark, body]
    (dst / "full.txt").write_text("".join(out), encoding="utf8")
    print(name, "去页码", n_pg, "拆标题", n_sp)


if __name__ == "__main__":
    for n in sys.argv[1:] or sorted(OFFSET, key=lambda x: (x.find("第10") >= 0, x)):
        clean(n)
