#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/akutagawa/stage/<作品>.txt，格式见 tools/）生成
《芥川龙之介（Ryūnosuke Akutagawa）》（src/jiechuanlongzhijiezuopinji）。幂等。

  python3 tools/build_akutagawa.py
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
STAGE = Path("/Users/tchen/Documents/Python/OCR/akutagawa/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/akutagawa_jobs.py（kawabata_stage.py）从 OCR 生成；底本为《芥川龙之介全集》五卷。
SPLIT = "*"      # 暂存文件是文集：每一节单独成页
BOOKS = {
    "jiechuanlongzhijiezuopinji": [
        ("小说", [("小说（上）", SPLIT), ("小说（下）", SPLIT)]),
        ("小品", [("小品", SPLIT)]),
        ("随笔", [("随笔", SPLIT)]),
        ("诗歌", [("诗歌", SPLIT)]),
        ("游记与日记", [("游记", SPLIT), ("日记", SPLIT)]),
        ("评论", [("评论", SPLIT)]),
        ("书评、剧评与人物记", [("评书", SPLIT), ("评剧", SPLIT), ("人物记", SPLIT)]),
        ("序跋与杂录", [("序跋", SPLIT), ("杂录", SPLIT)]),
        ("书简、遗书与年谱", [("书简", None), ("遗书", SPLIT), ("年谱", None)]),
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
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], PREHEAD.sub("", RUNHEAD.sub("", a["pre"])) if a["pre"] else a["pre"])
    return out


RUNHEAD = re.compile(r"(?<!《)(?:芥川|赛翔)龙之介全集\s*(?:第?[一二三四五]\s*卷)?\s*(?:小说\s*[（(][上下][）)]|评论|散文\s*诗歌\s*游?记?|书简\s*遗书\s*年?谱?|小说)?")      # 页眉“芥川龙之介全集 第N卷 …”被 OCR 夹进正文行中


PREHEAD = re.compile(r"\s*(?:第?[一二三四五]\s*卷)?\s*(?:散文\s*诗歌\s*游记?|书简\s*遗书\s*年?谱?)")      # 脚注锚点的前文里被截断的页眉尾巴


def _verse(l):
    t = l[2:]
    i = t.find("，")
    return l.startswith("原：") and not t.startswith("〔") and 8 <= len(t) <= 16 and t.count("，") == 1 and 0.35 <= i / len(t) <= 0.65


def poemize(c):
    """连续两行以上、每行一个“，”居中的短行（汉诗、俳句译文）：诗：，居中显示。行数不变，脚注锚点不用改。"""
    L, i = c["lines"], 0
    while i < len(L):
        if _verse(L[i]):
            j = i
            while j < len(L) and _verse(L[j]):
                j += 1
            if j - i >= 2:
                for q in range(i, j):
                    L[q] = "诗：" + L[q][2:]
            i = j
        else:
            i += 1


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = RUNHEAD.sub("", line)
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit}
            secs.append(cur)
        elif line.strip() and cur is not None:
            cur["lines"].append(line)
    for c in secs:      # 整行都是页眉的行：删掉，脚注锚点的段序号随之前移
        L = c["lines"]
        keep = [l.strip() not in ("原：", "引：", "诗：") for l in L]
        if all(keep):
            continue
        mp, j, k = {}, 0, 0
        for i, l in enumerate(L):
            if l[:2] in ("原", "引", "诗"):
                mp[k] = j
                k += 1
                if keep[i]:
                    j += 1
        if c["anchors"]:
            c["anchors"] = {n: (mp.get(p, p) if p is not None else None, pre) for n, (p, pre) in c["anchors"].items()}
        c["lines"] = [l for l, kp in zip(L, keep) if kp]
    return secs


def split_will(secs):
    """《给我的儿子们》页末紧接着的“遗书”（一、千万不要想方设法救活我……）没有单独的标题页，按签名行后劈出来。"""
    out = []
    for c in secs:
        L = c["lines"]
        k = next((i for i in range(len(L) - 1) if L[i] == "原：芥川龙之介" and L[i + 1].startswith("原：一、千万不要")), None)
        if c["title"] == "给我的儿子们" and k is not None:
            out.append({**c, "lines": L[:k + 1], "anchors": None})
            out.append({"title": "遗书", "lines": L[k + 1:], "anchors": None})
        else:
            out.append(c)
    return out


