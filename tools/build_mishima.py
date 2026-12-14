#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/mishima/stage/<作品>.txt，格式见 tools/brief_mishima.md）生成
《三岛由纪夫（Yukio Mishima）》（src/mishimazuopinji）。幂等。

  python3 tools/build_mishima.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/mishima/stage")

BOOKS = {
    "mishimazuopinji": [
        ("长篇小说", [("假面自白", None), ("爱的饥渴", None), ("禁色", None), ("潮骚", None), ("金阁寺", None),
                     ("沉潜的瀑布", None), ("幸福号出航", None), ("镜子之家", None), ("午后曳航", None),
                     ("春雪", "丰饶之海　第一卷：春雪"), ("奔马", "丰饶之海　第二卷：奔马"),
                     ("晓寺", "丰饶之海　第三卷：晓寺"), ("天人五衰", "丰饶之海　第四卷：天人五衰"),
                     ("美德的动摇", None), ("宴后", None), ("青色时代", None), ("恋都", None), ("肉体学校", None),
                     ("纯白之夜", None), ("盗贼", None), ("爱在疾驰", None), ("女神", None)]),
        ("短篇小说", [("短篇集_鲜花盛开的森林·忧国", "鲜花盛开的森林·忧国"), ("短篇集_天涯故事", "天涯故事"),
                     ("短篇集_拉迪盖之死", "拉迪盖之死"), ("短篇集_殉教", "殉教"),
                     ("短篇集_仲夏之死", "仲夏之死"), ("短篇集_忧国·仲夏之死", "忧国·仲夏之死"),
                     ("短篇集_走尽的桥", "走尽的桥"), ("女神集短篇", "女神集")]),
        ("戏剧", [("萨德侯爵夫人", None), ("近代能乐集", None), ("歌舞伎集", None)]),
        ("散文随笔", [("太阳与铁", None), ("自我画像与作品自解", None), ("残酷之美", None), ("阿波罗之杯", None),
                     ("艺术断想", None), ("小说家的假期", None), ("不道德教育讲座", None), ("叶隐入门", None)]),
        ("传记研究", [("三岛由纪夫传", None), ("美与暴烈", None)]),
    ],
}


AUTHORS = {"三岛由纪夫传": "唐月梅 著", "美与暴烈": "［英］亨利·斯各特·斯托克斯 著"}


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
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k))}
            secs.append(cur)
        elif line.strip() and cur is not None:
            cur["lines"].append(line)
    return secs


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def build(slug, groups):
    pages = []
    for group, names in groups:
        for name, ptitle in names:
            if (STAGE / f"{name}.txt").exists():
                pages.append((ptitle or name, group, read_stage(name)))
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
