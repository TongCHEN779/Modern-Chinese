#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/sartre/stage/<作品>.txt，由 tools/brief_sartre.md 的作业产出）生成《萨特文集》：
src/sartrewenji/<页>/01.txt、sources/luxunzuopinji/{chapters.json,pages.json,meta.json}。幂等。

  python3 tools/build_sartre.py

分类（pages.json 第三项）：小说、戏剧、文论、书信。书信按年份分页（节名里的“（某某年…）”定年份）。
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/sartre/stage")
SLUG = "sartrewenji"

# (分类, [(暂存文件名, 页名或None=同名)])；"@书信" = 书信_8a/8b/8c 按年份分页
GROUPS = [
    ("小说", [("恶心", None), ("墙", None), ("文字生涯", None),
             ("不惑之年", "自由之路　第一部：不惑之年"), ("缓期执行", "自由之路　第二部：缓期执行"),
             ("痛心疾首", "自由之路　第三部：痛心疾首")]),
    ("戏剧", [(n, None) for n in ["苍蝇", "隔离审讯", "死无葬身之地", "恭顺的妓女", "脏手", "魔鬼与上帝",
                                   "涅克拉索夫", "阿尔托纳的隐居者", "凯恩"]]),
    ("文论", [("文论_7a", "文学评论"), ("什么是文学", None), ("文论_7c", "序跋、人物与戏剧论述"),
             ("萨特谈萨特戏剧", "萨特谈“萨特戏剧”")]),
    ("书信", [("@书信", None)]),
    ("哲学", [(["哲学_存在与虚无_%d" % i for i in range(1, 6)], "存在与虚无"),
             ("哲学_存在主义是一种人道主义", "存在主义是一种人道主义"),
             (["哲学_辩证理性批判1_%d" % i for i in range(1, 4)], "辩证理性批判　第一卷"),
             (["哲学_辩证理性批判2_%d" % i for i in range(1, 3)], "辩证理性批判　第二卷")]),
    ("传记研究", [(["传记_萨特传_1", "传记_萨特传_2"], "萨特传"), (["传记_萨特与阿隆_1", "传记_萨特与阿隆_1b", "传记_萨特与阿隆_2"], "20世纪的两位知识分子：萨特与阿隆"), ("传记_中外名人传记百部萨特", "萨特传（中外名人传记百部）"),
                 ("传记_萨特其人及其人学", "萨特其人及其“人学”")]),
]
DIG = {c: str(i) for i, c in enumerate("〇一二三四五六七八九")}
DIG["零"] = "0"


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


AUTHORS = {"萨特传": "［法］西蒙娜·德·波伏瓦 著", "20世纪的两位知识分子：萨特与阿隆": "［法］让-弗朗索瓦·西里奈利 著",
           "萨特传（中外名人传记百部）": "刘放 编著", "萨特其人及其“人学”": "黄颂杰 著"}


def year_of(title):
    m = re.search(r"（([〇零一二三四五六七八九]{4})年", title)
    return "".join(DIG[c] for c in m.group(1)) if m else None


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def main():
    pages = []          # (slug, title, group, 节列表)
    for group, names in GROUPS:
        for name, ptitle in names:
            if name == "@书信":
                letters, extra = {}, []
                for v in ("8a", "8b", "8c"):
                    f = STAGE / f"书信_{v}.txt"
                    if not f.exists():
                        print("缺暂存文件", f.name)
                        continue
                    for s in read_stage(f"书信_{v}"):
                        y = year_of(s["title"])
                        (letters.setdefault(y, []) if y else extra).append(s)
                for y in sorted(letters):
                    pages.append((None, "".join("〇一二三四五六七八九"[int(c)] for c in y) + "年", group, letters[y]))
                if extra:
                    pages.append((None, "书信其他", group, extra))
            elif isinstance(name, list):
                parts = [n for n in name if (STAGE / f"{n}.txt").exists()]
                if len(parts) < len(name):
                    print("缺暂存文件", [n for n in name if n not in parts])
                if parts:
                    pages.append((None, ptitle, group, [x for n in parts for x in read_stage(n)]))
            elif (STAGE / f"{name}.txt").exists():
                pages.append((None, ptitle or name, group, read_stage(name)))
            else:
                print("缺暂存文件", name)
    out = ROOT / "src" / SLUG
    if out.exists():
        shutil.rmtree(out)
    chapters, page_list = [], []
    for i, (_s, title, group, secs) in enumerate(pages, 1):
        slug = f"p{i:02d}"
        (out / slug).mkdir(parents=True)
        text = "\n\n".join("# " + s["title"] + "\n" + "\n".join(convert_section(s["lines"], s.get("anchors"))) for s in secs) + "\n"
        (out / slug / "01.txt").write_text(text, encoding="utf8")
        chapters.append({"slug": slug, "title": title, "head": "", "url": "", "revision": "", "heads": [],
                         "sections": [{"title": s["title"], "level": 3, "path": [], "author": "",
                                       "paragraphs": paragraphs(s["lines"])} for s in secs]})
        page_list.append([slug, title, group] + ([AUTHORS[title]] if title in AUTHORS else []))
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
