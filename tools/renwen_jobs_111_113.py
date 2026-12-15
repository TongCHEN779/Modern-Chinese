# 《人文与社会译丛》111、112、113 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _j111
import re as _re111
import shutil as _sh111
from pathlib import Path as _P111

_UNIT111 = _re111.compile(r"^(?:年|月|日|世纪|章|节|条|%|个|岁|次|页|号|种|位|名|人|倍|万|千|百|元|度|点|周|类|项|届|卷|篇|部|行|段|\.|．)")
_PUN111 = "，。；：？！、”’）)》」』…—·,;"


def _pages111(src):
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re111.split(r"^\[p(\d{4})\]\s*$", txt, flags=_re111.M)
    return parts[0], {int(parts[i]): parts[i + 1].split("\n") for i in range(1, len(parts), 2)}


def _nextmark111(l, pos, exp, mode):
    """在行 l 从 pos 起找下一个注释标记（编号应为 exp；方括号式允许跳过 1~2 个）。返回 (n, s, e) 或 None（只看结构，不输出文字）"""
    if mode == "br":
        for m in _re111.finditer(r"[\[［]\s*(\d{1,3})\s*[\]］]", l[pos:]):
            n = int(m.group(1))
            if exp <= n <= exp + 8:
                return n, pos + m.start(), pos + m.end()
        return None
    for m in _re111.finditer(r"(?<![\d.．A-Za-z])(\d{1,3})(?!\d)", l[pos:]):
        n = int(m.group(1))
        if n != exp:
            continue
        s, e = pos + m.start(), pos + m.end()
        pv = l[s - 1] if s > 0 else ""
        nx = l[e] if e < len(l) else ""
        if pv and not (("一" <= pv <= "鿿") or pv in _PUN111 or pv in "“‘（(《「『"):
            continue
        if nx and not (("一" <= nx <= "鿿") or nx in _PUN111 or nx in "“‘（(《「『" or nx == " "):
            continue
        if _UNIT111.match(l[e:e + 3]) and nx != "":
            continue
        if not pv and len(l.strip()) == len(m.group(0)):
            continue
        return n, s, e
    return None


def _track111(pg, plist, mode, exp):
    found = []
    for p in plist:
        for li, l in enumerate(pg.get(p, [])):
            pos = 0
            while True:
                hit = _nextmark111(l, pos, exp, mode)
                if not hit:
                    break
                n, s, e = hit
                found.append((n, p, li, s, e))
                exp = n + 1
                pos = e
    return found, exp


def _apply111(pg, found, off):
    by = {}
    for n, p, li, s, e in found:
        by.setdefault((p, li), []).append((s, e, n))
    for (p, li), lst in by.items():
        l = pg[p][li]
        for s, e, n in sorted(lst, reverse=True):
            l = l[:s] + f"〔{n - off}〕" + l[e:]
        pg[p][li] = l


def _parse_notes111(lines, exp=1):
    """页末/尾注行：行首的数字（可带 [ ] ）为编号，须依次为 exp、exp+1…（容忍跳 1~2 号、多出一个 OCR 杂数字）。返回 {n: 文}、末号、跳号数"""
    notes, last, gaps = {}, None, 0
    for l in lines:
        l = l.strip()
        if not l:
            continue
        m = _re111.match(r"^[\[\(［]?\s*(\d+)\s*[\]\)］]?\s*[.．]?\s*", l)
        take = None
        if m:
            run = m.group(1)
            if int(run) == exp:
                take = (exp, m.end())
            elif int(run) in (exp + 1, exp + 2, exp + 3):
                take = (int(run), m.end())
            elif run.startswith(str(exp)) and len(run) == len(str(exp)) + 1:
                take = (exp, m.start(1) + len(str(exp)) + 1)
        if take:
            n, e = take
            gaps += n - exp
            notes[n] = l[e:]
            last, exp = n, n + 1
        elif last is not None and not _re111.fullmatch(r"[\d\s]*", l):
            sep = " " if _re111.match(r"[A-Za-z0-9]", l[0]) and notes[last] and _re111.match(r"[A-Za-z0-9,.]", notes[last][-1]) else ""
            notes[last] += sep + l
    return notes, last, gaps


