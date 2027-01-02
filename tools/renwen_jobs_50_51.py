# 《人文与社会译丛》50、51 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json5051
import re as _re5051
import shutil as _shutil5051
from pathlib import Path as _P5051


def _notes50(folder="50、驯化君主"):
    """50 号的注释是全书后置的尾注（p366-411，每章从 [1] 重新编号，按章分段）。把每章的注释行挪到该章最后一页之后，另存成一份
    副本 <文件夹>·n（页码重新编号），这样 --endnotes 才能按章把 [n] 标记和注释对上。返回 (副本文件夹名, 旧页码→新页码函数)。
    副本只在 mingzhu/src 下，不动原始 OCR 数据；src 尚未生成时原样返回。"""
    src, dst = _P5051(ROOT + folder), _P5051(ROOT + folder + "·n")
    ident = lambda q: q
    if not (src / "full.txt").exists() or not (src / "json").exists():
        return folder, ident
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re5051.split(r"^\[p(\d{4})\]\s*$", txt, flags=_re5051.M)
    pg = {int(parts[i]): parts[i + 1].split("\n") for i in range(1, len(parts), 2)}
    NA, NB = 366, 411
    flat = [(q, i, l) for q in range(NA, NB + 1) for i, l in enumerate(pg.get(q, []))]
    mk = _re5051.compile(r"^\s*[\[\(［]\s*(\d{1,3})\s*[\]\)］]")
    cuts, last = [], 0
    for k, (q, i, l) in enumerate(flat):
        m = mk.match(l)
        if m and int(m.group(1)) == 1 and last != 1:
            cuts.append(k)
        if m:
            last = int(m.group(1))
    # 各章注释：前言、导论、一…九（十 没有注释）；每段起点就是该章的 [1]
    chap = ["前言", "导论", "一", "二", "三", "四", "五", "六", "七", "八", "九"]
    if len(cuts) != len(chap):
        return folder, ident
    segs = {}
    for ci, k in enumerate(cuts):
        k1 = cuts[ci + 1] if ci + 1 < len(cuts) else len(flat)
        seg = flat[k:k1]
        while seg and (len(seg[-1][2].strip()) <= 1 or (not mk.match(seg[-1][2]) and len(seg[-1][2].strip()) <= 24 and _re5051.match(r"^[一二三四五六七八九十]?[^，。；：、！？]{2,24}$", seg[-1][2].strip()) and ci + 1 < len(cuts))):
            seg = seg[:-1]      # 末尾的章题行（下一章的标题）和单字页眉
        rows, exp = [], 1
        for q, i, l in seg:
            if len(l.strip()) <= 1:
                continue
            m0 = mk.match(l)
            if m0:
                exp = int(m0.group(1)) + 1
            while True:      # OCR 把相邻两条注释并成一行：在行中遇到下一个编号的标记时切开
                m2 = _re5051.search(r"[\[\(［]\s*%d\s*[\]\)］]" % exp, l[1:])
                if not m2:
                    break
                cut = m2.start() + 1
                rows.append((q, l[:cut]))
                l = l[cut:]
                exp += 1
            rows.append((q, l))
        segs[chap[ci]] = rows
    # 新页码：正文页按旧序，各章注释挪到该章最后一页之后
    after = {"前言": 23, "导论": 48, "一": 75, "二": 107, "三": 127, "四": 160, "五": 196, "六": 230, "七": 267, "八": 306, "九": 343}
    allp = sorted(int(f.stem[1:]) for f in (src / "json").iterdir() if f.suffix == ".json")
    new, order = {}, []        # order: (新页码, 内容类型, 旧页码, 行)
    n = 0
    for q in allp:
        if NA <= q <= NB:
            continue
        n += 1
        new[q] = n
        order.append((n, "body", q, pg.get(q)))
        for c, qa in after.items():
            if qa == q:
                bypage = {}
                for qq, l in segs[c]:
                    bypage.setdefault(qq, []).append(l)
                for qq in sorted(bypage):
                    n += 1
                    order.append((n, "note", qq, bypage[qq]))
    stamp = max((src / "full.txt").stat().st_mtime, _P5051(__file__).with_name("renwen_jobs_50_51.py").stat().st_mtime)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < stamp:
        if dst.exists():
            _shutil5051.rmtree(dst)
        (dst / "json").mkdir(parents=True)
        out = [parts[0]]
        for nn, kind, q, lines in order:
            if lines is not None:
                out.append(f"[p{nn:04d}]\n" + "\n".join(lines) + ("\n" if not lines or lines[-1] != "" else ""))
            f = src / "json" / f"p{q:04d}.json"
            if f.exists():
                j = _json5051.load(open(f, encoding="utf8"))
                j["page"] = nn
                _json5051.dump(j, open(dst / "json" / f"p{nn:04d}.json", "w", encoding="utf8"), ensure_ascii=False)
        (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + "·n", (lambda q: new.get(q, q))


def _center51(folder, lo, hi, skip=()):
    """51 号：版面上居中、与正文同号的短行（讲课的小节题，常带第二行“(第四章B节)”）。只在本机读 json 生成 --sub-at/--drop-at 参数，不输出正文"""
    import statistics
    out = []
    for p in range(lo, hi + 1):
        if p in skip:
            continue
        f = _P5051(ROOT + folder) / "json" / f"p{p:04d}.json"
        if not f.exists():
            continue
        j = _json5051.load(open(f, encoding="utf8"))
        W = j["W"]
        rows = sorted([(b, t.strip()) for b, t in zip(j["boxes"], j["texts"]) if 250 < b[1] < 2250 and t.strip()], key=lambda z: z[0][1])
        if len(rows) < 4:
            continue
        left = statistics.median(b[0] for b, t in rows)
        medh = statistics.median(b[3] - b[1] for b, t in rows)
        cand = []
        for k, (b, t) in enumerate(rows):
            w, c = b[2] - b[0], (b[0] + b[2]) / 2
            if 4 <= len(t) <= 40 and w < 1200 and abs(c - W / 2) < 80 and b[0] > left + 150 and not _re5051.search(r"[。！？；，：、]$", t) and not _re5051.fullmatch(r"[\d\s.．]*", t):
                cand.append((k, b, t))
        # 连续三行以上居中：是列表/公式，不是小题
        runs, keep = [], []
        for x in cand:
            if keep and x[0] == keep[-1][0] + 1:
                keep.append(x)
            else:
                if keep:
                    runs.append(keep)
                keep = [x]
        if keep:
            runs.append(keep)
        for r in runs:
            if len(r) >= 3:
                continue
            first = r[0]
            if (first[1][3] - first[1][1]) > medh * 1.25:
                continue      # 字号明显大的 --mid-sub 已经认了
            paren = None
            if len(r) == 2 and _re5051.fullmatch(r"[（(][^）)]{2,16}[）)]", r[1][2]):
                paren = r[1][2]
            elif len(r) == 2:
                continue
            title = first[2] + (paren or "")
            out += ["--sub-at", f"{p}|^{_re5051.escape(first[2])}$|{title}"]
            if paren:
                out += ["--drop-at", f"{p}|^{_re5051.escape(paren)}$"]
    return out


_F50, _M50 = _notes50()
JOBS.update({
    "驯化君主·前言": (_F50, ["--quote-block", "--pages", f"{_M50(8)}-{_M50(23) + 1}", "--first", "致谢", *at([(_M50(9), "简装本前言"), (_M50(13), "前言")]),
        "--run-head", "简装本前言", "--endnotes", "--drop", ONE]),
    "驯化君主": (_F50, ["--quote-block", "--pages", f"{_M50(25)}-{_M50(365)}", "--skip-pages", f"{_M50(48)}-{_M50(48)},{_M50(50)}-{_M50(50)}", "--first", "导论：执行权的暧昧性",
        *at([(_M50(q), t) for q, t in [(49, "第一部分 执行权的史前史"), (51, "一 亚里士多德：作为王权的执行权"), (76, "二 亚里士多德：在混合政体中缺席的执行人"), (108, "三 原始形态的执行官"),
             (128, "四 神学政治学的执行官"), (161, "第二部分 发现执行权"), (163, "五 马基雅维里和现代执行官"), (197, "六 霍布斯和权力的政治科学"),
             (231, "第三部分 宪政体制中的执行权"), (233, "七 执行权的宪政化"), (268, "八 执行权的中庸化"), (307, "九 执行权的共和化"), (344, "十 结语：形式和目的")]]),
        *[a_ for q, rx in [(25, r"^导论[：:]执行权的.{1,3}性$"), (51, r"^亚里士多德[：:]作为.{0,2}权的执行权$"), (76, r"^亚里士多德[：:]?$"), (76, r"^在混合政体中缺席的执行人$"),
                           (108, r"^原始形态的执行官$"), (128, r"^神学政治学的执行官$"), (131, r"^四$"), (163, r"^马基雅维里和现代执行官$"), (197, r"^霍布斯和权力的政治科学$"),
                           (233, r"^执行权的宪政化$"), (268, r"^执行权的中庸化$"), (307, r"^执行权的共和化$"), (344, r"^结语[：:]形式和目的$")] for a_ in ("--drop-at", f"{_M50(q)}|{rx}")],
        "--drop", r"^亚里[士上]多德[：:]作.{0,3}权的执行.$", "--drop", r"^三?\s*原始形态的执行.$", "--drop", r"^四\s*神学政治学的执行.{0,2}$", "--drop", r"^五?\s*马基雅维里和现代执行.$",
        "--drop", r"^六\s*霍布斯和权力的政治科学$", "--drop", r"^八\s*执行权的中.{1,2}化$",
        "--endnotes", "--mid-sub", "--mid-rel", "--drop", ONE]),

    "黑格尔导读·编者按与代序": ("51、黑格尔导读", ["--quote-block", "--pages", "9-39", "--first", "编者按", *at([(11, "代序")]), "--circled-notes", "--drop", ONE]),
    "黑格尔导读": ("51、黑格尔导读", ["--quote-indent", "9999", "--pages", "41-536", "--first", "一 1933—1934学年课程",
        *at([(71, "二 1934—1935学年课程"), (93, "三 1935—1936学年课程"), (137, "四 1936—1937学年课程"), (195, "五 1937—1938学年课程"), (327, "六 1938—1939学年课程")]),
        "--skip-pages", "410-410,426-426", "--fix", r"^[12]\. ?[ET]\.?$=>", "--fix", r"(?:[A-Za-zⅠⅡⅢⅣⅤⅥ1l°]{1,5}\s?)?\d{4}[—\-–]?\d{2,4}[.．]?\d{0,2}\s?(?:学?年)?课程(?!概要)=>",
        "--sub-at", r"69|^1933—1934年课程概要$|1933—1934年课程概要", "--sub-at", r"192|^1936—1937年课程概要$|1936—1937年课程概要", "--drop-at", r"50|^[一A]$", "--drop-at", r"406|^[12]\. ?[ET]\.?$", *_center51("51、黑格尔导读", 43, 536, (410, 426)),
        "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE]),
    "黑格尔导读·附录": ("51、黑格尔导读", ["--quote-block", "--pages", "539-693", "--first", "附录一 黑格尔关于实在事物的辩证法和现象学方法",
        *at([(637, "附录二 黑格尔哲学中的死亡概念")]),
        "--drop-at", r"539|^[一1I]$", "--drop-at", r"539|^黑格尔关于实在事物的辩证法$", "--fix", r"^和现象学方法$=>",
        "--drop-at", r"637|^(?:II|Ⅱ|11|二)$", "--drop-at", r"637|^黑格尔哲学中的死亡概念$", "--sub-at", r"637|^[(（]1933.{0,40}[)）]$|(1933—1934年课程最后两次讲课全文)",
        *_center51("51、黑格尔导读", 539, 693),
        "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE]),
    "黑格尔导读·附录三": ("51、黑格尔导读", ["--quote-indent", "9999", "--pages", "694-727", "--first", "附录三 《精神现象学》的结构",
        *at([(697, "附录三 前言"), (698, "附录三 导论"), (705, "附录三 第二部分 理性")]),
        "--bef", r"698|^第一部分|附录三 第一部分 意识和自我意识", "--drop-at", r"698|^第一部分[(（]=A\. 意识和 ?B\. 自我意识[；;]$", "--drop-at", r"698|^=第一章至第四章[)）]$",
        "--drop-at", r"705|^第二部分[(（]=C\. 理性[；;]=第五章至第八章[)）]$",
        "--drop-at", r"694|^(?:III|Ⅲ|111|三)$", "--drop-at", r"694|^《精神现象学》的结构$", "--drop-at", r"697|^言$", "--drop-at", r"698|^导论$",
        "--circled-notes", "--drop", ONE]),
})
RENWEN.extend([
    {"num": 50, "title": "驯化君主", "parts": ["驯化君主·前言", "驯化君主"], "author": "哈维·C.曼斯菲尔德（Harvey C. Mansfield）"},
    {"num": 51, "title": "黑格尔导读", "parts": ["黑格尔导读·编者按与代序", "黑格尔导读", "黑格尔导读·附录", "黑格尔导读·附录三"], "author": "亚历山大·科耶夫（Alexandre Kojève）"},
])
