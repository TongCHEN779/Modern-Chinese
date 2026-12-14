#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/kawabata/stage/<作品>.txt，格式见 tools/）生成
《川端康成（Yasunari Kawabata）》（src/kawabatayasunarizuopinji）。幂等。

  python3 tools/build_kawabata.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section
from textfix import fix_lone_chars, strip_title_heads, strip_pagemark, join_full, join_open, merge_wrapped

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/kawabata/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/kawabata_jobs.py（kawabata_stage.py）从 OCR 生成；译本取舍见 tools/川端康成_盘点.md。
SPLIT = "*"      # 暂存文件是文集：每一节（一篇文章）单独成页，页标题取篇名
BOOKS = {
    "kawabatayasunarizuopinji": [
        ("中长篇小说", [("雪国", None), ("古都", None), ("千只鹤", None), ("睡美人", None), ("名人", None), ("舞姬", None),
                       ("山音", None), ("湖", None), ("伊豆的舞女", None), ("花的圆舞曲", None), ("少女开眼", None),
                       ("彩虹几度", None), ("青春追忆", None), ("玉响", None), ("美丽与悲哀", None), ("蒲公英", None),
                       ("生为女人", None), ("东京人（上）", None), ("东京人（下）", None), ("河边小镇的故事", None),
                       ("风中之路", None), ("日兮月兮", None), ("浅草红团", None), ("自传体小说", "自传体小说：少年、故园、天授之子")]),
        ("短篇与掌小说", [("掌小说全集", None), ("短篇小说选（一）", None), ("短篇小说选（二）", None), ("报告小说", None)]),
        ("随笔与评论", [("游记散文", None), ("风物小品", None), ("人生随想", None), ("人物素描", None), ("谈艺随笔", None), ("文学自传", None),
                       ("文艺评论", None), ("自作解说", None), ("独影自命", None)]),
        ("研究", [("不灭之美", "不灭之美：川端康成研究")]),
        ("书信与日记", [("家书", None), ("日记", None)]),
    ],
}

# 页标题 → 译者（pages.json 第四项）
YE, TANG = "叶渭渠 译", "唐月梅 译"
AUTHORS = {
    "雪国": YE, "古都": TANG, "千只鹤": YE, "睡美人": YE, "名人": YE, "舞姬": TANG, "山音": YE, "湖": TANG,
    "伊豆的舞女": YE, "花的圆舞曲": YE, "少女开眼": "刘宗和、王禹、贾玉芹 译，刘光宇 校译", "彩虹几度": "孔宪科 译",
    "青春追忆": "杨炳辰 译", "玉响": "杨炳辰 译", "美丽与悲哀": "孔宪科 译", "蒲公英": "朱春育 译", "生为女人": "朱春育 译",
    "东京人（上）": "郑民钦 译", "东京人（下）": "郑民钦 译", "河边小镇的故事": "于荣胜 译", "风中之路": "于荣胜 译",
    "日兮月兮": "金海曙、郭伟 等译", "浅草红团": "金海曙、郭伟 等译", "自传体小说：少年、故园、天授之子": "林怀秋、李正伦、李长嘉 译",
    "掌小说全集": YE, "短篇小说选（一）": YE, "短篇小说选（二）": "叶渭渠、郑民钦 等译", "报告小说": "何乃英 译",
    "游记散文": YE, "风物小品": YE, "人生随想": YE, "人物素描": YE, "谈艺随笔": YE, "文艺评论": YE, "文学自传": YE, "自作解说": YE,
    "不灭之美：川端康成研究": "［日］千叶宣一、［美］唐纳德·金、叶渭渠 主编",
    "独影自命": "金海曙、郭伟、张跃华 译", "家书": "杨炳辰 译", "日记": "刘建辉 译",
}


def load_anchors(name):
    """anchors/<暂存文件名>.txt.json：{"sec","n","para","pre"} 列表 → {(节名, 第几次出现): {n: (para, pre)}}。同名节按 n 重新从 1 起分组。"""
    out = {}
    f = next((x for x in (STAGE.parent / "anchors" / f"{name}.txt.json", STAGE.parent / "anchors" / f"{name}.json") if x.exists()), None)
    if f is None:
        return out
    runs, last = {}, {}
    for a in json.loads(f.read_text(encoding="utf8")):
        t = a["sec"]
        if t not in runs or a["n"] <= last[t]:
            runs[t] = runs.get(t, -1) + 1
        last[t] = a["n"]
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], strip_pagemark(a["pre"], HEADT) if a["pre"] else a["pre"])
    return out


HEADT = ("天授之子", "彩虹几度", "邻居失火", "奔向天空和海洋")      # 页眉里的书名，连同页码被 OCR 粘进正文行


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = strip_pagemark(line, HEADT)
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit}
            secs.append(cur)
        elif line.strip() and cur is not None:
            cur["lines"].append(line)
    return secs


HEADFUSED = {"花的圆舞曲"}      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


