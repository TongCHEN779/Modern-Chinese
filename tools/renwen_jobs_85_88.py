# 《人文与社会译丛》85、86、88 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json8588
import re as _re8588
import difflib as _dl8588
import shutil as _sh8588
import sys as _sys8588
from pathlib import Path as _P8588

_RAW8588 = _P8588("/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/")


def _tblidx8588(j, wmax=520):
    """版面上的表格区：按行（y 相近）分组，连续的“单元格式”行（各框都窄；一行≥2框，或单框≤10字）里含多框行的一段，返回要去掉的框下标集合。"""
    bx = sorted(range(len(j["texts"])), key=lambda i: (j["boxes"][i][1] + j["boxes"][i][3]) / 2)
    rows, cur, last = [], [], None
    for i in bx:
        b = j["boxes"][i]
        yc = (b[1] + b[3]) / 2
        if last is not None and yc - last > 28:
            rows.append(cur); cur = []
        cur.append(i)
        if len(cur) == 1:
            last = yc
    if cur:
        rows.append(cur)
    def cell(r):
        if any(j["boxes"][i][2] - j["boxes"][i][0] >= wmax for i in r):
            return False
        if len(r) >= 2:
            return True
        t = j["texts"][r[0]].strip()
        return len(t) <= 10 and not t.endswith(("。", "！", "？"))
    flags = [cell(r) for r in rows]
    gone, k = set(), 0
    while k < len(rows):
        if not flags[k]:
            k += 1
            continue
        m = k
        while m < len(rows) and flags[m]:
            m += 1
        run = list(range(k, m))
        multi = [q for q in run if len(rows[q]) >= 2]
        if len(run) >= 3 and multi:
            lo, hi = multi[0], multi[-1]
            lo = max(k, lo - 2)
            for q in range(lo, hi + 1):
                gone |= set(rows[q])
        k = m
    return gone


def _paras8588(j, force=()):
    """页内删了表格/注释后，按版面把剩下的框重新连成段（缩进或上一行没写满就另起一段）。"""
    bs = sorted(zip(j["texts"], j["boxes"]), key=lambda z: (round(z[1][1] / 20), z[1][0]))
    bs = [(t.strip(), b) for t, b in bs if t.strip()]
    wide = [b for t, b in bs if b[2] - b[0] > 900]
    if not bs:
        return []
    L = min(b[0] for b in wide) if wide else min(b[0] for _, b in bs)
    R = max(b[2] for b in wide) if wide else max(b[2] for _, b in bs)
    out, prev = [], None
    for t, b in bs:
        if prev is not None and b[0] <= L + 60 and prev[2] >= R - 120 and t not in force:
            out[-1] += t
        else:
            out.append(t)
        prev = b
    return out


