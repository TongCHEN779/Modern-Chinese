import json as _json, re as _re


def _after(folder, page, y):
    """页内 y 之后第一行的开头（取版面数据生成正则，供 --bef 在 OCR 丢掉的小节号处插入）"""
    d = _json.load(open(f"/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/{folder}/json/p{page:04d}.json", encoding="utf8"))
    L = sorted((b[1], x) for x, b in zip(d["texts"], d["boxes"]) if b[1] > y)
    return "^" + _re.escape(L[0][1][:5])


_F2 = "2、文化的解释"
JOBS.update({
    "文化的解释·前言": ("2、文化的解释", ["--quote-block", "--pages", "4-7", "--first", "前言", "--circled-notes", "--drop", r"^前言$"]),
    "文化的解释": ("2、文化的解释", ["--quote-block", "--pages", "10-543", "--first", "第一编",
        *at([(10, "第一编"), (12, "第一章 深描说：迈向文化的解释理论"), (50, "第二编"), (52, "第二章 文化概念对人的概念的影响"), (78, "第三章 文化的成长与心智的进化"), (114, "第三编"), (116, "第四章 作为文化体系的宗教"), (164, "第五章 精神气质，世界观及对宗教象征的分析"), (183, "第六章 仪式的变化与社会的变迁：一个爪哇的实例"), (214, "第七章 现代巴厘人中的“内部转换”"), (238, "第四编"), (240, "第八章 作为文化体系的意识形态"), (288, "第九章 革命之后：新兴国家中民族主义的命运"), (312, "第十章 整合式革命：新兴国家中的原生情感与公民政治"), (377, "第十一章 意义的政治"), (396, "第十二章 政治的过去，政治的现在：关于运用人类学研究新兴国家的札记"), (412, "第五编"), (414, "第十三章 智慧的野蛮人：评克劳德·莱维-斯特劳斯的著作"), (433, "第十四章 巴厘的人、时间和行为"), (493, "第十五章 深层游戏：关于巴厘岛斗鸡的记述")]),
        "--bef", f"118|{_after(_F2, 118, 1521)}|二", "--bef", f"316|{_after(_F2, 316, 1250)}|二", "--fold", r"^[一二三四五六七八九十]$",
        "--drop-at", r"164|^宗教象征的分析$", "--drop-at", r"183|^与社会的变迁：一个爪哇的实例$", "--drop-at", r"312|^情感与公民政治$", "--drop-at", r"493|^岛斗鸡的记述$", "--drop-at", r"454|^.{1,12}$",
        "--drop-at", r"10|^[第编]$", "--drop-at", r"50|^[第二编]$", "--drop-at", r"114|^第三编$", "--drop-at", r"238|^编$", "--drop-at", r"412|^第 ?五 ?编$",
        "--mid-sub", "--mid-rel", "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:]", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 2, "title": "文化的解释", "parts": ["文化的解释·前言", "文化的解释"], "author": "格尔茨（Clifford Geertz）"})


def _dropt(folder, page, title, ymax=700):
    """章起页上拆成几行的章题碎片（取版面里 y<ymax、整行是章题子串的行）→ 整行匹配的正则"""
    d = _json.load(open(f"/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/{folder}/json/p{page:04d}.json", encoding="utf8"))
    t = _re.sub(r"\s", "", title)
    fr = [_re.escape(x.strip()) for x, b in zip(d["texts"], d["boxes"]) if b[1] < ymax and len(x.strip()) >= 2 and _re.sub(r"\s", "", x) in t]
    return f"{page}|^(?:{'|'.join(fr)})$" if fr else f"{page}|^$x"


def _dropy(folder, page, ymax):
    """页首 y<ymax 的全部行（章题碎片）→ drop-at 正则"""
    d = _json.load(open(f"/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/{folder}/json/p{page:04d}.json", encoding="utf8"))
    fr = [_re.escape(_re.sub(r"[①-⑳]", "", x.strip())) for x, b in zip(d["texts"], d["boxes"]) if b[1] < ymax and x.strip()]
    return f"{page}|^(?:{'|'.join(fr)})(?:\ue000\\d+\ue001)?$"


_F4 = "4、依附性积累与不发达"
_T4 = [(21, "第一章 导引问题"), (34, "第二章 世界资本积累、贸易格局与生产方式，1500—1770"), (46, "第三章 论新世界发展与不发达的根源：亚当·斯密与马克思对韦伯派学者"), (95, "第四章 工业革命与英国统治下的和平，1770—1870"), (117, "第五章 国内市场的范围受国际分工与生产关系的限制"), (166, "第六章 帝国主义与亚洲、非洲和拉丁美洲生产方式的转变，1870—1930"), (199, "第七章 多边商品贸易不平衡与不均衡经济发展")]
_H4 = r"^[一二三四五六七八九十]、[^。，；：！？…]{1,34}$"
JOBS.update({
    "依附性积累与不发达·序言": ("4、依附性积累与不发达", ["--quote-block", "--pages", "8-17", "--first", "序言", "--circled-notes", "--drop", r"^序言$"]),
    "依附性积累与不发达": ("4、依附性积累与不发达", ["--quote-block", "--pages", "21-237", "--first", "第一章 导引问题", *at(_T4[1:]), "--drop-at", r"21|^[1lI|一]$",
        *sum([["--drop-at", _dropt(_F4, p, t)] for p, t in _T4], []),
        "--heading", _H4, "--fold", _H4, "--sub", r"^[（(]\d{1,2}[）)][^。，；：！？…“”]{1,30}$", "--drop", r"^第[一二三四五六七]$", "--mid-sub", "--mid-rel", "--drop-figs", r"^[图表]\s*[一二三四五六七八九十\d]+(?![\d年])", "--drop-at", _dropy(_F4, 199, 500), "--drop-at", r"34|^.{0,12}[，,]\s*1500\D{0,3}1770\D{0,2}$", "--skip-pages", "217-217,230-231,235-236", *sum([["--drop-at", f"{q}|^[^。！？]{{1,14}}$"] for q in (204, 206, 207, 208, 209, 210, 211, 232, 234)], []), "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 4, "title": "依附性积累与不发达", "parts": ["依附性积累与不发达·序言", "依附性积累与不发达"], "author": "安德烈·冈德·弗兰克（Andre Gunder Frank）"})


def _toc_subs(folder, pages):
    """目录页里的小节标题（不含章题）→ 整行匹配正则（正文里这些小节标题版面上未必居中放大，靠目录对照）"""
    out = []
    for q in pages:
        d = _json.load(open(f"/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/{folder}/json/p{q:04d}.json", encoding="utf8"))
        for x in d["texts"]:
            x = _re.sub(r"[\s…·.．]*[(（]?\d*[)）]?\s*$", "", x.strip())
            x = _re.sub(r"[\s…·.．]+$", "", x)
            if 3 <= len(x) <= 24 and not x.startswith(("第", "目", "前")) and _re.fullmatch(r"[\u4e00-\u9fff“”，、：·]+", x):
                out.append(x)
    return out


def _subat(folder, a, b, titles, thr=0.8):
    """版面上缩进少于正文（顶格）的短行，若与目录里某个小节标题相近，就按该小节标题写成小题（--sub-at 参数）"""
    import difflib, statistics
    res = []
    for q in range(a, b + 1):
        try:
            d = _json.load(open(f"/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/{folder}/json/p{q:04d}.json", encoding="utf8"))
        except Exception:
            continue
        xs = [bx[0] for x, bx in zip(d["texts"], d["boxes"]) if len(x) >= 20]
        if not xs:
            continue
        left = statistics.median(xs)
        for x, bx in zip(d["texts"], d["boxes"]):
            raw = x.strip()
            t = _re.sub(r"^\d{1,3}\s*", "", _re.sub(r"[①-⑳]", "", raw))
            if 3 <= len(t) <= 26 and bx[0] < left + 40 and 150 < bx[1] < 1950 and not _re.search(r"[。，；！？]", t) and not _re.search(r"[A-Za-z(（]", t):
                best = max(titles, key=lambda T: difflib.SequenceMatcher(None, _re.sub(r"\s", "", t), T).ratio())
                if difflib.SequenceMatcher(None, _re.sub(r"\s", "", t), best).ratio() >= thr:
                    rx = "".join("(?:\ue000\\d+\ue001)?" if c in "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳" else _re.escape(c) for c in raw)
                    res += ["--sub-at", f"{q}|{rx}|{best}"]
    return res


def _merged(folder, page, title):
    """full.txt 里小节标题被并在上一段末尾（整行以标题结尾）：把标题从行尾切掉，改在下一行之前插入标题（--fix + --bef）"""
    import difflib
    t = open(f"/Users/tchen/Documents/Python/OCR/mingzhu/src/{folder}/full.txt", encoding="utf8").read()
    m = _re.search(rf"\[p0*{page}\]\n(.*?)(?=\n\[p|\Z)", t, _re.S)
    L = [x for x in m.group(1).split("\n") if x.strip()]
    for i, l in enumerate(L[:-1]):
        for n in range(len(title) - 1, len(title) + 2):
            tail = l[-n:]
            if len(l) > n + 10 and difflib.SequenceMatcher(None, tail, title).ratio() >= 0.85:
                return ["--fix", _re.escape(tail) + "$=>", "--bef", f"{page}|^{_re.escape(L[i + 1][:5])}|{title}"]
    raise SystemExit(f"_merged: p{page} {title} 未找到")


_F7 = "7、消费文化与后现代主义"
_T7 = [(17, "第一章 现代与后现代：定义与阐释"), (34, "第二章 消费文化理论"), (57, "第三章 通向后现代文化的社会学"), (90, "第四章 文化变迁与社会实践"), (110, "第五章 日常生活的审美呈现"), (137, "第六章 生活方式与消费文化"), (155, "第七章 城市文化与后现代生活方式"), (179, "第八章 消费文化与全球失序"), (202, "第九章 共同文化抑或非共同文化？"), (224, "第十章 总结性评论：多样性的全球化进程")]
JOBS.update({
    "消费文化与后现代主义·前言": ("7、消费文化与后现代主义", ["--quote-block", "--pages", "6-14", "--first", "前言", "--circled-notes", "--drop", r"^前言$"]),
    "消费文化与后现代主义": ("7、消费文化与后现代主义", ["--quote-block", "--pages", "17-229", "--first", "第一章 现代与后现代：定义与阐释", *at(_T7[1:]), "--drop-at", r"17|^[1lI|一]$",
        *sum([["--drop-at", _dropy(_F7, p, 420)] for p, t in _T7], []),
        *sum([["--run-head", t] for p, t in _T7], []), *sum([["--run-head", t.replace(" ", "")] for p, t in _T7], []),
        "--sub", "^(?:" + "|".join(_re.escape(x) for x in _toc_subs(_F7, (15, 16)) + ["结论", "小结"]) + ")(?:\ue000\\d+\ue001)?$", *_merged(_F7, 170, "文化资本、新贵聚居区及生活风格化"), "--fold", r"^文化资本、新贵聚居区及生活风格化$", *_subat(_F7, 17, 229, _toc_subs(_F7, (15, 16)) + ["结论", "小结"]), "--mid-sub", "--mid-rel", "--drop-figs", r"^[图表]\s*[一二三四五六七八九十\d]+(?![\d年])", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 7, "title": "消费文化与后现代主义", "parts": ["消费文化与后现代主义·前言", "消费文化与后现代主义"], "author": "费瑟斯通（Mike Featherstone）"})
