#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/bronte/stage/<作品>.txt）生成
《勃朗特三姐妹》（src/bolangtesanjiemei）。幂等。

  python3 tools/build_bronte.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section
from textfix import fix_lone_chars, strip_title_heads, strip_pagemark, demote_short_quotes, join_full, join_open, merge_wrapped, verse_groups

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/bronte/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/bronte_jobs.py（kawabata_stage.py）从 OCR 生成；各册译本见 sources/bolangtesanjiemei/README.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
EARLY = ["一八二九年纪事", "传奇故事", "当代名人素描", "欧内斯特·阿历伯特历险记", "阿尔皮奥和玛丽娜", "婚礼", "绿色小矮人", "秘密", "莉莉·哈特", "魔力", "我的安格里亚和安格里亚人", "米娜·劳里", "附录"]
POEMS = {"夏洛蒂诗全编（上）", "夏洛蒂诗全编（下）", "艾米莉诗全编"}
BOOKS = {
    "bolangtesanjiemei": [
        ("夏洛蒂·勃朗特（Charlotte Brontë）", [("简·爱", "简·爱"), ("谢利", "谢利"), ("维莱特", "维莱特"), ("教师", "教师"),
                                       *[("早期·" + n, "早期作品·" + n if n != "附录" else "早期作品·附录") for n in EARLY],
                                       ("夏洛蒂诗全编（上）", "夏洛蒂诗全编（上）"), ("夏洛蒂诗全编（下）", "夏洛蒂诗全编（下）"), ("书信集", "勃朗特两姐妹书信集")]),
        ("艾米莉·勃朗特（Emily Brontë）", [("呼啸山庄", "呼啸山庄"), ("艾米莉诗全编", "艾米莉诗全编")]),
        ("安妮·勃朗特（Anne Brontë）", [("艾格妮丝·格雷", "艾格妮丝·格雷"), ("女房客", "女房客")]),
        ("传记", [("夏洛蒂·勃朗特传", "夏洛蒂·勃朗特传（盖斯凯尔夫人）")]),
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
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], strip_heads("", strip_pagemark(a["pre"])) if a["pre"] else a["pre"])
    return out


# 页边竖排的丛书名“勃朗特三姐妹文集”被 OCR 成乱字（幼的骑三妹文集、勃初号三俎妹丈集……），嵌在正文、注释行的任意位置：删。
SIDE = re.compile(r"秦?[勃幼劫][^\s，。；：！？“”、（）]{0,3}三[^\s，。；：！？“”、（）]{0,2}妹[文丈攵]?[集丈]|[三彡][俎组颂]?妹[文丈攵][集丈]")


def strip_heads(name, line):
    line = SIDE.sub("", line)
    if line.startswith(("原：〔", "注原：")):      # 页脚注释行尾被接上了页边的章名
        line = re.sub(r"第\s*[0-9一二三四五六七八九十]{1,3}\s*章$", "", line)
    return line


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = strip_heads(name, strip_pagemark(line))
        if name not in POEMS:
            line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit, "join": name in JOIN, "fiction": name in FICTION, "name": name}
            secs.append(cur)
        elif line.strip() and line.strip() not in ("原：", "引：", "诗：") and not re.fullmatch(r"原：[*＊\s]+", line.strip()) and cur is not None:
            cur["lines"].append(line)
    return secs


FICTION = {"简·爱", "谢利", "维莱特", "教师", "呼啸山庄", "艾格妮丝·格雷", "女房客"} | {"早期·" + n for n in EARLY if n != "附录"}      # 小说：以引号开头的缩进段是对白，不是引文
JOIN = set()        # 版面没有段首缩进，OCR 逐行成段：行末不是句末标点的，并入下一行


def join_lines(c):
    out, mp, notes = [], {}, False
    for i, l in enumerate(c["lines"]):
        if l.startswith("小题：注释"):
            notes = True
        if out and not notes and out[-1].startswith("原：") and l.startswith("原：") and not re.search(r"[。！？”…’）」；：]$", out[-1]):
            out[-1] += l[2:]
        else:
            out.append(l)
        mp[i] = len(out) - 1
    if c.get("anchors"):
        c["anchors"] = {n: (mp.get(p, p), pre) for n, (p, pre) in c["anchors"].items()}
    c["lines"] = out