def _stars8588(j):
    """页脚的 * / ** 脚注（小字号）：按版面把脚注区挪到页末，注首行以 ①②③ 起头，正文里的 * 依次改成 ①②③，
    使 --circled-notes 能抽成脚注。返回该页新的行列表，找不到标记框时返回 None。"""
    C = "①②③④⑤⑥"
    hs = sorted(b[3] - b[1] for b in j["boxes"])
    if not hs:
        return None
    med = hs[len(hs) // 2]
    mk = sorted([(b[1], b[0], i) for i, (t, b) in enumerate(zip(j["texts"], j["boxes"]))
                 if len(t.strip()) <= 3 and (b[3] - b[1]) < 0.7 * med and b[1] > 1200 and (_re8588.fullmatch(r"[*＊字]{1,3}", t.strip()) or t.strip() == "†")])
    if not mk:
        return None
    y0 = mk[0][0] - 25
    reg = [i for i, b in enumerate(j["boxes"]) if b[1] >= y0 and (b[3] - b[1]) < 0.92 * med]
    mset = {m[2] for m in mk}
    note_i = sorted((i for i in reg if i not in mset), key=lambda i: (round(j["boxes"][i][1] / 20), j["boxes"][i][0]))
    notes, used = [], set()
    for n, (my, mx, mi) in enumerate(mk):
        first = min((i for i in note_i if abs(j["boxes"][i][1] - my) <= 30 and j["boxes"][i][0] >= mx - 5), key=lambda i: abs(j["boxes"][i][1] - my), default=None)
        if first is not None:
            used.add(first)
    for i in note_i:
        t = j["texts"][i].strip()
        if i in used:
            n = sorted(used, key=lambda q: j["boxes"][q][1]).index(i)
            notes.append(C[min(n, 5)] + t)
        elif notes:
            notes[-1] += t
    keep = [i for i in range(len(j["texts"])) if i not in set(reg)]
    body = _paras8588({"texts": [j["texts"][i] for i in keep], "boxes": [j["boxes"][i] for i in keep]})
    c = [0]
    def rep(m):
        c[0] += 1
        return C[min(c[0] - 1, 5)]
    body = [_re8588.sub(r"[*＊]{1,3}", rep, l) for l in body]
    return body + notes


def _noten8588(folder, suffix, heads, tails, tables=(), stars=(), rebuild=()):
    """章末的“注释”区（文献出处清单，OCR 混乱）整体去掉：另存副本 <文件夹>+suffix（json 与 full.txt 都改，页码不变）。
    heads: {页: 页内“注释”标题框的 y}，该页 y≥标题的框去掉；tails: 页码列表，整页清空。只在本机处理，不输出正文。"""
    src, dst = _RAW8588 / folder, _P8588(ROOT + folder + suffix)
    if not (src / "full.txt").exists():
        return folder + suffix
    me = _P8588("/Users/tchen/Documents/Github/Modern-Chinese/tools/renwen_jobs_85_88.py")
    stamp = max((src / "full.txt").stat().st_mtime, me.stat().st_mtime if me.exists() else 0)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    rm, rebuilt = {}, {}
    for f in (src / "json").iterdir():
        if f.suffix != ".json":
            continue
        p = int(f.stem[1:])
        j = _json8588.load(open(f, encoding="utf8"))
        if p in tails:
            rm[p] = {t.strip() for t in j["texts"]}
            j["texts"], j["boxes"] = [], []
        else:
            drop = set()
            if p in heads:
                drop |= {i for i, b in enumerate(j["boxes"]) if b[1] >= heads[p] - 1}
            if p in tables:
                drop |= _tblidx8588(j)
            if drop:
                rm[p] = {j["texts"][i].strip() for i in drop}
                j["texts"] = [t for i, t in enumerate(j["texts"]) if i not in drop]
                j["boxes"] = [b for i, b in enumerate(j["boxes"]) if i not in drop]
            st = _stars8588(j) if p in stars else None
            if st is not None:
                rebuilt[p] = st
            elif drop or p in rebuild:
                rebuilt[p] = _paras8588(j, force=rebuild.get(p, ()) if isinstance(rebuild, dict) else ())
        _json8588.dump(j, open(dst / "json" / f.name, "w", encoding="utf8"), ensure_ascii=False)
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re8588.split(r"^(\[p\d{4}\])\s*$", txt, flags=_re8588.M)
    out = [parts[0]]
    for i in range(1, len(parts), 2):
        p = int(parts[i][2:6])
        body = parts[i + 1].split("\n")
        if p in tails:
            body = []
        elif p in rebuilt:
            body = rebuilt[p]
        out += [parts[i], "\n".join(body) + "\n"]
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + suffix


def _subs8588(folder, items, tol=1, thr=0.78):
    """按目录小题 [(标题, 估计页)] 在版面里找对应的短行，生成 --sub-at 参数（页|^原行$|标题）；找不到的只在 stderr 报标题。"""
    out = []
    norm = lambda s: _re8588.sub(r"[\s“”\"'‘’、，。：:；;（）()]", "", s)
    for title, pg in items:
        best = None
        for p in sorted(range(pg - tol, pg + tol + 1), key=lambda q: abs(q - pg)):
            f = _P8588(ROOT + folder) / "json" / f"p{p:04d}.json"
            if not f.exists():
                continue
            j = _json8588.load(open(f, encoding="utf8"))
            for t, b in zip(j["texts"], j["boxes"]):
                t = t.strip()
                if not t or len(norm(t)) > len(norm(title)) + 4:
                    continue
                r = _dl8588.SequenceMatcher(None, norm(t), norm(title)).ratio()
                if r >= thr and (best is None or r > best[0]):
                    best = (r, p, t)
            if best and best[0] >= 0.95:
                break
        if best:
            out += ["--sub-at", f"{best[1]}|^{_re8588.escape(best[2])}$|{title}"]
        else:
            print(f"[85_88] 小题未找到：{title}（约 p{pg}）", file=_sys8588.stderr)
    return out


def _dethits8588(folder, a, b, skip=(), mingap=70, maxlen=20, root=None):
    """版面上与正文左缘对齐（或略缩进）、字号不小于正文、单独成行、上方空距明显的无标点短行 = 小标题：返回 [(页, 文字)]（只在本机读 json）。"""
    out = []
    for p in range(a, b + 1):
        f = (root or _P8588(ROOT + folder)) / "json" / f"p{p:04d}.json"
        if not f.exists() or p in skip:
            continue
        j = _json8588.load(open(f, encoding="utf8"))
        bs = sorted([(t.strip(), bx) for t, bx in zip(j["texts"], j["boxes"]) if t.strip()], key=lambda z: z[1][1])
        if len(bs) < 8:
            continue
        wide = [bx for t, bx in bs if bx[2] - bx[0] > 900]
        if not wide:
            continue
        L = min(bx[0] for bx in wide)
        for i, (t, bx) in enumerate(bs):
            if not (2 <= len(t) <= maxlen) or t == "注释" or _re8588.search(r"[。，；：！？“”（）()\d…—《》]", t):
                continue
            if bx[1] < 330 or bx[1] > 2300 or not (-20 <= bx[0] - L <= 130) or bx[2] - bx[0] > 900:
                continue
            if i == 0 or bx[1] - bs[i - 1][1][3] < mingap:
                continue
            out.append((p, t))
    return out


def _det8588(hits):
    return [x for p, t in hits for x in ("--sub-at", f"{p}|^{_re8588.escape(t)}$|{t}")]


# ---------------------------------------------------------------- 85
_F85 = "85、妇女在经济发展中的角色"
_H85 = {36: 2152, 51: 1455, 64: 949, 79: 1803, 102: 369, 114: 1656, 135: 590, 150: 1595, 166: 1312, 186: 2036, 201: 1958, 215: 1871}
_ST85 = [15, 17, 38, 53, 65, 81, 83, 103, 116, 136, 151, 153, 168, 188, 203, 217]
_T85 = [q for h in _H85 for q in range(h + 1, min(s for s in _ST85 if s > h)) ]
_N85 = _noten8588(_F85, "·n", _H85, set(_T85), tables=set(range(15, 217)), stars=set(range(15, 217)))
_C85 = [(15, "第一部分 在农村"), (17, "第一章 男性和女性农业制度"), (38, "第二章 一夫多妻制的经济学"), (53, "第三章 欧洲人统治下妇女地位的丧失"), (65, "第四章 临时工"),
        (81, "第二部分 在城镇"), (83, "第五章 男人世界中的妇女"), (103, "第六章 工业：从小窝棚到工厂"), (116, "第七章 受过教育的妇女"), (136, "第八章 城市等级中的妇女"),
        (151, "第三部分 从农村到城镇"), (153, "第九章 城镇的诱惑"), (168, "第十章 妇女在城市的工作机会"), (188, "第十一章 失业的恐慌"), (203, "第十二章 女性教育的设计")]
_RH85 = []
for _p, _t in _C85:
    if "章" in _t[:5]:
        _RH85 += ["--run-head", _t.replace(" ", "")]
_SUB85 = [("非洲农业的劳动分工", 18), ("犁、面纱和劳动者", 26), ("人口压力和农业中的性别角色", 33), ("年轻妻子们的地位", 42), ("劳动投入和妇女的地位", 48),
          ("欧洲人的责任", 54), ("从自耕农到家庭助手", 56), ("妇女的反抗", 62), ("等级制度对妇女工作和工资的影响", 69), ("出口业的廉价劳动力", 74), ("女性苦力", 77), ("农业现代化对妇女就业的影响", 78),
          ("市场贸易中的性别与种族", 85), ("市场上妇女的劳动投入和收入", 90), ("从集市到超市", 93), ("男性城镇中的女性服务", 96), ("家庭佣人", 100),
          ("妇女从工业中的撤离", 108), ("为什么雇主优先选择男性工人", 110), ("为什么妇女逃避工厂", 111),
          ("职业中的性别隔离", 119), ("文秘工作的女性化", 128), ("白领工作的吸引力", 132), ("工业技能和工资中的性别差异", 138), ("种族与性别的等级", 143), ("白领工人的地位", 148),
          ("生计生产的价值", 156), ("城市中的生计活动", 161), ("经济发展中的两个阶段", 169), ("传统和外来文化的影响", 173), ("移民和女性工作模式", 177), ("阿拉伯和拉丁美洲的模式", 180),
          ("东南亚的模式", 182), ("非洲模式", 184), ("农村的就业机会", 191), ("城市的劳动力市场", 194), ("教育作为失业的原因", 196), ("城市化的代价", 198), ("发展规划中的策略", 200),
          ("女性劳动者的生产率", 204), ("逃避竞争", 206), ("现代部门的培训", 211), ("未来的新模式？", 213)]
_FIG85 = r"^[表图]\s*\d{1,2}\s*(?:[（(]?续[）)]?|[^，。；]{0,40})$"

JOBS.update({
    "妇女在经济发展中的角色·前言": (_N85, ["--quote-block", "--pages", "7-8", "--first", "前言", "--drop", r"^前言$", "--drop", ONE]),
    "妇女在经济发展中的角色": (_N85, ["--quote-block", "--pages", "15-216", "--first", "第一部分 在农村", *at(_C85), *_RH85, "--run-head", "妇女在经济发展中的角色",
        "--drop", _FIG85, "--drop", r"^[^。，；]{1,12}\d{1,3}%(?:\d{1,3}%)*$", "--drop-at", "17|^男性和女性农业制度$", "--drop-at", "38|^一夫多妻制的经济学$", "--drop-at", "168|^妇女在城市的工作机会$", "--drop-at", "53|^欧洲人统治下妇女地位的丧失$", "--fix", r"([。！？”）])\d{1,2}$=>\1", *_subs8588(_N85, _SUB85, tol=2), "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 85, "title": "妇女在经济发展中的角色", "parts": ["妇女在经济发展中的角色·前言", "妇女在经济发展中的角色"], "author": "埃丝特·博斯拉普（Ester Boserup）"})

# ---------------------------------------------------------------- 86
_F86 = "86、风景与认同：英国民族与阶级地理"
_H86 = {63: 1353, 85: 646, 114: 1005, 162: 1691, 199: 1003, 226: 1144, 237: 1076, 277: 2127}
_ST86 = [20, 26, 30, 67, 87, 122, 125, 168, 204, 230, 238, 280, 305, 311]
_T86 = [q for h in _H86 for q in range(h + 1, min(s for s in _ST86 if s > h))]
_D86 = [h for h in _dethits8588(_F86, 20, 310, skip=set(_T86) | {88, 162}, root=_RAW8588 / _F86)]
_N86 = _noten8588(_F86, "·n", _H86, set(_T86), rebuild={p: {t for q, t in _D86 if q == p} for p, _ in _D86})
_C86 = [(26, "第一部分 再现性的风景"), (30, "一 批评视角：视景的阶级化/分类"), (67, "二 文化风景"), (87, "三 民族风景"),
        (122, "第二部分 政治性的风景"), (125, "四 进入权政治"), (168, "五 进入湖区"), (204, "六 进入/可进入性：私人财产与国家公园"),
        (230, "第三部分 民族志的风景"), (238, "七 再地化/发现/引述景色"), (280, "八 特殊视角")]

JOBS.update({
    "风景与认同·前言": (_N86, ["--quote-block", "--pages", "12-15", "--first", "前言：进入权日1999", "--run-head", "前言：进入权日1999", "--run-head", "风景与认同", "--fix", r"[①-⑳]=>", "--drop", ONE]),
    "风景与认同·导论": (_N86, ["--quote-block", "--pages", "20-25", "--first", "导论 展望/再想象风景", "--run-head", "导论展望/再想象风景", "--run-head", "风景与认同", "--drop-at", r"20|^导论$", "--drop-at", r"20|^展望/再想象风景$", "--fix", r"[①-⑳]=>", *_det8588([h for h in _D86 if 20 <= h[0] <= 25]), "--drop", ONE]),
    "风景与认同": (_N86, ["--quote-block", "--pages", "26-304", "--first", "第一部分 再现性的风景", *at([c for c in _C86 if c[0] not in (30, 168)]), "--bef", "30|^批评视角|一 批评视角：视景的阶级化/分类", "--bef", "168|^五$|五 进入湖区", "--drop-at", "168|^五$",
        "--run-head", "风景与认同", "--drop-at", r"30|^批评视角[：:]视景的阶级化/分类$", "--drop-at", r"67|^文化风景$", "--drop-at", r"87|^民族风景$", "--drop-at", r"125|^进入权政治$", "--drop-at", r"168|^进入湖区$", "--drop-at", r"238|^再地化/发现/引述景色$", "--drop-at", r"280|^特殊视角$",
        "--fix", r"[①-⑳]=>", *_det8588([h for h in _D86 if 26 <= h[0] <= 304]), "--drop", ONE]),
    "风景与认同·结论": (_N86, ["--quote-block", "--pages", "305-310", "--first", "结论 展望/再想象共同体", "--run-head", "结论展望/再想象共同体", "--run-head", "风景与认同", "--drop-at", r"305|^结论$", "--drop-at", r"305|^展望/再想象共同体$", "--fix", r"[①-⑳]=>", *_det8588([h for h in _D86 if 305 <= h[0] <= 310]), "--drop", ONE]),
})
RENWEN.append({"num": 86, "title": "风景与认同：英国民族与阶级地理", "parts": ["风景与认同·前言", "风景与认同·导论", "风景与认同", "风景与认同·结论"], "author": "温迪·J.达比（Wendy Joy Darby）"})

# ---------------------------------------------------------------- 88
_F88 = "88、大西洋的跨越：进步时代的社会政治"
_N88 = _noten8588(_F88, "·n", {}, set(), tables=set(range(19, 545)))
_C88 = [(19, "第一章 1900年的巴黎"), (45, "第二章 大西洋世界"), (91, "第三章 自由放任经济的黄昏"), (130, "第四章 自我支配的城市"), (181, "第五章 公民的抱负"), (234, "第六章 工薪族的风险"),
        (294, "第七章 战争集体主义"), (347, "第八章 农村的重建"), (398, "第九章 机器时代"), (442, "第十章 新政"), (520, "第十一章 1942年的伦敦")]
_B88 = []
for _p, _t in _C88:
    _n, _tt = _t.split(" ", 1)
    _B88 += ["--bef", f"{_p}|^{_n}$|{_t}", "--drop-at", f"{_p}|^{_n}$", "--drop-at", f"{_p}|^{_re8588.escape(_tt)}$"]
    if len(_tt) > 2:      # 题只有两字（新政）时，run-head 会把单独的“第十章”行也当页眉删掉
        _B88 += ["--run-head", _t.replace(" ", "")]

_SUB88 = [("钢铁世界", 19), ("解释社会政治", 32), ("风景", 45), ("进步政治", 65), ("自然行为和社会欲望", 91), ("讲授经济学", 114), ("都市生活的集体主义", 130), ("山上之城", 149),
          ("私有财产，公共设计", 181), ("“对工人公平的城市规划”", 204), ("工人保险", 234), ("利益领域", 261), ("1914年的欧洲", 294), ("“几乎熔化”的社会", 318), ("合作农庄", 347), ("岛屿社区", 372),
          ("美国对欧洲的入侵", 398), ("现代主义政治", 423), ("灾难时期的智慧经济", 442), ("想象中的团结", 480), ("消除贫困的计划", 520), ("例外主义的重生", 537)]

JOBS.update({
    "大西洋的跨越·中文版序言": (_N88, ["--quote-block", "--pages", "8-11", "--first", "中文版序言", "--run-head", "大西洋的跨越", "--drop", r"^中文版序言$", "--drop", ONE]),
    "大西洋的跨越·前言": (_N88, ["--quote-block", "--pages", "12-16", "--first", "前言", "--run-head", "大西洋的跨越", "--run-head", "前言", "--drop", r"^前言$", "--drop", ONE]),
    "大西洋的跨越": (_N88, ["--quote-block", "--pages", "19-544", "--first", "第一章 1900年的巴黎", *_B88,
        "--run-head", "大西洋的跨越", "--fix", r"([。！？”）])\d{1,2}$=>\1", *_subs8588(_N88, _SUB88, tol=1), "--drop", ONE]),
})
RENWEN.append({"num": 88, "title": "大西洋的跨越：进步时代的社会政治", "parts": ["大西洋的跨越·中文版序言", "大西洋的跨越·前言", "大西洋的跨越"], "author": "丹尼尔·T.罗杰斯（Daniel T. Rodgers）"})
