#!/usr/bin/env python3
"""名著名译插图本：章序号（居中的阿拉伯数字或汉字数字）被 kawabata_stage 当页码丢掉，部名（第一部）的字也常被 OCR 弄残。
按 json 版面找出“居中、不在页脚”的数字框，把 full.txt 里对应的行改写成汉字数字（独占一行），写到 OCR/mingzhu/src/<册>/（json 用符号链接）；
同时列出每册的部名/章序号页码供写 mingzhu_jobs.py。只在本机运行，文本不经过 Claude。
用法：python3 tools/mingzhu_clean.py [册 ...]（缺省全部）；--marks 只列标记不写文件"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path("/Users/tchen/Documents/Python/OCR/cluster/名著名译插图本")
OUT = Path("/Users/tchen/Documents/Python/OCR/mingzhu/src")
ALT = ROOT.parent / "托尔斯泰选集"      # 同属丛书、但放在另一个文件夹里的册（安娜·卡列尼娜）


ALT2 = ROOT.parent / "人文与社会译丛"


def _R(name):
    return next((d for d in (ALT, ALT2) if (d / name / "full.txt").exists()), ROOT)
NUM = re.compile(r"^[\dIl|一二三四五六七八九十]{1,3}\.?$")
PART = re.compile(r"^第\s*[一二三四五六七八九十]?\s*部\s*[一二三四五六七八九十]?$|^尾声$|^序幕$|^结语$")
D = "零一二三四五六七八九"


def cn(n):
    if n < 10:
        return D[n]
    if n < 20:
        return "十" + (D[n - 10] if n > 10 else "")
    if n < 100:
        return D[n // 10] + "十" + (D[n % 10] if n % 10 else "")
    return str(n)


def to_cn(t):
    t = t.strip().rstrip(".")
    if re.fullmatch(r"\d{1,2}", t) and 1 <= int(t) <= 80:
        return cn(int(t))
    if re.fullmatch(r"[一二三四五六七八九十]{1,3}", t):
        return t
    return None


def marks(name):
    """[(页, 类型, 文字, y)]：类型 num/part"""
    out = []
    for f in sorted((_R(name) / name / "json").glob("p*.json")):
        p = int(f.stem[1:])
        j = json.load(open(f))
        W, H = j["W"], j["H"]
        for t, b in zip(j["texts"], j["boxes"]):
            t = t.strip()
            cx, cy = (b[0] + b[2]) / 2 / W, (b[1] + b[3]) / 2 / H
            if not 0.3 < cx < 0.7 or cy > 0.82:
                continue
            if NUM.match(t) and cy < 0.8:
                out.append((p, "num", t, round(cy, 2)))
            elif PART.match(t):
                out.append((p, "part", re.sub(r"\s", "", t), round(cy, 2)))
    return out


LINENUM = {"荷马史诗·伊利亚特", "荷马史诗·奥德赛", "古希腊戏剧选"}     # 诗行/剧行的边码（行首的 1-3 位数字、独占一行的数字）


def clean(name):
    dst = OUT / name
    dst.mkdir(parents=True, exist_ok=True)
    if (dst / "json").is_symlink():
        os.unlink(dst / "json")
    if not (dst / "json").exists():
        os.symlink(_R(name) / name / "json", dst / "json")
    by = {}
    for p, k, t, y in marks(name):
        if k == "num" and to_cn(t):
            by.setdefault(p, []).append(t)
    parts = re.split(r"(?m)^(\[p\d+\])", (_R(name) / name / "full.txt").read_text(encoding="utf8"))
    out, n = [parts[0]], 0
    for i in range(1, len(parts), 2):
        p = int(parts[i][2:-1])
        body = parts[i + 1]
        if p in by:
            lines = body.split("\n")
            for t in by[p]:
                for k, l in enumerate(lines):
                    if l.strip().rstrip(".") == t.rstrip("."):
                        lines[k] = to_cn(t)
                        n += 1
                        break
            body = "\n".join(lines)
        if name in LINENUM:
            body = re.sub(r"(?m)^\d{1,4}\s*$\n?", "", body)
            body = re.sub(r"(?m)^\d{1,4}(?=[^\d\s])", "", body)
        out += [parts[i], body]
    (dst / "full.txt").write_text("".join(out), encoding="utf8")
    print(name, "章序号", n)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for n in args or sorted(d.name for d in ROOT.iterdir() if (d / "full.txt").exists()):
        if "--marks" in sys.argv:
            m = marks(n)
            print("==", n)
            print("部:", " ".join(f"{p}:{t}" for p, k, t, y in m if k == "part"))
            print("章:", " ".join(f"{p}:{t}" for p, k, t, y in m if k == "num"))
        else:
            clean(n)
