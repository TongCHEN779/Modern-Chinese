#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/mingzhu/stage/<作品>.txt）生成
《名著名译插图本》（src/mingzhumingyi，人民文学出版社）。幂等。

  python3 tools/build_mingzhu.py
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
STAGE = Path("/Users/tchen/Documents/Python/OCR/mingzhu/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/mingzhu_jobs.py（kawabata_stage.py）从 OCR 生成；各册译者见 sources/mingzhumingyi/README.md。
SPLIT = "*"
# 一页由几个暂存文件接成（前言/后记在前后）
MULTI = {
    "复活": ["复活", "复活·关于"],
    "罪与罚": ["罪与罚·前言", "罪与罚"],
    "奥勃洛莫夫": ["奥勃洛莫夫·前言", "奥勃洛莫夫"],
    "被欺凌与被侮辱的": ["被欺凌与被侮辱的·前言", "被欺凌与被侮辱的"],
    "钢铁是怎样炼成的": ["钢铁是怎样炼成的", "钢铁是怎样炼成的·译后记"],
    "伊凡·杰尼索维奇的一天": ["伊凡·杰尼索维奇的一天·序", "伊凡·杰尼索维奇的一天"],
}
# 头一个“部/章”的标题被版面里的章序号吃掉，成了名为“一”的节：改回部名，补小题“一”
FIRSTNAME = {"罪与罚": "第一部", "罗亭": "罗亭", "钢铁是怎样炼成的": "第一部"}
BOOKS = {
    "mingzhumingyi": [
        ("列夫·托尔斯泰（Leo Tolstoy）", [("复活", "复活")]),
        ("陀思妥耶夫斯基（Fyodor Dostoevsky）", [("罪与罚", "罪与罚"), ("被欺凌与被侮辱的", "被欺凌与被侮辱的")]),
        ("冈察洛夫（Ivan Goncharov）", [("奥勃洛莫夫", "奥勃洛莫夫")]),
        ("屠格涅夫（Ivan Turgenev）", [("前夜", "前夜"), ("父与子", "父与子"), ("罗亭", "罗亭"), ("贵族之家", "贵族之家")]),
        ("高尔基（Maxim Gorky）", [("母亲", "母亲")]),
        ("奥斯特洛夫斯基（Nikolai Ostrovsky）", [("钢铁是怎样炼成的", "钢铁是怎样炼成的")]),
        ("索尔仁尼琴（Aleksandr Solzhenitsyn）", [("伊凡·杰尼索维奇的一天", "伊凡·杰尼索维奇的一天")]),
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


def strip_heads(name, line):
    return line


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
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


FICTION = {"复活", "罪与罚", "被欺凌与被侮辱的", "奥勃洛莫夫", "前夜", "父与子", "罗亭", "贵族之家", "母亲", "钢铁是怎样炼成的", "伊凡·杰尼索维奇的一天"}      # 小说：以引号开头的缩进段是对白，不是引文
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


JUNK = {"@", "@O", "@6", "X", "※"}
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

SCENE = re.compile(r"^原：((?:内景|外景)[^。！？]{0,60})$")
_DG = {c: i for i, c in enumerate("零一二三四五六七八九")}


def cnval(t):
    """汉字数字（含“第N章”）→ 整数；认不出返回 None"""
    t = re.sub(r"^第|章$", "", t)
    if not t or any(ch not in "零一二三四五六七八九十" for ch in t):
        return None
    if "十" not in t:
        return _DG[t[0]] if len(t) == 1 else None
    a, _, b = t.partition("十")
    return (_DG[a] if a else 1) * 10 + (_DG[b] if b else 0) if len(a) <= 1 and len(b) <= 1 else None


def lis_drop(lines):
    """各节里的 小题：N 序号：留下最长的递增序列，其余是版面里误认的（页码、插图号）"""
    idx = [(i, cnval(l[3:])) for i, l in enumerate(lines) if l.startswith("小题：") and l != "小题：注释"]
    idx = [(i, v) for i, v in idx if v is not None]
    if not idx:
        return set()
    best, prev = [1] * len(idx), [-1] * len(idx)
    for j in range(len(idx)):
        for i in range(j):
            if idx[i][1] < idx[j][1] and best[i] + 1 > best[j]:
                best[j], prev[j] = best[i] + 1, i
    j = max(range(len(idx)), key=lambda k: best[k])
    keep = set()
    while j >= 0:
        keep.add(idx[j][0])
        j = prev[j]
    return {i for i, _ in idx if i not in keep}


def _finish(secs):
    for c in secs:
        if c["title"] in ("一", "二") and c["name"] in FIRSTNAME and not c["title"].startswith("第"):
            c["lines"] = (["小题：一"] if c["title"] == "一" else []) + c["lines"]
            if c.get("anchors") and c["title"] == "一":
                c["anchors"] = {n: (p + 1, pre) for n, (p, pre) in c["anchors"].items()}
            c["title"] = FIRSTNAME[c["name"]]
        L, out, mp = c["lines"], [], {}
        bad = lis_drop(L)
        for i, l in enumerate(L):
            mp[i] = len(out)
            if i in bad or re.fullmatch(r"原：[：:，。、\s]*", l) or l[2:] in JUNK or re.fullmatch(r"[原引]：[A-Za-z0-9 .．,，·]{2,16}|[原引]：.{0,6}译[.A-Za-z .]{0,6}", l):
                continue                                    # OCR 杂字、误认的章序号
            if l == "原：”" and out and out[-1][:2] in ("原", "引"):
                out[-1] += "”"
                continue
            out.append(l)
        if c.get("anchors"):
            c["anchors"] = {n: (mp.get(p, p), pre) for n, (p, pre) in c["anchors"].items()}
        first = next((l for l in out if l.startswith("小题：")), None)
        if first == "小题：二" and out and not out[0].startswith("小题："):
            out.insert(0, "小题：一")      # 章首的“一”常被版式吞掉
            if c.get("anchors"):
                c["anchors"] = {n: (p + 1, pre) for n, (p, pre) in c["anchors"].items()}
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
            elif (STAGE / f"{name}.txt").exists():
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