JUNK = {"@", "@O", "@6", "中0", "や", "X·", "艾·", "中物", "中心", "安物", "零寒", "心粉", "安物", "言"}
HZV = {c: i for i, c in enumerate("零一二三四五六七八九十")}
SCENE = re.compile(r"^原：((?:内景|外景)[^。！？]{0,60})$")


def _finish(secs):
    for c in secs:
        L, last, out, mp = c["lines"], 0, [], {}
        for i, l in enumerate(L):
            mp[i] = len(out)
            if re.fullmatch(r"原：[：:，。、\s]*", l) or l[2:] in JUNK:
                continue                                    # OCR 杂字（页眉、边栏的碎片）
            if l == "原：”" and out and out[-1][:2] in ("原", "引"):
                out[-1] += "”"                              # 单独成行的收尾引号并回上一段
                continue
            l = l.replace("阿克顿·6·爱贝尔", "阿克顿·贝尔")
            m = re.fullmatch(r"小题：([一二三四五六七八九])", l)
            if m:                                           # 章序号必须递增，乱序的是误识别
                if HZV[m.group(1)] <= last:
                    continue
                last = HZV[m.group(1)]
            out.append(l)
        if c.get("anchors"):
            c["anchors"] = {n: (mp.get(p, p), pre) for n, (p, pre) in c["anchors"].items()}
        first = next((l for l in out if l.startswith("小题：")), None)
        if first == "小题：二" and out and not out[0].startswith("小题："):
            out.insert(0, "小题：一")      # 章首的“一”常被版式吞掉：第一个小题是“二”，就在节首补“一”
        c["lines"] = out
    for c in secs:
        if c.get("join"):
            join_lines(c)
    return secs


HEADFUSED = set()      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


def finish(secs):
    """各册特有处理之后，统一把 OCR 逐行成段的缩进整块（引文、书信、剧本说明等）并成一段 引：。"""
    secs = _finish(secs)
    for c in secs:
        c["title"] = re.sub(r"[\ue000\ue001①-⑳]\d*", "", c["title"]).strip()      # 题里的脚注标记
        if c["name"] in POEMS:
            continue
        L = c["lines"]      # 章名：章首版面把章名排成大字短行，OCR 有的识别成了第一段、有的丢了；目次的 OCR 又不可靠，章名一律不收，只留“第N章”
        if (c["title"].startswith("第") and c["title"].endswith("章") and c.get("name") != "简·爱" and len(L) > 3 and L[0].startswith("原：")
                and 2 <= len(L[0]) - 2 <= 14 and not re.search(r"[，。！？“”：；、…—（(\d]", L[0][2:]) and not any(p == 0 for p, _ in (c.get("anchors") or {}).values())):
            if c["name"].startswith("早期·"):      # 早期作品的章名 OCR 得干净：并进标题
                c["title"] += " " + L[0][2:]
            c["lines"] = L[1:]
            if c.get("anchors"):
                c["anchors"] = {n: (max(p - 1, 0), pre) for n, (p, pre) in c["anchors"].items()}
        if c["fiction"]:      # 小说里以引号开头的缩进段是对白（版面上缩进更深），不是引文
            c["lines"] = [("原：" + l[2:]) if l.startswith("引：“") or l.startswith("引：「") else l for l in c["lines"]]
        c["lines"], c["anchors"] = fix_lone_chars(c["lines"], c.get("anchors"))
        if c["title"] in HEADFUSED:
            c["lines"], c["anchors"] = strip_title_heads(c["lines"], c.get("anchors"), c["title"])
        c["lines"] = verse_groups(c["lines"])      # 缩进的连续短行是诗、歌谣：诗：居中，不合并
        c["lines"], c["anchors"] = merge_wrapped(c["lines"], c.get("anchors"), c.get("explicit", False), False)
        c["lines"], c["anchors"] = join_full(c["lines"], c.get("anchors"))
        c["lines"], c["anchors"] = join_open(c["lines"], c.get("anchors"))
        c["lines"] = demote_short_quotes(c["lines"])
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
