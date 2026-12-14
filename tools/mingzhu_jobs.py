#!/usr/bin/env python3
"""名著名译插图本（人民文学出版社）：各册的整理参数，调用 kawabata_stage.py 生成暂存文件（输出到 OCR/mingzhu/stage）。
先跑 tools/mingzhu_clean.py（把版面里居中的章序号改写成汉字数字行）。只在本机运行，文本不经过 Claude。
页码是 OCR 里的 PDF 页。用法：python3 tools/mingzhu_jobs.py [暂存名 ...]（缺省全部）"""
import subprocess
import sys
from pathlib import Path

ROOT = "/Users/tchen/Documents/Python/OCR/mingzhu/src/"
OUT = "/Users/tchen/Documents/Python/OCR/mingzhu/stage"
STAGE = Path(__file__).resolve().parent / "kawabata_stage.py"
NOHEAD = "^$x"
SUBNUM = r"^[一二三四五六七八九十]{1,3}$"
SUBCH = r"^第[一二三四五六七八九十]{1,3}章$"


def at(lst):
    return ["--at", ",".join(f"{p}:{t}" for p, t in lst)]


def novel(folder, a, b, first, parts=(), sub=SUBNUM, extra=()):
    """长篇：部为节、章序号为小题"""
    return (folder, ["--pages", f"{a}-{b}", "--first", first, *(at(parts) if parts else []), "--heading", sub, "--fold", sub, "--circled-notes", *extra])


def pre(folder, a, b, title):
    return (folder, ["--pages", f"{a}-{b}", "--first", title, "--circled-notes", "--drop", rf"^{title}$"])


JOBS = {
    "复活": novel("复活", 7, 510, "第一部", [(227, "第二部"), (411, "第三部")]),
    "复活·关于": pre("复活", 511, 520, "关于《复活》"),
    "罪与罚·前言": pre("罪与罚", 5, 8, "前言"),
    "罪与罚": novel("罪与罚", 11, 549, "第一部", [(94, "第二部"), (202, "第三部"), (286, "第四部"), (366, "第五部"), (442, "第六部"), (534, "尾声")]),
    "奥勃洛莫夫·前言": pre("奥勃洛莫夫", 7, 12, "前言"),
    "奥勃洛莫夫": novel("奥勃洛莫夫", 14, 547, "第一部", [(172, "第二部"), (324, "第三部"), (420, "第四部")]),
    "前夜": novel("前夜，父与子", 8, 169, "前夜"),
    "父与子": novel("前夜，父与子", 170, 378, "父与子"),
    "罗亭": novel("罗亭，贵族之家", 8, 141, "罗亭", extra=["--bef", "127|^尾声$|尾声", "--drop", r"^尾声$"]),
    "贵族之家": novel("罗亭，贵族之家", 142, 317, "贵族之家", extra=["--bef", "311|^尾声$|尾声", "--drop", r"^尾声$"]),
    "被欺凌与被侮辱的·前言": pre("被欺凌与被侮辱的", 6, 10, "前言"),
    "被欺凌与被侮辱的": novel("被欺凌与被侮辱的", 13, 370, "第一部", [(98, "第二部"), (184, "第三部"), (276, "第四部")], sub=SUBCH, extra=["--drop", SUBNUM]),
    "母亲": novel("母亲", 7, 356, "第一部", [(171, "第二部")]),
    "钢铁是怎样炼成的": novel("钢铁是怎样炼成的", 5, 416, "第一部", [(180, "第二部")]),
    "钢铁是怎样炼成的·译后记": pre("钢铁是怎样炼成的", 417, 420, "译后记"),
    "伊凡·杰尼索维奇的一天·序": pre("伊凡·杰尼索维奇的一天", 6, 16, "“一天”长于百年"),
    "伊凡·杰尼索维奇的一天": ("伊凡·杰尼索维奇的一天", ["--pages", "18-318", "--first", "伊凡·杰尼索维奇的一天", "--circled-notes"]),
}


def qi(folder, extra):
    from layout import auto_quote_indent
    pg = extra[extra.index("--pages") + 1]
    a, b = (int(x) for x in pg.split("-"))
    return auto_quote_indent(ROOT + folder, a, b)


def main():
    for n in sys.argv[1:] or list(JOBS):
        folder, extra = JOBS[n]
        print("==", n, flush=True)
        subprocess.run([sys.executable, str(STAGE), "--src", ROOT + folder, "--name", n, "--out", OUT, "--heading", NOHEAD, "--quote-indent", str(qi(folder, extra)), *extra, "--strict-term-notes", "--no-term-notes"], check=False)


if __name__ == "__main__":
    main()
