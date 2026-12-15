# 《人文与社会译丛》135、137、138、139 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json135
import re as _re135


def _scaled135(folder, target=1764, ymax=1950):
    """扫描图偏小（宽约 1100）或页很高：生成一份放大了 x 坐标（y 压到 ≤ymax）的版面副本（<文件夹>·x），任务改读副本；
    kawabata_stage 的引文块阈值按约 1764 宽、300<y<2000 定"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·x")
    if not (src / "json").exists():
        return folder + "·x"
    (dst / "json").mkdir(parents=True, exist_ok=True)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < (src / "full.txt").stat().st_mtime:
        shutil.copyfile(src / "full.txt", dst / "full.txt")
    for f in (src / "json").iterdir():
        g = dst / "json" / f.name
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime:
            continue
        j = _json135.load(open(f, encoding="utf8"))
        kx = target / j["W"]
        ky = min(kx, ymax / j["H"])
        j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * ky)
        _json135.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"


def _endnotes135(folder, NA, NB, chaps, heads=(), skip=(), scale=True, restart=False, poems=None):
    """全书后置尾注（[n] 全书连续编号，注释集中在 NA-NB 页）：按各章正文里 [n] 标记首次出现的位置把注释分配给各章，
    每章编号重新从 1 起（正文标记与注释同步改），并把该章的注释行挪到该章最后一页之后，另存成副本 <文件夹>·n
    （页码重新编号、版面坐标按 _scaled135 放大），这样 --endnotes 才能按章对上。chaps: [(章名, 起页, 止页)]（止页含）；
    heads: 注释页里要丢的页眉/标题行（整行相等）；skip: 要跳过不收的页。返回 (副本文件夹名, 旧页码→新页码函数)。
    副本只在 mingzhu/src 下，不动原始 OCR 数据；src 尚未生成时原样返回。"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·n")
    ident = lambda q: q
    if not (src / "full.txt").exists() or not (src / "json").exists():
        return folder, ident
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re135.split(r"^\[p(\d{4})\]\s*$", txt, flags=_re135.M)
    pg = {int(parts[i]): parts[i + 1].split("\n") for i in range(1, len(parts), 2)}
    mk = _re135.compile(r"^\s*[\[\(［]\s*(\d{1,3})\s*[\]\)］]")
    anyk = _re135.compile(r"\[\s*(\d{1,3})\s*\]")
    # 1. 注释：按 1,2,3… 连续编号切条；OCR 并行的相邻两条在行中遇到下一个编号时切开
    notes, exp, last_n = {}, 1, 0
    for q in range(NA, NB + 1):
        if q in skip:
            continue
        for l in pg.get(q, []):
            t = l.strip()
            if len(t) <= 1 or t in heads or _re135.fullmatch(r"[\d\s]*", t):
                continue
            m = mk.match(l)
            if m and exp <= int(m.group(1)) <= exp + 3:      # 个别注释 OCR 丢了编号：容许跳号，丢号的注并进前一条
                exp = int(m.group(1))
                notes[exp] = [(q, l)]
                exp += 1
            elif notes:
                notes[last_n].append((q, l))
            if not notes:
                continue
            last_n = max(notes)
            while True:
                m2 = _re135.search(r"[\[\(［]\s*%d\s*[\]\)］]" % exp, notes[last_n][-1][1][1:])
                if not m2:
                    break
                last = notes[last_n][-1]
                cut = m2.start() + 1
                notes[last_n][-1] = (last[0], last[1][:cut])
                notes[exp] = [(last[0], last[1][cut:])]
                last_n = exp
                exp += 1
    nmax = exp - 1
    if restart:      # 每章注释各自从 1 起：序号回落（≤5）处是新的一章
        notes, segs, last, last_n = {}, [{}], 0, None
        for q in range(NA, NB + 1):
            if q in skip:
                continue
            for l in pg.get(q, []):
                t = l.strip()
                if len(t) <= 1 or t in heads or _re135.fullmatch(r"[\d\s]*", t):
                    continue
                m = mk.match(l)
                if m:
                    n = int(m.group(1))
                    if n <= last and n <= 5:
                        segs.append({})
                    elif n <= last:
                        m = None
                if m:
                    last = n
                    last_n = n
                    segs[-1][n] = [(q, l)]
                    continue
                if last_n is not None:
                    segs[-1][last_n].append((q, l))
        if len(segs) != len(chaps):
            return folder, ident
        chn = {ci: segs[ci] for ci in range(len(chaps))}
    else:
        # 2. 各章编号范围：按正文里 [n] 标记首次出现的章
        owner = {}
        for ci, (name, a, b) in enumerate(chaps):
            for q in range(a, b + 1):
                for l in pg.get(q, []):
                    for m in anyk.finditer(l):
                        n = int(m.group(1))
                        if 1 <= n <= nmax and n not in owner:
                            owner[n] = ci
        cur, rng = 0, {}
        for n in range(1, nmax + 1):
            cur = max(cur, owner.get(n, cur))
            rng.setdefault(cur, []).append(n)
        chn = {ci: {n: notes[n] for n in r if n in notes} for ci, r in rng.items()}
    # 每章实有的注（丢了编号的注并进了前一条）：按序重编成 1..k；正文里对不上的标记去掉
    comp = {ci: {n: k + 1 for k, n in enumerate(sorted(d))} for ci, d in chn.items()}
    hi = {ci: max(d) for ci, d in chn.items() if d}
    lo = {ci: min(d) if not restart else 1 for ci, d in chn.items() if d}
    def renum_body(ci, l):
        if ci not in hi:
            return l
        def f(m):
            n = int(m.group(1))
            if not lo[ci] <= n <= hi[ci]:
                return m.group(0)
            return "[%d]" % comp[ci][n] if n in comp[ci] else ""
        return anyk.sub(f, l)
    # 3. 新页序：正文页按旧序（跳过注释页），各章注释页接在该章止页之后
    allp = sorted(int(f.stem[1:]) for f in (src / "json").iterdir() if f.suffix == ".json")
    chap_of = {q: ci for ci, (name, a, b) in enumerate(chaps) for q in range(a, b + 1)}
    after = {b: ci for ci, (name, a, b) in enumerate(chaps)}
    new, order, n_ = {}, [], 0
    for q in allp:
        if NA <= q <= NB:
            continue
        n_ += 1
        new[q] = n_
        ci = chap_of.get(q)
        order.append((n_, q, [renum_body(ci, l) for l in pg.get(q, [])] if ci is not None else pg.get(q)))
        if q in after and chn.get(after[q]):
            c = after[q]
            bypage = {}
            for n in sorted(chn[c]):
                for qq, l in chn[c][n]:
                    l2 = _re135.sub(r"^(\s*[\[\(［]\s*)%d(\s*[\]\)］])" % n, lambda m: "%s%d%s" % (m.group(1), comp[c][n], m.group(2)), l, count=1) if mk.match(l) else l
                    bypage.setdefault(qq, []).append(l2)
            for qq in sorted(bypage):
                n_ += 1
                order.append((n_, qq, bypage[qq]))
    stamp = max((src / "full.txt").stat().st_mtime, _P(__file__).with_name("renwen_jobs_135_139.py").stat().st_mtime)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < stamp:
        if dst.exists():
            shutil.rmtree(dst)
        (dst / "json").mkdir(parents=True)
        out = [parts[0]]
        for nn, q, lines in order:
            if lines is not None:
                out.append(f"[p{nn:04d}]\n" + "\n".join(lines) + ("\n" if not lines or lines[-1] != "" else ""))
            f = src / "json" / f"p{q:04d}.json"
            if f.exists():
                j = _json135.load(open(f, encoding="utf8"))
                if scale:
                    kx = 1764 / j["W"]
                    ky = min(kx, 1950 / j["H"])
                    j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
                    j["W"], j["H"] = 1764, round(j["H"] * ky)
                j["page"] = nn
                if poems and q in poems and nn == new.get(q):      # 诗行（版面上缩进浅、短行）：把 x 移到引文块的缩进范围，让 --quote-block 当引文认（建诗时再成 诗：）
                    L0 = 202
                    for k_, (t_, b_) in enumerate(zip(j["texts"], j["boxes"])):
                        sel = poems[q]
                        hit = (k_ in sel) if not isinstance(sel, str) else (len(t_.strip()) <= 14 and 60 < b_[0] * 0 + (b_[0] / (1764 / 1700) - L0) < 135 and 150 < b_[1] < 1950)
                        if hit:
                            d_ = L0 * (1764 / 1700) + 175 - b_[0]
                            b_[0] += d_
                            b_[2] += d_
                _json135.dump(j, open(dst / "json" / f"p{nn:04d}.json", "w", encoding="utf8"), ensure_ascii=False)
        (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + "·n", (lambda q: new.get(q, q))


_CIRC135 = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _digitnotes135(folder, lo, hi, ymin=0.69, scale=True):
    """页脚注是阿拉伯数字起头（“5 Ibid., 5.”）、正文标记是粘在标点/行末的小数字：按版面（框的 y 坐标 > ymin*页高、段首是 1～2 位数字）认出页末的注释段，
    把序号改成 ①②…（按本页顺序），并在正文里把与该序号数值相同、紧贴标点或行末的数字换成对应的 ①②…，这样 --circled-notes 才认；
    副本 <文件夹>·d（页码不变；版面坐标按 _scaled135 放大）。对不上标记的注释照样保留（标记被 OCR 丢了）。副本只在 mingzhu/src 下。"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·d")
    if not (src / "full.txt").exists() or not (src / "json").exists():
        return folder + "·d"
    stamp = max((src / "full.txt").stat().st_mtime, _P(__file__).with_name("renwen_jobs_135_139.py").stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + "·d"
    if dst.exists():
        shutil.rmtree(dst)
    (dst / "json").mkdir(parents=True)
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re135.split(r"^\[p(\d{4})\]\s*$", txt, flags=_re135.M)
    out = [parts[0]]
    stats = {}
    PU = "。，；：！？、”’）」》…—"
    for i in range(1, len(parts), 2):
        q = int(parts[i])
        lines = parts[i + 1].split("\n")
        f = src / "json" / f"p{q:04d}.json"
        j = _json135.load(open(f, encoding="utf8")) if f.exists() else None
        if j is not None and lo <= q <= hi:
            H = j["H"]
            pos = {}
            for t_, b_ in zip(j["texts"], j["boxes"]):
                pos.setdefault(t_.strip()[:8], b_)
            idx = [k for k, l in enumerate(lines) if l.strip()]
            fn, k = [], len(idx)
            while k > 0:      # 自页尾往前：段首 1～2 位数字、版面落在页下部的段落是注释；中间夹着不以数字起头的段落（注释的续行）也并进去
                l = lines[idx[k - 1]]
                b = pos.get(l.strip()[:8])
                m = _re135.match(r"^(\d{1,2})\s*(?![\d.．])", l)
                if m and b is not None and b[1] > ymin * H:
                    fn.append((idx[k - 1], int(m.group(1)), m.end()))
                    k -= 1
                    continue
                b2 = pos.get(l.strip()[:8])
                if fn and b2 is not None and b2[1] > ymin * H and not m:
                    k -= 1
                    continue
                break
            fn.sort()
            if fn:
                first = fn[0][0]
                nums = [n for _, n, _ in fn]
                if len(nums) <= 20:
                    used = set()
                    newl = list(lines)
                    for r, (li, n, e) in enumerate(fn):
                        newl[li] = _CIRC135[r] + lines[li][e:].lstrip()
                    for r, (li, n, e) in enumerate(fn):
                        pat = _re135.compile(r"(?<![\d.])%d(?!\d)" % n)
                        hit = False
                        for bi in idx:
                            if bi >= first or hit:
                                break
                            L = newl[bi]
                            for m in pat.finditer(L):
                                a, z = m.start(), m.end()
                                prev = L[a - 1] if a else ""
                                nxt = L[z] if z < len(L) else ""
                                if prev and (prev in PU or (nxt == "" or nxt in PU)) and prev not in "第共约至自从与和及，、":
                                    if prev in PU or prev in "”’" or "\u4e00" <= prev <= "\u9fff" or prev.isalpha():
                                        newl[bi] = L[:a] + _CIRC135[r] + L[z:]
                                        hit = True
                                        break
                        used.add(r) if hit else None
                    lines = newl
                    stats[q] = (len(fn), len(used))
        out.append(f"[p{q:04d}]\n" + "\n".join(lines) + ("\n" if not lines or lines[-1] != "" else ""))
        if j is not None:
            if scale:
                kx = 1764 / j["W"]
                ky = min(kx, 1950 / j["H"])
                j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
                j["W"], j["H"] = 1764, round(j["H"] * ky)
            _json135.dump(j, open(dst / "json" / f"p{q:04d}.json", "w", encoding="utf8"), ensure_ascii=False)
    for f in (src / "json").iterdir():      # full.txt 里没有的空页也带上 json
        if not (dst / "json" / f.name).exists():
            shutil.copyfile(f, dst / "json" / f.name)
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    globals().setdefault("_STATS135", {})[folder] = stats
    return folder + "·d"


# ---------------- 139 暴力：思无所限 ----------------
_F139 = _scaled135("139、暴力：思无所限")
_C139 = [(16, "导论"), (28, "第一章 卡尔·施密特的困境"), (69, "第二章 瓦尔特·本雅明：神圣暴力？"), (109, "第三章 汉娜·阿伦特：论暴力与权力"),
         (142, "第四章 弗朗茨·法农对暴力的批判"), (168, "第五章 杨·阿斯曼：摩西区分与宗教暴力"), (205, "第六章 对暴力与非暴力的反思")]
JOBS.update({
    "暴力：思无所限·前言": (_F139, ["--quote-block", "--pages", "9-14", "--first", "中文版序", *at([(9, "中文版序"), (11, "致谢"), (12, "前言")]),
                              "--run-head", "暴力：思无所限", "--run-head", "前言", "--drop", ONE]),
    "暴力：思无所限": (_F139, ["--quote-block", "--pages", "16-233", "--first", "导论", *at(_C139),
                          "--run-head", "暴力：思无所限", "--run-head", "导论", "--run-head", "第一章卡尔·施密特的困境", "--run-head", "第六章对暴力与非暴力的反思",
                          "--drop-at", r"28|^卡尔·施密特的困境$", "--drop-at", r"142|^弗朗茨·法农对暴力的批判$",
                          "--drop-at", r"109|^第三章$", "--drop-at", r"109|^汉娜·阿伦特：论暴力与权力$", "--drop-at", r"199|^二$", "--drop-at", r"205|^(对暴力与非暴力的反思|参)$",
                          "--mid-sub", "--mid-rel", "--drop", ONE]),
})
RENWEN.append({"num": 139, "title": "暴力：思无所限", "parts": ["暴力：思无所限·前言", "暴力：思无所限"], "author": "理查德·J.伯恩斯坦（Richard J. Bernstein）"})


# ---------------- 137 自由意志、能动性与生命的意义 ----------------
_CH137 = [("引言", 12, 18), ("一", 19, 44), ("二", 45, 68), ("三", 69, 93), ("四", 94, 129), ("五", 130, 154), ("六", 155, 180), ("七", 181, 203), ("八", 204, 232)]
_F137, _M137 = _endnotes135("137、自由意志、能动性与生命的意义", 266, 277, _CH137,
                           heads=("注释", "引言", "第八章人际关系和生命的意义"))
_T137 = [(19, "第一章 为根源论观点辩护"), (45, "第二章 事件因果与非因果自由意志论的问题"), (69, "第三章 行动者因果自由意志论的前景"), (94, "第四章 反对相容论的一个操纵论证"),
         (130, "第五章 自由意志怀疑论和理性思虑"), (155, "第六章 不包含基本应得意义的道德责任"), (181, "第七章 自由意志怀疑论与犯罪行为"), (204, "第八章 人际关系和生命的意义")]
_P137 = [q for q, t in _T137]
_END137 = [_M137(q) for q in _P137[1:]] + [_M137(233)]
JOBS.update({
    "自由意志、能动性与生命的意义·致谢与引言": (_F137, ["--quote-block", "--pages", f"{_M137(9)}-{_M137(19) - 1}", "--first", "致谢", *at([(_M137(12), "引言")]),
                                          "--run-head", "自由意志、能动性与生命的意义", "--endnotes", "--drop", ONE]),
    "自由意志、能动性与生命的意义": (_F137, ["--quote-block", "--pages", f"{_M137(19)}-{_M137(233) - 1}", "--first", "第一章 为根源论观点辩护", *at([(_M137(q), t) for q, t in _T137]),
                              *[a_ for q, rx in [(19, r"^第一章为根源论观点辩护$"), (45, r"^第二章事件因果与非因果自由意$"), (45, r"^志论的问题$"), (69, r"^第三章行动者因果自由意志论的$"), (69, r"^前景$"),
                                                (94, r"^第四章反对相容论的一个操纵论$"), (94, r"^证$"), (130, r"^第五章自由意志怀疑论和理性思$"), (130, r"^虑$"),
                                                (155, r"^第六章不包含基本应得意义的道$"), (155, r"^德责任$"), (181, r"^第七章自由意志怀疑论与犯罪行$"), (181, r"^为$"),
                                                (204, r"^第八章人际关系和生命的意义$")] for a_ in ("--drop-at", f"{_M137(q)}|{rx}")],
                              "--run-head", "自由意志、能动性与生命的意义", "--header-min", "10", "--endnotes",
                              "--sub-at", f"{_M137(31)}|^仅仅是衍生责任？$|仅仅是衍生责任？", "--sub-at", f"{_M137(43)}|^保留对“构成影响”的直觉$|保留对“构成影响”的直觉",
                              "--sub-at", f"{_M137(95)}|^相容论，以及如何抵抗它$|相容论，以及如何抵抗它", "--sub-at", f"{_M137(126)}|^不对称性、可称赞性和操纵$|不对称性、可称赞性和操纵",
                              "--mid-sub", "--mid-rel", "--drop", ONE]),
})
RENWEN.append({"num": 137, "title": "自由意志、能动性与生命的意义", "parts": ["自由意志、能动性与生命的意义·致谢与引言", "自由意志、能动性与生命的意义"], "author": "德克·佩里布姆（Derk Pereboom）"})


# ---------------- 138 自由与多元论：以赛亚·伯林思想研究 ----------------
_F138 = _digitnotes135("138、自由与多元论：以赛亚·伯林思想研究", 7, 234)
_C138 = [(11, "第一章 刺猬与狐狸"), (25, "第二章 三条主线"), (60, "第三章 自由的背叛"), (83, "第四章 两种自由概念"), (118, "第五章 启蒙及其批评者"),
         (152, "第六章 多元论与自由主义"), (179, "第七章 伯林之后"), (207, "第八章 伯林的成就")]
JOBS.update({
    "自由与多元论·序言": (_F138, ["--quote-block", "--pages", "7-8", "--first", "序言", "--run-head", "序言", "--run-head", "自由与多元论：以赛亚·伯林思想研究", "--circled-notes", "--drop", ONE]),
    "自由与多元论": (_F138, ["--quote-block", "--pages", "11-234", "--first", "第一章 刺猬与狐狸", *at(_C138),
                        *[a_ for t_ in ("第一章刺猬与狐狸", "第二章三条主线", "第三章自由的背叛", "第四章两种自由概念", "第五章启蒙及其批评者", "第六章多元论与自由主义", "第七章伯林之后", "第八章伯林的成就") for a_ in ("--run-head", t_)],
                        "--run-head", "自由与多元论：以赛亚·伯林思想研究", "--drop-at", r"160|^五$", "--circled-notes", "--mid-sub", "--mid-rel", "--drop", ONE]),
})
RENWEN.append({"num": 138, "title": "自由与多元论：以赛亚·伯林思想研究", "parts": ["自由与多元论·序言", "自由与多元论"], "author": "乔治·克劳德（George Crowder）"})


# ---------------- 135 世俗主义之乐：我们当下如何生活（论文集，乔治·莱文编） ----------------
_CH135 = [("导言", 13, 32), ("一", 33, 62), ("二", 63, 79), ("三", 80, 97), ("四", 98, 116), ("五", 117, 135), ("六", 136, 156), ("七", 157, 171),
          ("八", 172, 188), ("九", 189, 209), ("十", 210, 232)]
_F135, _M135 = _endnotes135("135、世俗主义之乐", 251, 283, _CH135, restart=True, poems={70: set(range(0, 8)), 189: {2, 3, 4, 5}, 227: "r", 228: "r", 229: "r", 230: "r", 231: "r", 232: "r"},
                           heads=("注释", "导言", "一世俗主义面临的挑战", "二祛魅返魅", "三施魅？不，谢谢！", "四休克疗法、戏剧化与实践智慧", "五弗洛伊德的无助", "六世俗奇迹",
                                  "七人类出现以前的道德基础", "八事实是神圣的", "九达尔文式施魅", "十湿脚的下层植被：达尔文式的沉浸", "世俗主义之乐"))
_T135 = [(33, "一 世俗主义面临的挑战（菲利普·基彻）"), (63, "二 祛魅—返魅（查尔斯·泰勒）"), (80, "三 施魅？不，谢谢！（布鲁斯·罗宾斯）"),
         (98, "四 休克疗法、戏剧化与实践智慧（威廉·E.康诺利）"), (117, "五 弗洛伊德的无助（亚当·菲利普斯）"), (136, "六 世俗奇迹（保罗·科斯塔）"),
         (157, "七 人类出现以前的道德基础（弗兰斯·B.M.德瓦尔）"), (172, "八 事实是神圣的（大卫·斯隆·威尔逊）"), (189, "九 达尔文式施魅（罗伯特·J.理查兹）"),
         (210, "十 湿脚的下层植被：达尔文式的沉浸（丽贝卡·斯托特）")]
_D135 = [(33, [r"^一世俗主义面临的挑战$", r"^菲利普·基彻$"]), (63, [r"^二祛魅$", r"^[—-]返魅$", r"^查尔斯·泰勒$"]), (80, [r"^三施魅？不，谢谢！$", r"^布鲁斯·罗宾斯$"]),
         (98, [r"^四休克疗法、戏剧化与实践智慧$", r"^威廉·E\.康诺利$"]), (117, [r"^五弗洛伊德的无助$", r"^亚当·菲利普斯$"]), (136, [r"^六世俗奇迹$", r"^保罗·科斯塔$"]),
         (157, [r"^七人类出现以前的道德基础$", r"^弗兰斯·B\.M\.德瓦尔$"]), (172, [r"^八事实是神圣的$", r"^大卫·斯隆·威尔逊$"]), (189, [r"^九达尔文式施魅$", r"^罗伯特·J\.理查兹$"]),
         (210, [r"^十湿脚的下层植被：达尔文式的沉$", r"^浸$", r"^丽贝卡·斯托特$"])]
JOBS.update({
    "世俗主义之乐·致谢": (_F135, ["--quote-block", "--pages", f"{_M135(11)}-{_M135(12)}", "--first", "致谢", "--drop", ONE]),
    "世俗主义之乐·导言": (_F135, ["--quote-block", "--pages", f"{_M135(13)}-{_M135(33) - 1}", "--first", "导言（乔治·莱文）", *at([(_M135(13), "导言（乔治·莱文）")]),
                           "--drop-at", f"{_M135(13)}|^乔治·莱文$", "--run-head", "世俗主义之乐", "--endnotes", "--drop", ONE]),
    "世俗主义之乐": (_F135, ["--quote-block", "--pages", f"{_M135(33)}-{_M135(233) - 1}", "--first", _T135[0][1], *at([(_M135(q), t) for q, t in _T135]),
                        *[a_ for q, rxs in _D135 for rx in rxs for a_ in ("--drop-at", f"{_M135(q)}|{rx}")],
                        "--run-head", "世俗主义之乐", "--header-min", "10", "--sub", r"^[二三四五六七八九十]$", "--endnotes",
                        "--sub-at", f"{_M135(137)}|^在这个世界上感到自在吗？$|在这个世界上感到自在吗？",
                        "--sub-at", f"{_M135(159)}|^情感关联$|情感关联", "--sub-at", f"{_M135(160)}|^灵长类动物具有同情的证据$|灵长类动物具有同情的证据", "--sub-at", f"{_M135(162)}|^亲社会倾向$|亲社会倾向",
                        "--sub-at", f"{_M135(207)}|^有魅力的达尔文遗产：自然界中的心智$|有魅力的达尔文遗产：自然界中的心智", "--mid-sub", "--mid-rel", "--drop", ONE]),
})
RENWEN.append({"num": 135, "title": "世俗主义之乐", "parts": ["世俗主义之乐·致谢", "世俗主义之乐·导言", "世俗主义之乐"], "author": "乔治·莱文（George Levine）"})