def _copy111(folder, order, scale):
    """order: [(新页码, 行, 取版面的旧页码)]；写副本 <文件夹>·n（full.txt + 放大了坐标的 json）。返回副本名"""
    src, dst = _P111(ROOT + folder), _P111(ROOT + folder + "·n")
    stamp = max((src / "full.txt").stat().st_mtime, _P111(__file__).with_name("renwen_jobs_111_113.py").stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + "·n"
    if dst.exists():
        _sh111.rmtree(dst)
    (dst / "json").mkdir(parents=True, exist_ok=True)
    head, _ = _pages111(src)
    out = [head]
    for nn, lines, q in order:
        out.append(f"[p{nn:04d}]\n" + "\n".join(lines) + "\n")
        f = src / "json" / f"p{q:04d}.json"
        if f.exists():
            j = _j111.load(open(f, encoding="utf8"))
            tw, ymax = scale
            kx = tw / j["W"]
            ky = min(kx, ymax / j["H"])
            j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
            j["W"], j["H"] = tw, round(j["H"] * ky)
            j["page"] = nn
            _j111.dump(j, open(dst / "json" / f"p{nn:04d}.json", "w", encoding="utf8"), ensure_ascii=False)
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + "·n"


_ST111 = {}


def _assemble111(folder, pg, chap_pages, chap_notes, removed, scale):
    """chap_pages: [(起页, 止页)]；chap_notes: {章序: [行…]}，每章尾注挪到该章末页之后成一页。返回 (副本名, 旧页→新页, 旧章末页→含注释的新末页)"""
    allp = sorted(q for q in pg if q not in removed)
    ends = {}
    for i, (a, b) in enumerate(chap_pages):      # 章末页若是空白页（full.txt 里没有这一页），注释页接在该章最后一个有字的页之后
        qs = [q for q in allp if a <= q <= b]
        if qs:
            ends[qs[-1]] = i
    order, new, END, n = [], {}, {}, 0
    for q in allp:
        n += 1
        new[q] = n
        order.append((n, pg[q], q))
        END[q] = n
        if q in ends and chap_notes.get(ends[q]):
            n += 1
            order.append((n, chap_notes[ends[q]], q))
            END[q] = n
    name = _copy111(folder, order, scale)
    import bisect
    def M(q):      # 旧页 → 新页（该页若是空白页，取其后第一个有字的页）
        i = bisect.bisect_left(allp, q)
        return new[allp[min(i, len(allp) - 1)]]
    def E(q):      # 旧页 → 该页（或其前最后一个有字的页）连同其后注释页的新页码
        i = bisect.bisect_right(allp, q) - 1
        return END[allp[max(i, 0)]]
    return name, M, E


def _book113():
    folder = "113、柏拉图的伦理学"
    src = _P111(ROOT + folder)
    ident = lambda q: q
    if not (src / "full.txt").exists():
        return folder, ident, ident
    head, pg = _pages111(src)
    starts = [27, 52, 76, 115, 139, 162, 193, 223, 251, 291, 328, 350, 388, 422, 457, 487, 517, 544, 576, 612]
    chaps = [(a, (starts[i + 1] - 1) if i + 1 < len(starts) else 635) for i, a in enumerate(starts)]
    # 尾注：660—709，全书连续编号 1…
    nl = [l for q in range(661, 710) for l in pg.get(q, []) if l.strip() and l.strip() != "注释"]
    nl = [l for l in pg.get(660, []) if l.strip() and l.strip() != "注释"] + nl
    notes, last, gaps = _parse_notes111(nl)
    found = _lis111(pg, [q for a, b in chaps for q in range(a, b + 1)], "br", max(notes))
    chap_notes, prev_last, st = {}, 0, []
    for ci, (a, b) in enumerate(chaps):
        fs = [f for f in found if a <= f[1] <= b]
        if not fs:
            st.append((ci + 1, 0, 0))
            continue
        lo, hi = prev_last + 1, max(f[0] for f in fs)
        if ci + 1 == len(chaps):
            hi = max(hi, max(notes) if notes else hi)
        off = lo - 1
        _apply111(pg, fs, off)
        chap_notes[ci] = [f"〔{k - off}〕{notes.get(k, '')}" for k in range(lo, hi + 1)]
        st.append((ci + 1, len(fs), hi - lo + 1))
        prev_last = hi
    # 小节题 “N.题名”：N 依次为 1、2、…（容忍漏一个）；3 位数的小节号 kawabata_stage 的 --sub 会把它拆成“10 4.”，所以逐条用 --sub-at 给出干净标题
    global _SUBS113
    subs, e = [], 1
    starts_ = {a for a, b in chaps}
    for ci, (a, b) in enumerate(chaps):
        for q in range(a, b + 1):
            for li, l in enumerate(pg.get(q, [])):
                t = l.strip()
                m = _re111.match(r"^(\d[\d ]{0,3}?)\s*[.．]\s*(\S[^。；〔〕]{0,36})$", t)
                if not m or len(t) > 44:
                    continue
                n = int(m.group(1).replace(" ", ""))
                if n not in (e, e + 1):
                    continue
                title = m.group(2).strip()
                if q in starts_ and li < 4 and len(t) <= 8:
                    t = f"{n}.  {title}"
                    pg[q][li] = t
                subs.append((q, t, f"{n}. {title}"))
                e = n + 1
    _SUBS113 = subs
    _ST111["113"] = {"notes": len(notes), "lastnote": last, "gaps": gaps, "markers": len(found), "subs": len(subs), "lastsub": e - 1, "chap(章, 标记, 注)": st}
    name, M, E = _assemble111(folder, pg, chaps, chap_notes, set(range(660, 710)), (1764, 1950))
    return name, M, E


_CN111 = "零一二三四五六七八九十"


def _cnum111(s):
    s = s.strip()
    if len(s) == 1:
        return _CN111.index(s)
    if s[0] == "十":
        return 10 + (_CN111.index(s[1]) if len(s) > 1 else 0)
    return _CN111.index(s[0]) * 10 + (_CN111.index(s[2]) if len(s) > 2 else 0)


def _book112():
    folder = "112、论人权"
    src = _P111(ROOT + folder)
    ident = lambda q: q
    if not (src / "full.txt").exists():
        return folder, ident, ident
    head, pg = _pages111(src)
    cp = [(15, 22), (23, 24), (25, 48), (49, 82), (83, 113), (114, 129), (130, 147), (148, 170), (171, 190), (191, 192), (193, 204), (205, 224), (225, 238), (239, 240), (241, 266), (267, 283), (284, 304), (305, 320), (321, 347)]
    chidx = {c: i for i, c in enumerate([2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19], start=1)}   # 章号 → cp 下标（跳过 部/导论）
    chidx = {1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 7, 7: 8, 8: 10, 9: 11, 10: 12, 11: 14, 12: 15, 13: 16, 14: 17, 15: 18}
    # 注释：348—407，按章分块（章题行，或编号从大回到 1）
    blocks, cur = {}, 0
    state = {"ch": 0, "e": 1}
    for q in range(348, 408):
        for l in pg.get(q, []):
            t = l.strip()
            if not t or t == "注释":
                continue
            mh = _re111.match(r"^第([一二三四五六七八九十]{1,3})章", t)
            if mh and len(t) <= 34:
                state["ch"], state["e"] = _cnum111(mh.group(1)), 1
                blocks.setdefault(state["ch"], [])
                continue
            if state["ch"] == 0:
                continue
            mm = _re111.match(r"^[\[\(［]?\s*(\d+)\s*[\]\)］]?\s*[.．]", t)
            if mm and int(mm.group(1)) == 1 and state["e"] > 3 and state["ch"] < 15 and (state["ch"] + 1) not in blocks:
                state["ch"] += 1
                blocks.setdefault(state["ch"], [])
                state["e"] = 1
            blocks[state["ch"]].append(t)
            if mm:
                state["e"] = max(state["e"], int(mm.group(1)) + 1) if int(mm.group(1)) <= state["e"] + 2 else state["e"]
    pg[321] = [_re111.sub(r"^15\.1\s*三代权利$", "15.1  三代权利", l) for l in pg[321]]      # 章起页的 --at 会吞掉页首 ≤8 字的短行，这一行（15.1 三代权利）是小节题，加宽一点留下
    chap_notes, st = {}, []
    for c, i in chidx.items():
        notes, last, gaps = _parse_notes111(blocks.get(c, []))
        a, b = cp[i]
        found = _lis111(pg, range(a, b + 1), "bare", max(notes) if notes else 0)
        _apply111(pg, found, 0)
        if notes:
            chap_notes[i] = [f"〔{k}〕{notes.get(k, '')}" for k in range(1, max(notes) + 1)]
        st.append((c, len(found), len(notes), last, gaps))
    _ST111["112"] = {"chap(章, 标记, 注, 末号, 跳号)": st}
    name, M, E = _assemble111(folder, pg, cp, chap_notes, set(range(348, 408)), (1764, 1950))
    return name, M, E


def _cands111(l, mode):
    """行里所有可能是注释标记的数字（结构判断，不看词义）：(值, s, e)"""
    out = []
    if mode == "br":
        for m in _re111.finditer(r"[\[［]\s*(\d{1,3})\s*[\]］]", l):
            out.append((int(m.group(1)), m.start(), m.end()))
        return out
    for m in _re111.finditer(r"(?<![\d.．A-Za-z])(\d{1,3})(?!\d)", l):
        s, e = m.start(), m.end()
        pv = l[s - 1] if s > 0 else ""
        nx = l[e] if e < len(l) else ""
        if pv and not (("一" <= pv <= "鿿") or pv in _PUN111 or pv in "“‘（(《「『"):
            continue
        if nx and not (("一" <= nx <= "鿿") or nx in _PUN111 or nx in "“‘（(《「『" or nx == " "):
            continue
        if nx and _UNIT111.match(l[e:e + 3]):
            continue
        if not pv and len(l.strip()) == len(m.group(0)):
            continue
        out.append((int(m.group(0)), s, e))
    return out


def _lis111(pg, plist, mode, N):
    import bisect
    cand = []
    for p in plist:
        for li, l in enumerate(pg.get(p, [])):
            for n, s, e in _cands111(l, mode):
                if 1 <= n <= N:
                    cand.append((n, p, li, s, e))
    tails, idx, prev = [], [], [-1] * len(cand)
    for i, c in enumerate(cand):
        k = bisect.bisect_left(tails, c[0])
        if k == len(tails):
            tails.append(c[0]); idx.append(i)
        else:
            tails[k] = c[0]; idx[k] = i
        prev[i] = idx[k - 1] if k > 0 else -1
    seq, i = [], idx[-1] if idx else -1
    while i >= 0:
        seq.append(cand[i]); i = prev[i]
    return seq[::-1]


def _zone111(src, p):
    """版面里页末脚注区的首个框文字（行距明显比正文密、前面有较大空档、首字是数字）；没有脚注返回 None"""
    f = src / "json" / f"p{p:04d}.json"
    if not f.exists():
        return None
    j = _j111.load(open(f, encoding="utf8"))
    rows = sorted(((b[1], t.strip()) for t, b in zip(j["texts"], j["boxes"]) if t.strip() and not (b[1] > 0.85 * j["H"] and len(t.strip()) <= 4)), key=lambda z: z[0])
    if len(rows) < 6:
        return None
    d = [rows[i][0] - rows[i - 1][0] for i in range(1, len(rows))]
    top = sorted(d[:max(3, int(len(d) * 0.7))])
    med = top[len(top) // 2]
    s = None
    for i in range(len(rows) - 1, 0, -1):
        if d[i - 1] >= 1.2 * med:
            s = i
            break
        if d[i - 1] > 0.9 * med:
            return None
    if s is None or not _re111.match(r"^\d", rows[s][1]):
        return None
    return rows[s][1]


def _foot111(pg, plist, src):
    """页末脚注：按版面找出脚注区首行，其后各行（编号 1、2、3… 章内连续）摘出；返回 {n: 文}、末号、跳号数、摘出的页数"""
    notes, exp, gaps, npg = {}, 1, 0, 0
    for p in plist:
        lines = pg.get(p, [])
        z = _zone111(src, p)
        if not z:
            continue
        first = next((i for i in range(max(1, len(lines) - 8), len(lines)) if (lambda m: m and int(m.group(1)) in (exp, exp + 1, exp + 2, exp + 3))(_re111.match(r"^\s*(\d{1,3})(?=\D)", lines[i]))), None)
        if first is None:
            continue
        body, blk = lines[:first], lines[first:]
        ns, last, g = _parse_notes111(blk, exp)
        if not ns:
            continue
        notes.update(ns)
        gaps += g
        exp = last + 1
        npg += 1
        pg[p] = body
    return notes, exp - 1, gaps, npg


def _book111():
    folder = "111、希腊民主的问题"
    src = _P111(ROOT + folder)
    ident = lambda q: q
    if not (src / "full.txt").exists():
        return folder, ident, ident
    head, pg = _pages111(src)
    cp = [(12, 22), (23, 39), (40, 92), (93, 149), (150, 198), (199, 205)]
    chap_notes, st = {}, []
    for i, (a, b) in enumerate(cp):
        if i == 0:
            continue
        notes, last, gaps, npg = _foot111(pg, range(a, b + 1), src)
        found = _lis111(pg, range(a, b + 1), "bare", max(notes) if notes else 0)
        _apply111(pg, found, 0)
        if notes:
            chap_notes[i] = [f"〔{k}〕{notes.get(k, '')}" for k in range(1, max(notes) + 1)]
        st.append((i, len(found), len(notes), last, gaps, npg))
    _ST111["111"] = {"chap(段, 标记, 注, 末号, 跳号, 有注页)": st}
    name, M, E = _assemble111(folder, pg, cp, chap_notes, set(), (1764, 1950))
    return name, M, E


# ---------------------------------------------------------------- 111 希腊民主的问题
_T111 = ['雅典民主政体的诞生', '一种直接的民主政体', '这种民主政体特有的问题', '政治生活的环境', '选举还是抽签？', '公共职业的津贴', '一、弊端的暴露', '无知和无能', '平民聚集的危险', '雅典历史上的平民的激情', '从一个极端到另一个极端：雄心与惰性', '恭维者大行其道', '二、提出的纠正措施', '改革之路', '两种平等的原则', '温和的政制', '何处找到“最佳人选”？', '柏拉图：“真正的政治技艺”', '《理想国》中的哲学家', '《政治家篇》中的“国王的技艺”', '亚里士多德与人民的能力', '雅典的奇异经历的意义', '军队的无纪律', '一、公元前5世纪的危机', '最早的警报', '新人与新举止', '战争，失序的根源', '诡辩派与蔑视法律', '民主与无政府状态', '民主的无政府状态与人民', '二、公元前4世纪的失序', '吕西亚斯的证词', '德摩斯梯尼，被藐视的法律', '诉讼与程序', '法律与政令', '三、失序与哲学家', '柏拉图的严厉', '柏拉图反对政治的无政府状态', '柏拉图反对道德的无政府状态', '柏拉图与价值标准危机', '伊索克拉底与道德秩序', '亚里士多德与政治纠正措施', '从无政府状态到僭主政体', '统一的问题', '一、公元前5世纪的经历', '悲剧中的见证', '埃斯库罗斯与城邦的统一', '欧里庇得斯与民众暴政', '欧里庇得斯与分裂的城邦', '修昔底德与分裂的城邦', '不安定与不确定', '怀念一个统一的城邦', '来自雅典以外的观念', '观念传播到雅典', '观念在前404年获胜', '二、移入学说', '改革者', '柏拉图，不惜任何代价的统一', '柏拉图寻求一种和谐一致', '亚里士多德与混合技艺', '统一与多样性', '共同利益', '好政体', '中间阶层', '平衡的政治']
_R111 = "^(?:" + "|".join(_re111.escape(x).replace("“", "[“\"]").replace("”", "[”\"]") for x in _T111) + ")$"
_RH111 = ["--run-head", "希腊民主的问题", "--run-head", "第一章民众的盲目", "--run-head", "第二章民主的无政府状态", "--run-head", "第三章政党与国家", "--run-head", "引言雅典民主政体", "--run-head", "结束语民主与教育"]
_F111, _M111, _E111 = _book111()

# ---------------------------------------------------------------- 112 论人权
_F112, _M112, _E112 = _book112()
_C112 = [(25, "第一章 人权：不完备的思想"), (49, "第二章 说明人权的首要步骤"), (83, "第三章 当人权发生冲突时"), (114, "第四章 谁的权利？"), (130, "第五章 我的权利，但谁的责任？"),
         (148, "第六章 人权的形而上学"), (171, "第七章 人权的相对性和民族中心主义"), (193, "第八章 自主性"), (205, "第九章 自由"), (225, "第十章 福利"),
         (241, "第十一章 人权：在哲学和国际法领域中的差异"), (267, "第十二章 生存权，死亡权"), (284, "第十三章 隐私权"), (305, "第十四章 人权要求民主吗？"), (321, "第十五章 群体权利")]
_P112 = [(23, "第一部分 对人权的一种论述"), (191, "第二部分 最高层次的人权"), (239, "第三部分 应用")]
_AT112 = sorted(_C112 + _P112)
_W112 = [(38, "1.4说明权利的不同进路：", "实质性的说明和结构性的说明", "1.4 说明权利的不同进路：实质性的说明和结构性的说明"),
         (203, "8.5 自主性与自由意志：", "如若我们不是自主的，那又如何？", "8.5 自主性与自由意志：如若我们不是自主的，那又如何？"),
         (259, "11.6当前的法律清单：", "经济的、社会的和文化的权利", "11.6 当前的法律清单：经济的、社会的和文化的权利"),
         (333, "15.4对群体权利的另一个论证：", "以正义为基础的论证", "15.4 对群体权利的另一个论证：以正义为基础的论证")]

# ---------------------------------------------------------------- 113 柏拉图的伦理学
_SUBS113 = []
_F113, _M113, _E113 = _book113()
_C113 = [(27, "第一章 柏拉图、苏格拉底与对话"), (52, "第二章 苏格拉底的方法"), (76, "第三章 苏格拉底关于美德的论证"), (115, "第四章 苏格拉底：从幸福到美德"), (139, "第五章 苏格拉底的困难"),
         (162, "第六章 《普罗塔戈拉》"), (193, "第七章 《高尔吉亚》的论证"), (223, "第八章 《高尔吉亚》的含义"), (251, "第九章 苏格拉底方法与苏格拉底伦理学：《美诺》"), (291, "第十章 理念论"),
         (328, "第十一章 《理想国》第一卷"), (350, "第十二章 《理想国》第二卷：反对正义"), (388, "第十三章 《理想国》第四卷：灵魂的划分"), (422, "第十四章 《理想国》第四卷：各种美德"),
         (457, "第十五章 《理想国》第四卷：正义与幸福"), (487, "第十六章 《理想国》第五至七卷"), (517, "第十七章 《理想国》第八至九卷：论正义"), (544, "第十八章 柏拉图式的爱"),
         (576, "第十九章 快乐、理智与善"), (612, "第二十章 理性与美德")]

JOBS.update({
    "希腊民主的问题·前言": (_F111, ["--quote-block", "--pages", f"{_M111(12)}-{_M111(18)}", "--first", "前言", *at([(_M111(15), "2006年版序言")]), *_RH111, "--drop", r"^前言$", "--drop", ONE]),
    "希腊民主的问题": (_F111, ["--quote-block", "--pages", f"{_M111(23)}-{_E111(205)}", "--first", "引言：雅典民主政体",
                         *at([(_M111(40), "第一章 民众的盲目"), (_M111(93), "第二章 民主的无政府状态"), (_M111(150), "第三章 政党与国家"), (_M111(199), "结束语：民主与教育")]),
                         "--sub", _R111, *_RH111,
                         "--sub-at", rf"{_M111(79)}|^柏拉图[：:]“真正的政治技艺”[。.]?$|柏拉图：“真正的政治技艺”", "--sub-at", rf"{_M111(167)}|^\d{{0,3}}来自雅典以外的观念$|来自雅典以外的观念", "--endnotes", "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:.．]", "--drop", ONE]),
    "论人权·致谢": (_F112, ["--quote-block", "--pages", f"{_M112(7)}-{_M112(8)}", "--first", "致谢", "--drop", r"^致谢$", "--drop", ONE]),
    "论人权": (_F112, ["--quote-block", "--pages", f"{_M112(15)}-{_E112(347)}", "--first", "导论",
                    *at([(_M112(p), t) for p, t in _AT112]),
                    *[x for p, t in _C112 for x in ("--drop-at", rf"{_M112(p)}|^{_re111.escape(t.split(' ', 1)[1])}$")],
                    "--sub", r"^\d{1,2}\s*[.．]\s*\d{1,2}\s*[^。；]{2,44}(?<![：:])$",
                    *[x for q, a_, b_, c_ in _W112 for x in ("--sub-at", rf"{_M112(q)}|^{_re111.escape(a_)}$|{a_.replace('15.1', '15.1 ')} {b_}".replace("  ", " ") if False else f"{_M112(q)}|^{_re111.escape(a_)}$|{c_}", "--drop-at", rf"{_M112(q)}|^{_re111.escape(b_)}$")],
                    "--tfix", "15.1  三代权利=>15.1 三代权利",
                    *[x for p, t in _C112 for x in ("--run-head", t.replace(" ", ""))],
                    "--endnotes", "--drop", r"^导论$", "--drop", r"^[一二三四五六七八九十]{1,3}$", "--drop", ONE]),
    "柏拉图的伦理学·序言": (_F113, ["--quote-block", "--pages", f"{_M113(19)}-{_M113(24)}", "--first", "序言", "--drop", r"^序言$", "--drop", ONE]),
    "柏拉图的伦理学": (_F113, ["--quote-block", "--pages", f"{_M113(27)}-{_E113(635)}", "--first", _C113[0][1],
                         *at([(_M113(p), t) for p, t in _C113]),
                         *[x for p, t in _C113 for x in ("--drop-at", rf"{_M113(p)}|^第[一二三四五六七八九十]{{1,3}}章.{{0,40}}$")],
                         *[x for q, t, ti in _SUBS113 for x in ("--sub-at", f"{_M113(q)}|^{_re111.escape(t)}$|{ti}")],
                         *[x for p, t in _C113 for x in ("--run-head", t.replace(" ", "").replace("、", ""))],
                         "--endnotes", "--drop", ONE]),
})
RENWEN.append({"num": 111, "title": "希腊民主的问题", "parts": ["希腊民主的问题·前言", "希腊民主的问题"], "author": "雅克琳娜·德·罗米伊（Jacqueline de Romilly）"})
RENWEN.append({"num": 112, "title": "论人权", "parts": ["论人权·致谢", "论人权"], "author": "詹姆斯·格里芬（James Griffin）"})
RENWEN.append({"num": 113, "title": "柏拉图的伦理学", "parts": ["柏拉图的伦理学·序言", "柏拉图的伦理学"], "author": "特伦斯·埃尔文（Terence Irwin）"})
