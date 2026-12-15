import json as _json4749
import os as _os4749
import re as _re4749
from pathlib import Path as _P4749

# 《人文与社会译丛》47、48、49 号（exec 在 mingzhu_jobs.py 的命名空间里）

# ---------- 47、德国的历史观 ----------
# 各章末尾是章后尾注（脚注号 1、2、3…，正文里是上标数字），尾注区与正文共页时按版面 y 截断；
# 在 src 的副本“<册>·n”里：去掉尾注页（尾注不收，上标数字也去掉），json 仍指向原件
_N47 = "47、德国的历史观"
_CUT47 = {71: 800, 97: 750, 130: 800, 175: 1100, 245: 300, 322: 800, 382: 1000, 426: 950}     # 页: 尾注区起点以上的 y（其下是尾注）
_NOTEPG47 = [(52, 55), (71, 76), (97, 101), (130, 137), (175, 185), (245, 258), (322, 336), (382, 398), (426, 444)]


def _prep47():
    S, D = _P4749(ROOT + _N47), _P4749(ROOT + _N47 + "·n")
    if not (S / "full.txt").exists():
        return _N47 + "·n"
    D.mkdir(parents=True, exist_ok=True)
    jl = D / "json"      # 扫描图只有 1111 宽：版面坐标放大到约 1764 宽（块引文缩进阈值按此定）的副本
    if jl.is_symlink():
        _os4749.unlink(jl)
    jl.mkdir(exist_ok=True)
    for f in (S / "json").iterdir():
        g = jl / f.name
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime:
            continue
        j = _json4749.load(open(f, encoding="utf8"))
        k = 1764 / j["W"]
        j["boxes"] = [[v * k for v in b] for b in j["boxes"]]
        j["W"], j["H"] = 1764, round(j["H"] * k)
        _json4749.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    parts = _re4749.split(r"(?m)^(\[p\d+\])", (S / "full.txt").read_text(encoding="utf8"))
    out, nmark, ncut = [parts[0]], 0, 0
    for i in range(1, len(parts), 2):
        p = int(parts[i][2:-1])
        body = parts[i + 1]
        if p in _CUT47:
            j = _json4749.load(open(S / "json" / f"p{p:04d}.json", encoding="utf8"))
            first = sorted((b[1], t.strip()) for b, t in zip(j["boxes"], j["texts"]) if b[1] >= _CUT47[p] and b[0] > 100 and len(t.strip()) > 8)
            if first:
                key = first[0][1][:6]
                pos = body.find(key)
                if pos >= 0:
                    body = body[:pos]
                    ncut += 1
        if 22 <= p <= 426:
            body2 = _re4749.sub(r"(?<=[。！？”’）」])\d{1,3}(?![\d年月日世%号])", "", body)
            body2 = _re4749.sub(r"(?<=[一-龥])\d{1,3}(?=[，；：、。])", "", body2)
            nmark += len(body) - len(body2)
            body = body2
        out += [parts[i], body]
    (D / "full.txt").write_text("".join(out), encoding="utf8")
    return _N47 + "·n"


_F47 = _prep47()
_C47 = [(22, "第一章 导论"), (56, "第二章 德国历史主义的起源"), (77, "第三章 德国历史主义的理论基础（一）：威廉·冯·洪堡"),
        (102, "第四章 德国历史主义的理论基础（二）：利奥波德·冯·兰克"), (138, "第五章 历史乐观主义的顶峰：“普鲁士学派”"),
        (186, "第六章 “历史主义的危机”（一）：哲学批判：柯亨、狄尔泰、文德尔班、李凯尔特、韦伯"),
        (259, "第七章 “历史主义的危机”（二）：恩斯特·特勒尔奇和弗里德里希·梅尼克"),
        (337, "第八章 德国历史“观念”的衰落：两次世界大战和极权主义对德国历史思想的冲击"), (399, "第九章 尾声：最近十五年")]
_SKIP47 = ",".join(f"{a}-{b}" for a, b in _NOTEPG47 if b > a)