def finish(secs):
    """各节的通用后处理：把没合并的缩进引文行并成 引： 块（要在去署名行之后做）。"""
    for c in secs:
        c["lines"], c["anchors"] = fix_lone_chars(c["lines"], c.get("anchors"))
        if c["title"] in HEADFUSED:
            c["lines"], c["anchors"] = strip_title_heads(c["lines"], c["anchors"], c["title"])
        c["lines"], c["anchors"] = merge_wrapped(c["lines"], c["anchors"], c.get("explicit", False))
        c["lines"], c["anchors"] = join_full(c["lines"], c["anchors"])
        c["lines"], c["anchors"] = join_open(c["lines"], c["anchors"])
    return secs


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def research_sections(secs):
    """《不灭之美》各篇开头的“某某著／某某译”署名行、重复的副标题不留在正文里；作者名放进篇名后面的小注（〈…〉 显示为小字灰体）。"""
    for sec in secs:
        t, lines, author = sec["title"], sec["lines"], None
        sub1 = False
        if lines and lines[0] == "小题：一":
            lines.pop(0)      # 署名行常排在“小题一”之后；没有“二”时它是版面碎片，直接丢
            sub1 = "小题：二" in lines
        while lines and lines[0].startswith("原："):
            x = lines[0][2:].strip()
            plain = re.sub(r"[\s、，：:—]", "", x)
            if len(x) <= 26 and not re.search(r"[。！？”]$", x) and (re.search(r"[著译编]$", x) or (plain and plain in re.sub(r"[\s、，：:—]", "", t)) or (author is None and re.fullmatch(r"[\u4e00-\u9fff·]{2,5}", x))):
                if author is None and (x.endswith(("著", "编")) or re.fullmatch(r"[\u4e00-\u9fff·]{2,5}", x)):
                    names = re.findall(r"[\u4e00-\u9fff·]+", re.sub(r"[著编]$", "", re.sub(r"\[[^\]]*\]|［[^］]*］", " ", x)))
                    author = "、".join(names)
                lines.pop(0)
            else:
                break
        sec["lines"] = lines = [l for l in lines if l != "原：川端康成的"]      # 页眉“川端康成的不灭之美·页码”剪剩的残片
        if (len(lines) > 2 and lines[0].startswith("原：") and lines[0].endswith("。") and len(lines[0]) <= 44
                and re.fullmatch(r"原：[\u4e00-\u9fff·]{2,6}", lines[1]) and re.match(r"原：[一二三四五六七八九十]+、", lines[2])):
            # 题词（引文 + 作者名两行）：并成一行“引文——作者”，居中
            lines[0:2] = ["诗：" + lines[0][2:] + "——" + lines[1][2:]]
            if sec.get("anchors"):
                sec["anchors"] = {n_: ((q - 1 if q is not None and q >= 2 else q), pre) for n_, (q, pre) in sec["anchors"].items()}
        if sub1:
            lines.insert(0, "小题：一")
        author = author or {"川端对传统美的现代探索": "叶渭渠"}.get(t)
        if author:
            sec["title"] = f"{t}〈{author}〉"
    return secs


def build(slug, groups):
    pages = []
    for group, names in groups:
        for name, ptitle in names:
            if (STAGE / f"{name}.txt").exists():
                if ptitle == SPLIT:
                    pages += [(sec["title"], group, finish([sec])) for sec in read_stage(name)]
                else:
                    secs = read_stage(name)
                    if name == "不灭之美":
                        secs = research_sections(secs)
                    pages.append((ptitle or name, group, finish(secs)))
            else:
                print("缺暂存文件", name)
    out = ROOT / "src" / slug
    if out.exists():
        shutil.rmtree(out)
    chapters, page_list = [], []
    for i, (title, group, secs) in enumerate(pages, 1):
        ps = f"p{i:02d}"
        (out / ps).mkdir(parents=True)
        text = "\n\n".join("# " + s["title"] + "\n" + "\n".join(convert_section(s["lines"], s.get("anchors"))) for s in secs) + "\n"
        (out / ps / "01.txt").write_text(text, encoding="utf8")
        chapters.append({"slug": ps, "title": title, "head": "", "url": "", "revision": "", "heads": [],
                         "sections": [{"title": s["title"], "level": 3, "path": [], "author": "",
                                       "paragraphs": paragraphs(s["lines"])} for s in secs]})
        page_list.append([ps, title, group] + ([AUTHORS[title]] if title in AUTHORS else []))
    src = ROOT / "sources" / slug
    src.mkdir(parents=True, exist_ok=True)
    (src / "chapters.json").write_text(json.dumps(chapters, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    (src / "pages.json").write_text(json.dumps(page_list, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    n_sec = sum(len(c["sections"]) for c in chapters)
    n_chr = sum(len(p) for c in chapters for s in c["sections"] for p in s["paragraphs"])
    print(slug, f"{len(chapters)} 页 {n_sec} 篇 {n_chr} 字")


def main():
    for slug, groups in BOOKS.items():
        build(slug, groups)
    print("注释", STATS)


if __name__ == "__main__":
    main()
