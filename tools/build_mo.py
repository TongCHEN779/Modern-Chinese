#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/mo/stage/<作品>.txt，格式见 tools/）生成
《莫言作品集》（src/moyanzuopinji）。幂等。

  python3 tools/build_mo.py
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
STAGE = Path("/Users/tchen/Documents/Python/OCR/mo/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/mo_jobs.py（kawabata_stage.py）从 OCR 生成；各册译本见 sources/moyanzuopinji/README.md。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
BOOKS = {
    "moyanzuopinji": [
        ("长篇小说", [("檀香刑", "檀香刑"), ("生死疲劳", "生死疲劳"), ("蛙", "蛙")]),
        ("中短篇小说", [("晚熟的人", SPLIT)]),
        ("演讲", [("讲故事的人", "讲故事的人"), ("我们都是被偷换的孩子", "我们都是被偷换的孩子"), ("贫富与欲望", "贫富与欲望")]),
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
        line = clean(line)
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit}
            secs.append(cur)
        elif line.strip() and line.strip() not in ("原：", "引：", "诗：") and not re.fullmatch(r"原：[*＊\s]+", line.strip()) and cur is not None:
            cur["lines"].append(line)
    return secs


BOOKNAMES = "(?:讲故事的人|我们都是被偷换的孩子|贫富与欲望)"
HEAD_A = re.compile(r"\d{0,3}\.{3}" + BOOKNAMES)                       # 页眉“12...书名”“...书名”被 OCR 粘进正文
HEAD_B = re.compile(r"(?<![.\d])[^\s，。！？：；、]{2,30}\.{3}\d{1,3}")      # 页眉“篇名...页码”
FROG = re.compile(r"^(原：)(PDG|旋[卒乎].)")                              # 《蛙》每部开头的版面装饰被 OCR 成的杂字


def clean(line):
    line = line.replace("栽到地国上", "栽到地上")      # 页边断开处混入的杂字
    return FROG.sub(r"\1", HEAD_B.sub("", HEAD_A.sub("", line)))


SUBTITLE = re.compile(r"^原：[—一－\-–]*\s*([在为于].{2,60}(?:发言|演讲|致辞|讲话|感言|讲稿|谈话|答谢辞)|《.{2,30}》.{2,30}(?:演讲稿|发言))$")
FUSED = re.compile(r"^原：([一二三四五])([^，。“”：]{3,6})$")


def hz(n):
    d = "零一二三四五六七八九"
    return d[n] if n < 10 else "十" + (d[n - 10] if n > 10 else "") if n < 20 else d[n // 10] + "十" + (d[n % 10] if n % 10 else "")


def _finish(secs):
    chap = 0
    swpl = any(c["title"] == "题记" for c in secs)
    for c in secs:
        L = c["lines"]
        for i in range(min(3, len(L))):                 # 演讲的副题、时间地点：版面上缩进，被识别成 引：，其实是小字说明
            if L[i].startswith("引：") and len(L[i]) <= 45 and not re.search(r"[。！？]$", L[i]):
                L[i] = "原：〈" + L[i][2:].strip("〈〉《》") + "〉" if re.search(r"(发言|演讲|致辞|讲话|感言|讲稿|谈话|答谢辞|\d年|月\d)", L[i]) else L[i]
        if L and SUBTITLE.match(L[0]):             # 演讲副题（“——在某某的演讲”）→ 小字灰体
            L[0] = "原：〈" + SUBTITLE.match(L[0]).group(1) + "〉"
        if c["title"] == "结局与开端":              # 《生死疲劳》尾声小节“一太阳颜色”：序号与标题连在一起
            c["lines"] = [("小题：" + m.group(1) + " " + m.group(2)) if (m := FUSED.match(l)) else l for l in L]
        elif swpl and c["title"] not in ("题记", "主要人物介绍"):      # 章名：第N章 + 对偶两半（中间断开）
            chap += 1
            t = c["title"]
            c["title"] = f"第{hz(chap)}章 {t[:len(t) // 2]}　{t[len(t) // 2:]}"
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
        c["lines"] = [l.replace("栽到地国上", "栽到地上") for l in c["lines"]]      # 页边断开处混入的杂字
        c["lines"] = [("原：姑姑气哄哄地说：真是奇怪，女人生了女孩，男人就耷拉脸；牛生" + l[2:]) if l == "原：了小母牛，男人就咧嘴乐！" else l for l in c["lines"]]      # OCR 丢了这句的前半（据用户提供的原文补）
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
