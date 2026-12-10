#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/luxun/stage/<集>.txt，由 tools/brief_luxun.md 的作业产出）生成《鲁迅作品集》：
src/luxunzuopinji/<页>/01.txt、sources/luxunzuopinji/{chapters.json,pages.json,meta.json}。幂等。

  python3 tools/build_luxun.py

分类（pages.json 第三项）：短篇小说、杂文、书信、文论、散文·诗歌。书信按年份分页（节名里的“（某某年…）”定年份），两地书与书信附录单独成页。
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/luxun/stage")
SLUG = "luxunzuopinji"

GROUPS = [
    ("短篇小说", ["呐喊", "彷徨", "故事新编"]),
    ("杂文", ["坟", "热风", "华盖集", "华盖集续编", "而已集", "三闲集", "二心集", "南腔北调集", "伪自由书", "准风月谈",
              "花边文学", "且介亭杂文", "且介亭杂文二集", "且介亭杂文末编", "集外集", "集外集拾遗", "集外集拾遗补编"]),
    ("书信", ["两地书", "@书信"]),
    ("文论", ["中国小说史略", "汉文学史纲要", "古籍序跋集", "译文序跋集"]),
    ("散文·诗歌", ["野草", "朝花夕拾"]),
]
DIG = {c: str(i) for i, c in enumerate("〇一二三四五六七八九")}
DIG["零"] = "0"


def read_stage(name):
    secs, cur = [], None
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        if line.startswith("# "):
            cur = {"title": line[2:].strip(), "lines": []}
            secs.append(cur)
        elif line.strip() and cur is not None:
            cur["lines"].append(line)
    return secs


def year_of(title):
    m = re.search(r"（([〇零一二三四五六七八九]{4})年", title)
    return "".join(DIG[c] for c in m.group(1)) if m else None


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def main():
    pages = []          # (slug, title, group, 节列表)
    for group, names in GROUPS:
        for name in names:
            if name == "@书信":
                letters, extra = {}, []
                for v in (11, 12, 13):
                    f = STAGE / f"书信_{v}.txt"
                    if not f.exists():
                        continue
                    for s in read_stage(f"书信_{v}"):
                        y = year_of(s["title"])
                        (letters.setdefault(y, []) if y else extra).append(s)
                for y in sorted(letters):
                    pages.append((None, "".join("〇一二三四五六七八九"[int(c)] for c in y) + "年", group, letters[y]))
                if extra:
                    pages.append((None, "书信附录", group, extra))
            elif (STAGE / f"{name}.txt").exists():
                pages.append((None, name, group, read_stage(name)))
            else:
                print("缺暂存文件", name)
    out = ROOT / "src" / SLUG
    if out.exists():
        shutil.rmtree(out)
    chapters, page_list = [], []
    for i, (_s, title, group, secs) in enumerate(pages, 1):
        slug = f"p{i:02d}"
        (out / slug).mkdir(parents=True)
        text = "\n\n".join("# " + s["title"] + "\n" + "\n".join(convert_section(s["lines"])) for s in secs) + "\n"
        (out / slug / "01.txt").write_text(text, encoding="utf8")
        chapters.append({"slug": slug, "title": title, "head": "", "url": "", "revision": "", "heads": [],
                         "sections": [{"title": s["title"], "level": 3, "path": [], "author": "",
                                       "paragraphs": paragraphs(s["lines"])} for s in secs]})
        page_list.append([slug, title, group])
    src = ROOT / "sources" / SLUG
    src.mkdir(parents=True, exist_ok=True)
    (src / "chapters.json").write_text(json.dumps(chapters, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    (src / "pages.json").write_text(json.dumps(page_list, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    n_sec = sum(len(c["sections"]) for c in chapters)
    n_chr = sum(len(p) for c in chapters for s in c["sections"] for p in s["paragraphs"])
    print("注释", STATS)
    print(f"{len(chapters)} 页 {n_sec} 篇 {n_chr} 字")


if __name__ == "__main__":
    main()
