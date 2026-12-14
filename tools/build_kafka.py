#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/kafka/stage/<作品>.txt）生成
《卡夫卡》（src/kafuka，河北教育版《卡夫卡全集》十卷）。幂等。

  python3 tools/build_kafka.py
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
STAGE = Path("/Users/tchen/Documents/Python/OCR/kafka/stage")
MZ_STAGE = Path("/Users/tchen/Documents/Python/OCR/mingzhu/stage")      # 名著名译插图本里的卡夫卡两册（tools/mingzhu_jobs.py 生成）


def _sp(name, ext):
    return next((d / f"{name}{ext}" for d in (STAGE, MZ_STAGE) if (d / f"{name}{ext}").exists()), STAGE / f"{name}{ext}")

# 暂存文件名 → 页标题。暂存文件由 tools/kafka_jobs.py（kawabata_stage.py）从 OCR 生成；各册译者见 sources/kafuka/README.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
# 一页由几个暂存文件接成：("页标题", [暂存名, …])；短篇小说分三辑成三页：{暂存名: [(页标题, 该页第一篇)]}
MULTI = {
    "日记": ["日记", "旅游日记", "日记·译后记"],
    "家书": ["家书·致奥特拉", "家书·致父母亲", "家书·跋"],
    "致菲莉斯情书": ["致菲莉斯情书·编者前言", "致菲莉斯情书（上）", "致菲莉斯情书（下）", "致菲莉斯情书·附录"],
    "致密伦娜情书": ["致密伦娜情书", "致密伦娜情书·后记"],
    "身体的位相": ["身体的位相", "身体的位相·译者后记"],
    "城堡（名著名译）": ["卡夫卡城堡·前言", "卡夫卡城堡", "卡夫卡城堡·附录"],
}
PARTS = {"短篇小说": [("生前问世之作", "公路上的孩子们"), ("遗作中之佳作", "一次战斗纪实"), ("微型小说", "桑丘·潘沙真传")]}
BOOKS = {
    "kafuka": [
        ("总序", [("全集总序", "《卡夫卡全集》总序（叶廷芳）")]),
        ("长篇小说", [("失踪者", "失踪者"), ("诉讼", "诉讼"), ("城堡（名著名译）", "城堡")]),
        ("短篇小说", [("短篇小说", "*parts"), ("卡夫卡中短篇小说选", "*pick:布鲁姆费尔德，一个上了年纪的单身汉")]),
        ("日记", [("日记", "日记（1910—1923）")]),
        ("书信·情书", [("书信", "书信（1900—1924）"), ("家书", "家书（致奥特拉和其他亲属、致父母亲）"), ("致父亲", "致父亲"), ("致菲莉斯情书", "致菲莉斯情书"), ("致密伦娜情书", "致密伦娜情书")]),
        ("随笔·谈话录", [("随笔", "随笔"), ("谈话录", "谈话录（雅诺施）")]),
        ("传记研究", [("身体的位相", "卡夫卡：身体的位相（平野嘉彦）")]),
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


# 页眉：“卡夫卡全集·第N卷”“第一辑 生前问世之作”“日记(1910—1923)”“致菲莉斯情书(Ⅰ)”（OCR 有错字），译者署名；有的单独成行，有的粘在正文行里
RH = re.compile(r"卡夫[卡]?[全主]集\s*[·：:．.一]?\s*[第集]?\s*[\dBb加]{1,2}\s*[卷巷]?|第[一二三]辑\s*(?:生前问世之作|遗作中之佳作|微型小说)|(?:日记|书信|书|家书)\s*[（(]\s*19\d{2}\s*[—\-－.~～·一]*\s*(?:19)?\d{2}\d{0,2}\s*[)）]?"
                r"|[致教数][菲葬荞寰][莉葬藕]?斯情书\s*[（(]?\s*[1ⅠⅡI工]*\s*[)）]?|致.伦.{0,2}情书(?=\s*$)|^第[一二三]辑$")
TRANS = re.compile(r"^(?:[叶廷芳黎奇洪天富张荣昌王建政卢永华赵登荣赵干龙等校译泽、\s]{2,14})$")


PH = re.compile(r"^(?:第[一二三四五六七]章|序章|终章)\s*(?:显现的自然\s*[（(]?\s*physis\s*[)）]?|儿子们|小动物|肉食与音乐|报告书|在法律和规定的夹缝中|测[量童]语言|作为空白的中心|死后的卡夫卡)|^卡夫卡\s*身体的位相\s*")


def strip_heads(name, line):
    m = re.match(r"^(原|引|诗)：", line)
    if name and (not m or line.startswith("原：〈")):
        return line
    pre, text = (m.group(0), line[2:]) if m else ("", line)
    body = PH.sub("", RH.sub("", text))
    if body.strip() and TRANS.fullmatch(body.strip()) and body.strip()[-1] in "译泽":
        body = ""      # 页眉后剩下的译者署名
    return pre + body if body.strip() else ""


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = _sp(name, ".quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in _sp(name, ".txt").read_text(encoding="utf8").split("\n"):
        line0 = line
        line = strip_heads(name, strip_pagemark(line))
        if not line.strip() and line0.strip().startswith(("原：", "引：", "诗：")) and len(line0.strip()) > 2:
            line = "原："      # 页眉整行删掉；留个空行占位，_finish 再去掉（注释锚点的段序号按暂存文件的行数算）
        if True:
            line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit, "join": name in JOIN, "fiction": name in FICTION, "name": name}
            secs.append(cur)
        elif line.strip() and (line.strip() not in ("原：", "引：", "诗：") or line == "原：") and not re.fullmatch(r"原：[*＊\s]+", line.strip()) and cur is not None:
            cur["lines"].append(line)
    return secs


FICTION = {"失踪者", "诉讼", "城堡", "短篇小说", "卡夫卡城堡", "卡夫卡中短篇小说选"}      # 小说：以引号开头的缩进段是对白，不是引文
JOIN = {"身体的位相", "身体的位相·译者后记"}        # 版面没有段首缩进，OCR 逐行成段：行末不是句末标点的，并入下一行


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


JUNK = {"@", "@O", "@6", "X", "※", "选难", "通难", "诉途", "诉话", "廷芳", "★"}
_NORM = re.compile(r"[\s*＊①-⑳\[\]〔〕（）()。，、：:·.．\d]")


def drop_title_dup(c):
    """篇名/章名被识别成正文第一行（或几行碎片）：与标题重复的头一两行删掉"""
    L, tn = c["lines"], _NORM.sub("", c["title"])
    k = 0
    while k < min(2, len(L)) and L[k].startswith("原：") and 2 <= len(_NORM.sub("", L[k][2:])) and _NORM.sub("", L[k][2:]) in tn and len(L[k]) - 2 <= len(c["title"]) + 8:
        k += 1
    if k:
        c["lines"] = L[k:]
        if c.get("anchors"):
            c["anchors"] = {n: (max(p - k, 0), pre) for n, (p, pre) in c["anchors"].items()}
    if True:       # 篇名前面夹着序号“一”：“原：一 / 原：变形记*”，重复的篇名行删掉
        L = c["lines"]
        for i in range(0, min(3, len(L))):
            if L[i][:2] in ("原：", "引：") and _NORM.sub("", L[i][2:].replace("*", "").replace("＊", "")) == tn and all(len(x) <= 12 for x in L[:i]):
                c["lines"] = L[:i] + L[i + 1:]
                c["dup"] = True
                if c.get("anchors"):
                    c["anchors"] = {n: (p - 1 if p > i else p, pre) for n, (p, pre) in c["anchors"].items()}
                break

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
        c["title"] = re.sub(r"[\ue000\ue001①-⑳*＊]\d*", "", c["title"]).strip()      # 题里的脚注标记
        c["title"] = re.sub(r"^(\d{1,3})\s*[.．]\s*", r"\1. ", c["title"])
        drop_title_dup(c)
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
            if name in MULTI:
                pages.append((ptitle, group, [c for n in MULTI[name] for c in finish(read_stage(n))]))
            elif ptitle.startswith("*pick:"):      # 只取某一篇成页（名著名译里全集没有的篇目）
                t = ptitle[6:]
                pages.append((t, group, [c for c in finish(read_stage(name)) if c["title"] == t]))
            elif ptitle == "*parts":
                secs = finish(read_stage(name))
                bounds = [next(i for i, c in enumerate(secs) if c["title"] == t) for _, t in PARTS[name]] + [len(secs)]
                pages += [(pt, group, secs[bounds[k]:bounds[k + 1]]) for k, (pt, _) in enumerate(PARTS[name])]
            elif _sp(name, ".txt").exists():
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
