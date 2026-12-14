#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/marquez/stage/<作品>.txt）生成
《马尔克斯（Gabriel García Márquez）》（src/maerkesizuopinji）。幂等。

  python3 tools/build_marquez.py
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
STAGE = Path("/Users/tchen/Documents/Python/OCR/marquez/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/marquez_jobs.py（kawabata_stage.py）从 OCR 生成；各册译本见 sources/maerkesizuopinji/README.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
BOOKS = {
    "maerkesizuopinji": [
        ("长篇与中篇小说", [("枯枝败叶", "枯枝败叶"), ("百年孤独", "百年孤独"), ("没有人给他写信的上校", "没有人给他写信的上校"), ("族长的没落", "族长的没落"),
                       ("霍乱时期的爱情", "霍乱时期的爱情"), ("一桩事先张扬的凶杀案", "一桩事先张扬的凶杀案"), ("将军和他的情妇", "将军和他的情妇"), ("爱情和其他魔鬼", "爱情和其他魔鬼")]),
        ("短篇小说", [("蓝宝石般的眼睛", "蓝宝石般的眼睛"), ("礼拜二午睡时刻", "礼拜二午睡时刻"), ("纯真的埃伦蒂拉与残忍的祖母", "纯真的埃伦蒂拉与残忍的祖母"), ("超越爱情的永恒之死", "超越爱情的永恒之死")]),
        ("纪实", [("一个海难幸存者的故事", "一个海难幸存者的故事"), ("米格尔在智利的地下行动", "米格尔在智利的地下行动"), ("一起连环绑架案的新闻", "一起连环绑架案的新闻")]),
        ("剧本", [("劫持", "劫持")]),
        ("演讲与散文", [("我不是来演讲的", "我不是来演讲的"), ("散文精选", "散文精选")]),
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
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit, "join": name in JOIN}
            secs.append(cur)
        elif line.strip() and line.strip() not in ("原：", "引：", "诗：") and not re.fullmatch(r"原：[*＊\s]+", line.strip()) and cur is not None:
            cur["lines"].append(line)
    return secs


JOIN = {"族长的没落"}        # 版面没有段首缩进，OCR 逐行成段：行末不是句末标点的，并入下一行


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


HZV = {c: i for i, c in enumerate("零一二三四五六七八九十")}
SCENE = re.compile(r"^原：((?:内景|外景)[^。！？]{0,60})$")


def _finish(secs):
    for c in secs:
        L, last, out, mp = c["lines"], 0, [], {}
        for i, l in enumerate(L):
            mp[i] = len(out)
            if re.fullmatch(r"原：[：:，。、\s]*", l) or (c["title"] == "枯枝败叶" and l == "原：刘瑛译"):
                continue                                    # OCR 杂字、译者署名
            m = re.fullmatch(r"小题：([一二三四五六七八九])", l)
            if m:                                           # 章序号必须递增，乱序的是误识别
                if HZV[m.group(1)] <= last:
                    continue
                last = HZV[m.group(1)]
            if c["title"] == "劫持" and (m2 := SCENE.match(l)):
                l = "小题：" + m2.group(1)                      # 剧本场景标题
            out.append(l)
        if c.get("anchors"):
            c["anchors"] = {n: (mp.get(p, p), pre) for n, (p, pre) in c["anchors"].items()}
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
