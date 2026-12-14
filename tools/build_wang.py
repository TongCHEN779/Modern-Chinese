#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/wang/stage/<作品>.txt，格式见 tools/）生成
《王小波作品集》（src/wangxiaobozuopinji）。幂等。

  python3 tools/build_wang.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section
from textfix import fix_lone_chars, strip_title_heads, demote_short_quotes, join_full, join_open, merge_wrapped, verse_groups

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/wang/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/wang_jobs.py（kawabata_stage.py）从 OCR 生成；各册译本见 sources/wangxiaobozuopinji/README.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
BOOKS = {
    "wangxiaobozuopinji": [
        ("长篇小说", [("万寿寺", "万寿寺"), ("红拂夜奔", "红拂夜奔"), ("寻找无双", "寻找无双")]),
        ("中篇小说", [("黄金时代集", SPLIT), ("黄金时代后记", "后记（《黄金时代》）"), ("革命时期的爱情", "革命时期的爱情"), ("我的阴阳两界", "我的阴阳两界"),
                  ("白银时代", "白银时代"), ("未来世界", "未来世界"), ("2015", "2015"), ("2010", "2010")]),
        ("短篇小说", [("短篇小说", SPLIT)]),
        ("剧本", [("东宫西宫电影", "东宫·西宫（电影文学剧本）"), ("东宫西宫舞台", "东宫·西宫（舞台剧本）")]),
        ("杂文", [("思维的乐趣", "思维的乐趣"), ("我的精神家园", "我的精神家园")]),
        ("书信", [("致李银河", "致李银河"), ("致刘晓阳", "致刘晓阳"), ("致其他人", "致其他人")]),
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
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit}
            secs.append(cur)
        elif line.strip() and line.strip() not in ("原：", "引：", "诗：") and not re.fullmatch(r"原：[*＊\s]+", line.strip()) and cur is not None:
            cur["lines"].append(line)
    return secs


SCENE = re.compile(r"^原：(\d{1,3}\s*)?[^，。！？“”：（）()]{1,22}(内|外)[—一\-～~]*(日|夜|晨|傍晚|黄昏|凌晨|早晨|清晨|晚|晚上)?$|^原：\d{1,3}\s?\S{2,10}(梦境|梦幻)\S?$")
ACT = re.compile(r"^原：(序幕|幕间|尾声|第[一二三四五六七八九十]+场)$")


def scenes(lines, pat):
    """剧本里的场景标题行 → 小题（电影剧本“N 地点—内—夜”，舞台剧本“序幕/第N场”）；末尾被 OCR 认成“一”的破折号去掉。"""
    out = []
    for l in lines:
        if pat.match(l):
            out.append("小题：" + re.sub(r"([内外])一$", r"\1", l[2:]))
        else:
            out.append(l)
    return out


def _finish(secs):
    for c in secs:
        if "电影文学剧本" in c["title"]:
            c["lines"] = scenes(c["lines"], SCENE)
        elif "舞台剧本" in c["title"]:
            c["lines"] = scenes(c["lines"], ACT)
    return secs


HEADFUSED = set()      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


def finish(secs):
    """各册特有处理之后，统一把 OCR 逐行成段的缩进整块（引文、书信、剧本说明等）并成一段 引：。"""
    secs = _finish(secs)
    for c in secs:
        c["lines"], c["anchors"] = fix_lone_chars(c["lines"], c.get("anchors"))
        if c["title"] in HEADFUSED:
            c["lines"], c["anchors"] = strip_title_heads(c["lines"], c.get("anchors"), c["title"])
        c["lines"] = verse_groups(c["lines"])      # 缩进的连续短行是诗、歌谣：诗：居中，不合并
        c["lines"], c["anchors"] = merge_wrapped(c["lines"], c.get("anchors"), c.get("explicit", False), False)
        c["lines"], c["anchors"] = join_full(c["lines"], c.get("anchors"))
        c["lines"], c["anchors"] = join_open(c["lines"], c.get("anchors"))
        c["lines"] = demote_short_quotes(c["lines"])
        if c["title"].startswith("东宫·西宫"):          # 剧本里缩进的是台词、舞台说明，不是引文
            c["lines"] = [("原：" + l[2:]) if l.startswith("引：") else l for l in c["lines"]]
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
