#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/dazai/stage/<作品>.txt，格式见 tools/）生成
《太宰治（Osamu Dazai）》（src/taizaizhizuopinji）。幂等。

  python3 tools/build_dazai.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section
from textfix import fix_lone_chars, strip_title_heads, join_full, join_open, merge_wrapped

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/dazai/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/dazai_jobs.py（kawabata_stage.py）从 OCR 生成；各册译本见 sources/taizaizhizuopinji/README.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
BOOKS = {
    "taizaizhizuopinji": [
        ("长篇与中篇", [("人间失格", "人间失格"), ("斜阳", SPLIT), ("惜别", "惜别"), ("津轻", "津轻"), ("潘多拉的盒子", "潘多拉的盒子"), ("正义与微笑", "正义与微笑")]),
        ("短篇小说", [("樱桃", "樱桃"), ("奔跑吧", SPLIT), ("女生徒", SPLIT), ("小丑之花", SPLIT), ("阴火", SPLIT), ("小说灯笼", "小说灯笼"), ("御伽草纸", "御伽草纸")]),
    ],
}
AUTHORS = {}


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
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], a["pre"])
    return out


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = clean(line)
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit}
            secs.append(cur)
        elif line.strip() and line.strip() not in ("原：", "引：", "诗：") and cur is not None:
            cur["lines"].append(line)
    return secs


RUNHEAD = re.compile(r"(人间失格|阴火|女生徒|斜阳|小丑之花)・[ぁ-ゖァ-ヶー]+")      # 偶数页页眉“书名・假名”被 OCR 混进正文
GARBLE = re.compile(r"[ŁłĿŀ]")


def clean(line):
    return GARBLE.sub("", RUNHEAD.sub("", line))


# 《御伽草纸》各篇开头的引文（绘本原文等）：[每条合并的行数]，合并成一行居中的 诗：
EPIGRAPH = {"肉瘤公公": [1, 2, 1], "喀嗤喀嗤山": [1, 1], "舌切雀": [1, 3], "清贫谭": [1], "竹青·新曲聊斋志异": [3]}


def epigraph(title, lines):
    plan = EPIGRAPH.get(title)
    if not plan or len(lines) < sum(plan) or not all(l.startswith("原：") for l in lines[:sum(plan)]):
        return lines
    out, i = [], 0
    for k in plan:
        out.append("诗：" + "".join(l[2:] for l in lines[i:i + k]))
        i += k
    return out + lines[i:]


def reclass(lines):
    """版面标出的缩进行：成组的短句且不含引号的是绘本诗歌→居中的 诗：；带引号的是对白→还原成正文；其余（长段）留作 引："""
    out, i = [], 0
    while i < len(lines):
        if not lines[i].startswith("引："):
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].startswith("引："):
            j += 1
        g = lines[i:j]
        if any(re.search("[“”「」]", l) for l in g):
            out += ["原：" + l[2:] for l in g]
        elif all(len(l) <= 42 for l in g):
            out += ["诗：" + l[2:] for l in g]
        else:
            out += g
        i = j
    return out


SOURCE = re.compile(r"^原：[（(]?《[^》]+》[^，。；]{0,14}。?$")


def merge_epigraph(c):
    """篇首引文 + 单独一行的出处（《诗篇》第一百二十一篇。）→ 一行居中的“引文——出处”。第 1 段并入第 0 段，anchors 的段序号随之前移。"""
    L = c["lines"]
    if len(L) > 2 and L[0].startswith("原：") and len(L[0]) <= 200 and SOURCE.match(L[1]) and not c["title"].startswith("第"):
        c["lines"] = ["诗：" + L[0][2:] + "——" + re.sub(r"^原：[（(]?", "", L[1]).rstrip("）)")] + L[2:]
        if c.get("anchors"):
            c["anchors"] = {n: ((p - 1 if p is not None and p >= 1 else p), pre) for n, (p, pre) in c["anchors"].items()}


HEADFUSED = set()      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


def finish(secs):
    for c in secs:
        c["lines"], c["anchors"] = fix_lone_chars(c["lines"], c.get("anchors"))
        if c["title"] in HEADFUSED:
            c["lines"], c["anchors"] = strip_title_heads(c["lines"], c["anchors"], c["title"])
        merge_epigraph(c)
        if c.get("explicit"):
            c["lines"] = reclass(epigraph(c["title"], c["lines"]))
            c["lines"], c["anchors"] = merge_wrapped(c["lines"], c["anchors"], True)
        else:      # 暂存文件没有按版面标出引文：靠文字猜，把逐行成段的缩进块并成一段
            c["lines"], c["anchors"] = merge_wrapped(c["lines"], c["anchors"])
        c["lines"], c["anchors"] = join_full(c["lines"], c["anchors"])
        c["lines"], c["anchors"] = join_open(c["lines"], c["anchors"])
    return secs


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def build(slug, groups):
    pages = []
    for group, names in groups:
        for name, ptitle in names:
            if (STAGE / f"{name}.txt").exists():
                if ptitle == SPLIT:
                    pages += [(sec["title"], group, finish([sec])) for sec in read_stage(name)]
                else:
                    pages.append((ptitle or name, group, finish(read_stage(name))))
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