HZN = "零一二三四五六七八九"


def _hz(n):
    return HZN[n] if n < 10 else "十" + (HZN[n - 10] if n > 10 else "") if n < 20 else HZN[n // 10] + "十" + (HZN[n % 10] if n % 10 else "")


FUSED = {"文艺的，过于文艺的", "续文艺的，太文艺的"}      # 小题“一 没有像样“故事”的小说”的序号与标题被 OCR 连在一起，且丢了空格


def fix_fused_subs(c):
    """序号紧贴标题的短行（原：二答谷崎润一郎）→ 小题；序号须递增。anchors 的段序号随之前移（小题不算正文行）。"""
    L, last, shift, new = c["lines"], 0, [], []
    for l in L:
        m = re.fullmatch(r"原：((?:[二三四五六七八九]?十)?[一二三四五六七八九]?)([^，。；：]{2,18})", l)
        if m and m.group(1):
            n = next((k for k in range(last + 1, last + 8) if _hz(k) == m.group(1)), None)
            if n:
                last = n
                new.append("小题：" + m.group(1) + " " + m.group(2))
                continue
        new.append(l)
    if last and c.get("anchors"):
        bodyidx = lambda lines: [i for i, l in enumerate(lines) if l[:2] in ("原", "引", "诗")]
        old, mp, j = bodyidx(L), {}, 0
        for k, i in enumerate(old):
            if new[i].startswith("小题："):
                continue
            mp[k] = j
            j += 1
        c["anchors"] = {nn: (mp.get(p) if p is not None else None, pre) for nn, (p, pre) in c["anchors"].items()}
    c["lines"] = new


def _finish(secs):
    for c in secs:
        if c["title"] in FUSED:
            fix_fused_subs(c)
        poemize(c)
        c["lines"] = ["原：〔1〕古希腊晚期作家朗戈斯的田园式恋爱小说。" if l.endswith("朗戈斯的川园式恋爱小说") else l for l in c["lines"]]
    """芥川的版面没有成块的缩进引文（缩进行多是对白、诗、书信），不做引文合并。"""
    return secs


ATTRIB = re.compile(r"(这是[^。《]{0,20}《[^》]+》[^。]{0,12}(?:结尾|开头|开篇|开场|一节|一段|片段)。)")      # 引文后面的出处句，是作者自己的话


def split_attrib(c):
    """合并后的 引： 块里夹着“这是某某《某》的结尾。”：出处句改回 原：，前后各自是引文。段序号随之重映射。"""
    out, mp, k, j = [], {}, 0, 0
    for l in c["lines"]:
        isb = l[:2] in ("原", "引", "诗")
        if isb:
            mp[k] = j
            k += 1
        if l.startswith("引：") and ATTRIB.search(l):
            parts = [x for x in ATTRIB.split(l[2:]) if x]
            for x in parts:
                out.append(("原：" if ATTRIB.fullmatch(x) else "引：") + x)
                j += 1
        else:
            out.append(l)
            j += isb
    if c.get("anchors"):
        c["anchors"] = {n: (mp.get(p, p) if p is not None else None, pre) for n, (p, pre) in c["anchors"].items()}
    c["lines"] = out


HEADFUSED = {"文艺的，过于文艺的", "阿律和孩子们"}      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


def finish(secs):
    """各册特有处理之后，统一把 OCR 逐行成段的缩进整块（引文、书信、剧本说明等）并成一段 引：。"""
    secs = _finish(secs)
    for c in secs:
        c["lines"], c["anchors"] = fix_lone_chars(c["lines"], c.get("anchors"))
        if c["title"] in HEADFUSED:
            c["lines"], c["anchors"] = strip_title_heads(c["lines"], c.get("anchors"), c["title"])
        c["lines"], c["anchors"] = merge_wrapped(c["lines"], c.get("anchors"))
        c["lines"], c["anchors"] = join_full(c["lines"], c.get("anchors"))
        c["lines"], c["anchors"] = join_open(c["lines"], c.get("anchors"))
        split_attrib(c)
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
                    pages += [(sec["title"], group, finish([sec])) for sec in split_will(read_stage(name))]
                else:
                    pages.append((ptitle or name, group, finish(split_will(read_stage(name)))))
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
