#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/beauvoir/stage/<作品>.txt，格式见 tools/）生成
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
from textfix import fix_lone_chars, strip_title_heads, join_full, join_open, merge_wrapped

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/beauvoir/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/kawabata_jobs.py（kawabata_stage.py）从 OCR 生成；译本取舍见 tools/川端康成_盘点.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页（本书未用，保留与 build_kawabata 一致）
BOOKS = {
    "bofuwazuopinji": [
        ("小说", [("女客", None), ("他人的血", None), ("人都是要死的", None)]),
        ("回忆录", [("她弥留之际", None), ("向萨特告别", "向萨特告别：永别的仪式")]),
        ("论著", [("第二性（第一卷）", "第二性（第一卷）：事实与神话"), ("第二性（第二卷）", "第二性（第二卷）：当代女性")]),
    ],
}
AUTHORS = {
    "女客": "周以光 译", "他人的血": "葛雷、齐彦芬 译", "人都是要死的": "马振骋 译", "她弥留之际": "赵璞 译",
    "向萨特告别：永别的仪式": "黄忠晶 译", "第二性（第一卷）：事实与神话": "陶铁柱 译（第十章康正果 译）", "第二性（第二卷）：当代女性": "陶铁柱 译",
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
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], a["pre"])
    return out


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit}
            secs.append(cur)
        elif line.strip() and cur is not None:
            cur["lines"].append(line)
    return secs


HEADFUSED = set()      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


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