JOBS.update({
    "德国的历史观·前言": (_F47, ["--quote-block", "--pages", "6-20", "--first", "中文版前言", *at([(14, "修订版序"), (17, "初版序")]),
        "--drop-at", r"14|^修订版序$", "--drop-at", r"17|^初版序$", "--drop", r"^中文版前言$", "--circled-notes", "--drop", ONE]),
    "德国的历史观": (_F47, ["--quote-block", "--pages", "22-426", "--skip-pages", _SKIP47, "--first", "第一章 导论", *at(_C47),
        "--run-head", "第一章导论", "--run-head", "第二章德国历史主义的起源", "--run-head", "第三章德国历史主义的理论基础(一)", "--run-head", "第四章德国历史主义的理论基础(二)",
        "--run-head", "第五章历史乐观主义的顶峰", "--run-head", "第六章“历史主义的危机”(一)：哲学批判", "--run-head", "第七章“历史主义的危机”(二)", "--run-head", "第八章德国历史“观念”的衰落",
        "--run-head", "第九章尾声：最近十五年",
        "--drop-at", r"56|^德国历史主义的起源$", "--drop-at", r"337|^两次世界大战和极权主义$", "--drop-at", r"337|^对德国历史思想的冲击$",
        *[x for q in (51, 59, 67, 241, 333, 399, 403, 415, 325, 383) for x in ("--drop-at", rf"{q}|^[一二1]$")],
        "--drop-at", r"77|^威廉·冯·洪堡$", "--drop-at", r"102|^利奥波德·冯·兰克$", "--drop", r"^第[一二三四五六七八九]章$", "--drop", r"^“历史主义的危机”[(（]?[)）]?$",
        "--sub-at", r"283|^2$|二", "--sub-at", r"347|^2$|二",
        "--heading", SUBNUM, "--fold", SUBNUM, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 47, "title": "德国的历史观", "parts": ["德国的历史观·前言", "德国的历史观"], "author": "格奥尔格·G.伊格尔斯（Georg G. Iggers）"})

# ---------- 48、全世界受苦的人 ----------
_C48 = [(40, "一 论暴力"), (100, "二 自发性的重要和弱点"), (132, "三 民族觉悟的不幸遭遇"), (176, "四 关于民族文化"), (214, "五 殖民战争和精神错乱"), (272, "结论")]
JOBS.update({
    "全世界受苦的人·序言": ("48、全世界受苦的人", ["--quote-block", "--pages", "7-37", "--first", "2002年版序言（阿利斯·谢基）", *at([(18, "1961年版序言（让-保罗·萨特）")]),
        "--drop-at", r"7|^2002年版序言$", "--drop-at", r"18|^1961年版序言$", "--circled-notes", "--drop", ONE]),
    "全世界受苦的人": ("48、全世界受苦的人", ["--quote-block", "--pages", "40-277", "--first", "一 论暴力", *at(_C48),
        "--run-head", "论暴力", "--run-head", "自发性的重要和弱点", "--run-head", "民族觉悟的不幸遭遇", "--run-head", "关于民族文化", "--run-head", "殖民战争和精神错乱", "--run-head", "全世界受苦的人",
        "--sub-at", r"90|^论国际背景中的暴力$|论国际背景中的暴力", "--sub-at", r"204|^民族文化和解放斗争的相互依据$|民族文化和解放斗争的相互依据",
        "--sub-at", r"220|^系列A$|系列A", "--sub-at", r"234|^系列B$|系列B",
        "--fix", r"^系列C$=>系列C：酷刑后情感-智力的改变和精神错乱", "--drop-at", r"243|^酷刑后情感-智力的改变和精神错乱$", "--sub-at", r"243|^系列C：酷刑后情感-智力的改变和精神错乱$|系列C：酷刑后情感-智力的改变和精神错乱",
        "--fix", r"^系列D$=>系列D：心身紊乱", "--drop-at", r"253|^心身紊乱$", "--sub-at", r"253|^系列D：心身紊乱$|系列D：心身紊乱",
        "--sub-at", r"257|^从北非的犯罪冲动到民族解放战争$|从北非的犯罪冲动到民族解放战争", "--sub-at", r"251|^结局该是如何？$|结局该是如何？", "--drop-at", r"208|^七$",
        "--circled-notes", "--drop", ONE]),
    "全世界受苦的人·后记": ("48、全世界受苦的人", ["--quote-block", "--pages", "278-282", "--first", "2002年版后记（穆罕默德·哈比）", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 48, "title": "全世界受苦的人", "parts": ["全世界受苦的人·序言", "全世界受苦的人", "全世界受苦的人·后记"], "author": "弗朗兹·法农（Frantz Fanon）"})

# ---------- 49、知识分子的鸦片 ----------
_C49 = [(13, "第一编 政治的神话"), (15, "第一章 左派的神话"), (43, "第二章 革命的神话"), (74, "第三章 无产阶级的神话"), (107, "第二编 历史的偶像崇拜"),
        (109, "第四章 圣职人员与信徒"), (138, "第五章 历史的意义"), (164, "第六章 必然性的幻觉"), (203, "第三编 知识分子的异化"),
        (205, "第七章 知识分子及其祖国"), (236, "第八章 知识分子及其意识形态"), (261, "第九章 寻求一种宗教的知识分子"), (299, "结论")]
JOBS.update({
    "知识分子的鸦片·序言": ("49、知识分子的鸦片", ["--quote-block", "--pages", "7-9", "--first", "序言", "--drop", r"^序言$", "--circled-notes", "--drop", ONE]),
    "知识分子的鸦片": ("49、知识分子的鸦片", ["--quote-block", "--pages", "13-312", "--first", "第一编 政治的神话", *at(_C49),
        "--run-head", "知识分子的鸦片", "--mid-sub", "--mid-rel",
        "--drop", r"^第[一二三四五六七八九]章\s*(?:左派的神话|革命的神话|无产阶级的神话|圣职人员与信徒|历史的意义|必然性的幻觉|知识分子及其祖国|知识分子及其意识形态|寻求一种宗教的知识分子)$",
        "--drop-at", r"236|^知识分子及其意识形态$", "--drop-at", r"261|^寻求一种宗教的知识分子$", "--drop", r"^\d{2,4}[|丨]$",
        "--sub-at", r"66|^法国的形势是革命的吗？$|法国的形势是革命的吗？", "--fix", r"^命运$=>知识分子的命运", "--sub-at", r"287|^知识分子的命运$|知识分子的命运", "--sub-at", r"295|^意识形态时代的终结？$|意识形态时代的终结？",
        "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 49, "title": "知识分子的鸦片", "parts": ["知识分子的鸦片·序言", "知识分子的鸦片"], "author": "雷蒙·阿隆（Raymond Aron）"})
