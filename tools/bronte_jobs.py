#!/usr/bin/env python3
"""勃朗特三姐妹：各册的整理参数，调用 kawabata_stage.py 生成暂存文件（输出到 OCR/bronte/stage）。只在本机运行，文本不经过 Claude。
夏洛蒂：简·爱、教师、谢利、维莱特；艾米莉：呼啸山庄（杨苡译）；安妮：艾格妮丝·格雷、女房客（均为上海译文“勃朗特三姐妹文集”，呼啸山庄除外）。
页码是 OCR 里的 PDF 页（full.txt 的 [pNNNN]）。用法：python3 tools/bronte_jobs.py [暂存名 ...]（缺省全部）
"""
import subprocess
import sys
from pathlib import Path

ROOT = "/Users/tchen/Documents/Python/OCR/cluster/勃朗特三姐妹（Charlotte Brontë & Emily Brontë & Anne Brontë）/"
OUT = "/Users/tchen/Documents/Python/OCR/bronte/stage"
STAGE = Path(__file__).resolve().parent / "kawabata_stage.py"
NOHEAD = "^$x"


def cn(n):
    d = "零一二三四五六七八九"
    if n < 10:
        return d[n]
    if n < 20:
        return "十" + (d[n - 10] if n > 10 else "")
    return d[n // 10] + "十" + (d[n % 10] if n % 10 else "")


def chap(pages, first=1):
    return [(p, f"第{cn(first + i)}章") for i, p in enumerate(pages)]


def at(lst):
    return ["--at", ",".join(f"{p}:{t}" for p, t in lst)]


# 各章起始页（PDF 页）：由版面里居中的大字“第N章”框定位；OCR 没认出标题的章（呼啸山庄第9、16、23章）用 --bef 在该页首行前插入
HW = [18, 23, 31, 42, 49, 52, 58, 67, 75, 92, 107, 117, 128, 139, 146, 153, 160, 177, 185, 189, 195, 210, 216, 224, 235, 239, 243, 254, 260, 265, 271, 276, 286, 294]
JE = [23, 29, 36, 45, 59, 72, 80, 89, 97, 105, 115, 131, 141, 153, 166, 178, 188, 208, 222, 233, 248, 268, 275, 286, 306, 318, 329, 355, 372, 383, 392, 400, 411, 424, 446, 457, 467, 487]
TE = [14, 22, 28, 34, 42, 48, 55, 66, 72, 76, 85, 91, 103, 108, 113, 118, 124, 132, 142, 160, 168, 175, 188, 204, 217]
SH = [16, 29, 44, 53, 64, 79, 98, 122, 137, 159, 176, 193, 214, 239, 252, 265, 275, 290, 301, 317, 329, 346, 356, 375, 395, 403, 422, 446, 468, 477, 492, 510, 521, 532, 540, 554, 576]
VI = [22, 30, 38, 56, 65, 70, 83, 93, 109, 122, 130, 137, 149, 161, 194, 210, 226, 237, 245, 260, 284, 303, 314, 330, 346, 361, 378, 398, 412, 428, 440, 452, 462, 472, 486, 501, 519, 537, 566, 580, 588, 605]
AG = [24, 34, 40, 49, 56, 62, 67, 79, 82, 86, 91, 103, 107, 113, 124, 130, 134, 143, 151, 154, 159, 164, 171, 174, 179]
TN = [27, 37, 43, 51, 59, 63, 71, 81, 86, 97, 102, 107, 117, 122, 129, 137, 149, 157, 168, 175, 183, 188, 203, 209, 217, 227, 231, 238, 242, 251, 263, 277, 290, 303, 308, 314, 319, 329, 339, 352, 357, 364, 369, 375, 382, 396, 403, 416, 422, 432, 441, 450, 457]

JOBS = {
    "呼啸山庄": ("呼啸山庄（杨苡译）", ["--pages", "5-303", "--skip-pages", "12-17", "--first", "译序", *at([(q, t) for q, t in chap(HW) if q not in (75, 153, 216)]),
                                   "--bef", "75|^他进来了|第九章", "--bef", "153|^那天夜里十二点钟|第十六章", "--bef", "216|^夜雨引来了一个雾|第二十三章"]),
    "简·爱": ("勃朗特三姐妹文集——简·爱", ["--pages", "6-491", "--skip-pages", "21-22", "--first", "译本序", *at([(17, "第二版序"), (20, "第三版前记")] + chap(JE)), "--circled-notes"]),
    "教师": ("勃朗特三姐妹文集——教师", ["--pages", "4-235", "--skip-pages", "12-13", "--first", "译本序", *at([(10, "前言")] + chap(TE)), "--circled-notes"]),
    "谢利": ("勃朗特三姐妹文集——谢利", ["--pages", "4-589", "--skip-pages", "14-15", "--first", "译者前记", *at(chap(SH)), "--circled-notes"]),
    "维莱特": ("勃朗特三姐妹文集——维莱特", ["--pages", "4-619", "--skip-pages", "18-21", "--first", "译本序", *at(chap(VI)), "--circled-notes"]),
    "艾格妮丝·格雷": ("勃朗特三姐妹文集——艾格妮丝·格雷", ["--pages", "4-187", "--skip-pages", "22-23", "--first", "序言", *at(chap(AG)), "--circled-notes"]),
    "女房客": ("勃朗特三姐妹文集——女房客", ["--pages", "4-469", "--skip-pages", "20-24", "--first", "前言", *at([(17, "再版本序"), (25, "致杰克·哈尔福特先生")] + chap(TN)), "--circled-notes"]),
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
