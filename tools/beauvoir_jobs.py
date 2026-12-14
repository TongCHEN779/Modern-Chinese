#!/usr/bin/env python3
"""波伏娃：各作品的整理参数（每部作品一条），调用 kawabata_stage.py 生成暂存文件（输出到 OCR/beauvoir/stage）。
只在本机运行，文本不经过 Claude。  用法：python3 tools/beauvoir_jobs.py [作品名 ...]（缺省全部）
译者序跋（译本序、译者序言、译后记、译者前言）不收；页码范围已对照版面核过。
"""
import subprocess
import sys
from pathlib import Path

R = "/Users/tchen/Documents/Python/OCR/cluster/波伏娃（Simone de Beauvoir）/"
OUT = "/Users/tchen/Documents/Python/OCR/beauvoir/stage"
STAGE = Path(__file__).resolve().parent / "kawabata_stage.py"
NUM = r"^[一二三四五六七八九十]+$"
NOHEAD = "^$x"

CH1 = [("35", "动物的性生活：生物学的论据"), ("71", "性一元论：精神分析学的妇女观"), ("87", "经济一元论：历史唯物主义的妇女观"),
       ("98", "游牧族中的女人"), ("104", "早期农耕时代的女人"), ("122", "父权时代与古代社会"), ("141", "从中世纪到十八世纪的法国女人"),
       ("156", "法国大革命以后：就业与参政"), ("191", "梦想、恐惧与偶像崇拜"), ("260", "五位作家笔下的女人神话"), ("319", "神话与现实")]
CH2 = [("334", "女孩"), ("403", "少女"), ("452", "性发动"), ("487", "女性同性恋"), ("510", "结了婚的女人"), ("573", "母亲"), ("620", "社交中的女人"),
       ("651", "妓女"), ("673", "中老年女人"), ("696", "女人的处境与特性"), ("732", "自恋"), ("746", "情妇"), ("778", "修女"), ("790", "独立的女人")]
CN = "一二三四五六七八九十"


def cnum(n):
    return CN[n - 1] if n <= 10 else "十" + (CN[n - 11] if n > 10 and n < 20 else "") if n < 20 else "二十" + (CN[n - 21] if n > 20 else "")


def chapters(lst, start):
    at, tfix = [], []
    for i, (p, t) in enumerate(lst):
        at.append(f"{p}:{t}")
        tfix += ["--tfix", f"{t}=>第{cnum(start + i)}章　{t}"]
    return ["--at", ",".join(at)] + tfix


HEADS = ["第二性：事实与神话/命运", "第二性：事实与神话/历史", "第二性：事实与神话/神话", "第二性：当代女性/女性形成", "第二性：当代女性/处境",
         "第二性：当代女性/生存之辩", "第二性：当代女性/走向解放", "第二性"]
DR = ["--drop", r"^[A-Za-z]{0,3}第[一二三四五六七八九十]+章$", "--drop", r"^第二[性佳往生][：:].{0,16}$"]
RH = DR + [x for h in HEADS for x in ("--run-head", h)]

JOBS = {
    "女客": ("女客", ["--pages", "16-437", "--heading", NOHEAD, "--drop", r"^第[一二]部$", "--drop", r"^第[一二三四五六七八九十]+章$", "--circled-notes",
                     "--at", ",".join(f"{p}:{t}" for p, t in zip(
                         "16 24 46 78 101 129 155 185 236 248 278 299 324 351 364 388 406 417".split(),
                         [f"第一部　第{CN[i]}章" for i in range(8)] + [f"第二部　第{CN[i]}章" for i in range(10)]))]),
    "他人的血": ("他人的血", ["--pages", "23-279", "--heading", NUM, "--renumber", "--at", "23:一,53:二", "--drop-at", "250|十", "--circled-notes"]),
    "人都是要死的": ("人都是要死的", ["--pages", "4-474", "--header-min", "999", "--heading", r"^(第[一二三]章|第[一二三四五]部分|尾声)$", "--at", "471:尾声", "--circled-notes", "--first", "第一章"]),
    "她弥留之际": ("她弥留之际", ["--pages", "5-52", "--heading", NUM, "--first", "一", "--circled-notes"]),
    "向萨特告别": ("向萨特告别：永别的仪式", ["--pages", "14-302", "--header-min", "999", "--no-term-notes", "--first", "永别的仪式", "--drop", "^向萨特告别$", "--drop", "^● ?永别的仪式$", "--circled-notes",
                 "--tfix", "●谈话前言=>谈话前言", "--tfix", "他人一一同男人的关系=>他人——同男人的关系", "--tfix", "他人一一同女人的关系=>他人——同女人的关系", "--heading", r"^(19[78]\d年|●?谈话前言|文学和哲学（[一二三]）|阅读和写作|音乐和绘画|旅行|月亮|天才与平等|骄傲|他人.{1,3}同(男人|女人)的关系|身体|食物|金钱|自由|政治|社会主义和自由|时间|一生|死亡与上帝)$"]),
    "第二性（第一卷）": ("第二性", ["--pages", "30-331", "--skip-pages", "32-34,97-97,190-190", "--first", "作者序", "--heading", NOHEAD, "--circled-notes", *RH, *chapters(CH1, 1)]),
    "第二性（第二卷）": ("第二性", ["--pages", "32-846", "--skip-pages", "33-333,509-509,731-731,789-789", "--first", "第二卷序", "--heading", NOHEAD, "--circled-notes", *RH,
                               *chapters(CH2, 12), "--at", ",".join(f"{p}:{t}" for p, t in CH2) + ",829:结论"]),
}


def main():
    names = sys.argv[1:] or list(JOBS)
    for n in names:
        folder, extra = JOBS[n]
        extra = [x for x in extra] + ["--strict-term-notes", "--quote-indent", "55"]
        print("==", n, flush=True)
        subprocess.run([sys.executable, str(STAGE), "--src", R + folder, "--name", n, "--out", OUT, *extra], check=True)


if __name__ == "__main__":
    main()
