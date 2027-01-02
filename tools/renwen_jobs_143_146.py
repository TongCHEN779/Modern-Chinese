# 《人文与社会译丛》143、144、145、146 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json143
import re as _re143
import shutil as _shutil143
from pathlib import Path as _P143


def _scaled143(folder, target=1764, ymax=2000, suffix="·x"):
    """扫描图偏小（宽 1070~1400）：生成一份放大了 x 坐标的版面副本（<文件夹>·x），任务改读副本；
    kawabata_stage 的引文块阈值按约 1764 宽、y<2000 定。原始数据不动。"""
    src, dst = _P143(ROOT + folder), _P143(ROOT + folder + suffix)
    if not (src / "json").exists():
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < (src / "full.txt").stat().st_mtime:
        _shutil143.copyfile(src / "full.txt", dst / "full.txt")
    for f in (src / "json").iterdir():
        g = dst / "json" / f.name
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime:
            continue
        j = _json143.load(open(f, encoding="utf8"))
        kx = target / j["W"]
        ky = min(kx, ymax / j["H"])
        j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * ky)
        _json143.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + suffix


def _boxes143(folder, page):
    """该页版面框 [(文字, 框)] 自上而下；只在本机读 json，不输出"""
    try:
        j = _json143.load(open(f"{ROOT}{folder}/json/p{page:04d}.json", encoding="utf8"))
    except OSError:
        return []
    return sorted(((t.strip(), b) for t, b in zip(j["texts"], j["boxes"]) if t.strip()), key=lambda z: z[1][1])


def _clean143(t):
    return t.replace(",", "，").replace(":", "：")


def _tit143(folder, page, k, prefix="", ymin=250):
    """第 k 个（自上而下，y>ymin）版面框的文字作标题（版面上的大字标题，OCR 文字不经 Claude）"""
    bs = [t for t, b in _boxes143(folder, page) if b[1] > ymin]
    return prefix + _clean143(bs[k]) if len(bs) > k else prefix + "?"


def _dropt143(folder, page, k, skip=1, ymin=250):
    """章题页：丢掉第 skip.. skip+k-1 个版面框（章题在 OCR 里排成几行）；返回 --drop-at 参数"""
    bs = [t for t, b in _boxes143(folder, page) if b[1] > ymin][skip:skip + k]
    out = []
    for t in bs:
        out += ["--drop-at", f"{page}|^{_re143.escape(t)}$"]
    return out


# ---------------- 143 媒体、国家与民族 ----------------
_N143 = "143、媒体、国家与民族"
_F143 = _scaled143(_N143)
_C143 = [(33, "第一章 对暴力的理解"), (49, "第二章 “恐怖主义”、媒体、自由民主国家：对主流观念的批判"), (65, "第三章 处理人质事件时的媒体政治：以伊朗大使馆人质事件为例"),
         (116, "第四章 论反暴乱思想的形式和范围"), (147, "第五章 从文化角度看共产主义"), (170, "第六章 政治口号的出现与消亡：以“欧洲共产主义”为例"),
         (208, "第七章 论民族认同（一）：文化政治和媒介学家"), (224, "第八章 论民族认同（二）：社会学理论中的集体认同"), (252, "第九章 无解的困局：欧洲变局中的集体认同")]
_TOP143 = [(25, "第一部分 " + _tit143(_N143, 25, 1)), (107, "第二部分 " + _tit143(_N143, 107, 1)), (203, "第三部分 " + _tit143(_N143, 203, 1))]
_X143 = []
for _p, _k in [(25, 2), (27, 1), (107, 2), (203, 2)]:
    _X143 += _dropt143(_N143, _p, _k, skip=0)
_X143 += _dropt143(_N143, 33, 1) + _dropt143(_N143, 49, 2) + _dropt143(_N143, 65, 2) + _dropt143(_N143, 116, 1) + _dropt143(_N143, 147, 1) + _dropt143(_N143, 170, 2) \
    + _dropt143(_N143, 208, 2) + _dropt143(_N143, 224, 2) + _dropt143(_N143, 252, 2)
JOBS.update({
    "媒体、国家与民族·前言": (_F143, ["--quote-block", "--pages", "8-12", "--first", "前言", *at([(11, "致谢")]), "--drop", r"^(前\s*言|致\s*谢)$", "--drop", ONE]),
    "媒体、国家与民族": (_F143, ["--quote-block", "--pages", "25-272", "--first", _TOP143[0][1], *at(sorted(_TOP143 + _C143)), *_X143,
                          "--run-head", "第一部分导读", "--run-head", "第二部分导读", "--run-head", "第三部分导读", "--drop-at", r"147|^与菲利普·埃利奥特合著$",
                          *[a_ for _, t_ in _C143 for a_ in ("--run-head", t_)],
                          "--mid-sub", "--mid-rel", "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:.．]", "--drop", ONE]),
})
RENWEN.append({"num": 143, "title": "媒体、国家与民族", "parts": ["媒体、国家与民族·前言", "媒体、国家与民族"], "author": "菲利普·施莱辛格（Philip Schlesinger）"})


def _endnotes143(folder, NA, NB, chaps, heads=(), skip=(), scale=True):
    """全书后置尾注（[n] 全书连续编号，注释集中在 NA-NB 页）：按各章正文里 [n] 标记首次出现的位置把注释分配给各章，
    每章编号重新从 1 起（正文标记与注释同步改），并把该章的注释行挪到该章最后一页之后，另存成副本 <文件夹>·n
    （页码重新编号、版面坐标按 _scaled135 放大），这样 --endnotes 才能按章对上。chaps: [(章名, 起页, 止页)]（止页含）；
    heads: 注释页里要丢的页眉/标题行（整行相等）；skip: 要跳过不收的页。返回 (副本文件夹名, 旧页码→新页码函数)。
    副本只在 mingzhu/src 下，不动原始 OCR 数据；src 尚未生成时原样返回。"""
    src, dst = _P143(ROOT + folder), _P143(ROOT + folder + "·n")
    ident = lambda q: q
    if not (src / "full.txt").exists() or not (src / "json").exists():
        return folder, ident
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re143.split(r"^\[p(\d{4})\]\s*$", txt, flags=_re143.M)
    pg = {int(parts[i]): parts[i + 1].split("\n") for i in range(1, len(parts), 2)}
    mk = _re143.compile(r"^\s*[\[\(［]\s*(\d{1,3})\s*[\]\)］]")
    anyk = _re143.compile(r"\[\s*(\d{1,3})\s*\]")
    # 1. 注释：按 1,2,3… 连续编号切条；OCR 并行的相邻两条在行中遇到下一个编号时切开
    notes, exp, last_n = {}, 1, 0
    for q in range(NA, NB + 1):
        if q in skip:
            continue
        for l in pg.get(q, []):
            t = l.strip()
            if len(t) <= 1 or t in heads or _re143.fullmatch(r"[\d\s]*", t):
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
                m2 = _re143.search(r"[\[\(［]\s*%d\s*[\]\)］]" % exp, notes[last_n][-1][1][1:])
                if not m2:
                    break
                last = notes[last_n][-1]
                cut = m2.start() + 1
                notes[last_n][-1] = (last[0], last[1][:cut])
                notes[exp] = [(last[0], last[1][cut:])]
                last_n = exp
                exp += 1
    nmax = exp - 1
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
    # 每章实有的注（丢了编号的注并进了前一条）：按序重编成 1..k；正文里对不上的标记去掉
    comp = {ci: {n: k + 1 for k, n in enumerate(x for x in r if x in notes)} for ci, r in rng.items()}
    lo = {ci: r[0] for ci, r in rng.items()}
    hi = {ci: r[-1] for ci, r in rng.items()}
    def renum_body(ci, l):
        if ci not in lo:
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
        if q in after and after[q] in rng:
            c = after[q]
            bypage = {}
            for n in rng[c]:
                for qq, l in notes.get(n, []):
                    l2 = _re143.sub(r"^(\s*[\[\(［]\s*)%d(\s*[\]\)］])" % n, lambda m: "%s%d%s" % (m.group(1), comp[c][n], m.group(2)), l, count=1) if mk.match(l) else l
                    bypage.setdefault(qq, []).append(l2)
            for qq in sorted(bypage):
                n_ += 1
                order.append((n_, qq, bypage[qq]))
    stamp = max((src / "full.txt").stat().st_mtime, _P143(__file__ if '__file__' in globals() else ROOT).with_name("renwen_jobs_135_139.py").stat().st_mtime)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < stamp:
        if dst.exists():
            _shutil143.rmtree(dst)
        (dst / "json").mkdir(parents=True)
        out = [parts[0]]
        for nn, q, lines in order:
            if lines is not None:
                out.append(f"[p{nn:04d}]\n" + "\n".join(lines) + ("\n" if not lines or lines[-1] != "" else ""))
            f = src / "json" / f"p{q:04d}.json"
            if f.exists():
                j = _json143.load(open(f, encoding="utf8"))
                if scale:
                    kx = 1764 / j["W"]
                    ky = min(kx, 1950 / j["H"])
                    j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
                    j["W"], j["H"] = 1764, round(j["H"] * ky)
                j["page"] = nn
                _json143.dump(j, open(dst / "json" / f"p{nn:04d}.json", "w", encoding="utf8"), ensure_ascii=False)
        (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + "·n", (lambda q: new.get(q, q))


# ---------------- 145 废墟上的未来 ----------------
_N145 = "145、废墟上的未来"
_CH145 = [("前言", 11, 20), ("一", 21, 51), ("二", 52, 85), ("三", 86, 119), ("四", 120, 147), ("五", 148, 174), ("六", 175, 204), ("七", 205, 238), ("八", 239, 267)]
_F145, _M145 = _endnotes143(_N145, 303, 395, _CH145, heads=("注释", "前言", "第一章", "第二章", "第三章", "第四章", "第五章", "第六章", "第七章", "第八章"))
_T145 = [(21, "第一章 乌托邦"), (52, "第二章 国际主义"), (86, "第三章 技术统治"), (120, "第四章 遗迹保护"), (148, "第五章 进入《世界遗产名录》"), (175, "第六章 冲突"), (205, "第七章 危险"), (239, "第八章 反乌托邦")]
JOBS.update({
    "废墟上的未来·前言": (_F145, ["--quote-block", "--pages", f"{_M145(7)}-{_M145(21) - 1}", "--first", "致谢", *at([(_M145(11), "前言")]),
                          "--run-head", "废墟上的未来", "--endnotes", "--drop", r"^(致\s*谢|前\s*言)$", "--drop", ONE]),
    "废墟上的未来": (_F145, ["--quote-block", "--pages", f"{_M145(21)}-{_M145(268) - 1}", "--first", "第一章 乌托邦", *at([(_M145(q), t) for q, t in _T145]),
                      "--drop-at", f"{_M145(148)}|^进入《世界遗产名录》$", "--run-head", "废墟上的未来", *[a_ for _, t_ in _T145 for a_ in ("--run-head", t_)],
                      "--endnotes", "--mid-sub", "--mid-rel", "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:.．]", "--drop", ONE]),
})
RENWEN.append({"num": 145, "title": "废墟上的未来", "parts": ["废墟上的未来·前言", "废墟上的未来"], "author": "林恩·梅斯克尔（Lynn Meskell）"})


_CIRC143 = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _prepfn143(folder, lo, hi, suffix="n"):
    """页脚注的号码是普通数字（脚注首行以“18 ”“18Smith”起首，正文里的上标号 OCR 基本丢了）：
    按版面（页下半、首行缩进、号码依次递增）找出脚注首行，把行首数字改成①②…，正文里找得到的标记（标点后粘着的同号数字）一并改成①②…，
    供 --circled-notes 抽出；生成 <文件夹>·x<suffix> 副本（json 是指向 ·x 的符号链接，原始数据不动）。只在本机处理，不输出正文。"""
    import os
    import statistics
    src, dst = _P143(ROOT + folder), _P143(ROOT + folder + suffix)
    if not (src / "json").exists() or not (src / "full.txt").exists():
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    for f in (src / "json").iterdir():
        g = dst / "json" / f.name
        if not (g.exists() or g.is_symlink()):
            os.symlink(os.path.realpath(f), g)
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re143.split(r"^(\[p\d{4}\])\s*$", txt, flags=_re143.M)
    out = [parts[0]]
    FN = _re143.compile(r"^(\d{1,3})\s*(?=[A-Za-z\u4e00-\u9fff\(（“\[])")
    for i in range(1, len(parts), 2):
        out.append(parts[i])
        pgn = int(parts[i][2:6])
        lines = parts[i + 1].split("\n")
        if lo <= pgn <= hi:
            try:
                j = _json143.load(open(src / "json" / f"p{pgn:04d}.json", encoding="utf8"))
                H, B, T = j["H"], j["boxes"], j["texts"]
                xs = sorted(b[0] for b in B)
                L = statistics.median(xs[:max(3, len(xs) // 3)])
                starts = []
                for t, b in zip(T, B):
                    t = t.strip()
                    m = FN.match(t)
                    if m and b[1] > 0.45 * H and len(t) > 5 and b[0] - L > 25 and not _re143.match(r"^\d{1,3}\s*(年|月|日|%|世纪)", t):
                        starts.append((t, int(m.group(1))))
                ok = []      # 号码须从某数起依次递增 1
                for t, n in starts:
                    if not ok or n == ok[-1][1] + 1:
                        ok.append((t, n))
                if ok and len(ok) <= len(_CIRC143):
                    first = next((k for k, l in enumerate(lines) if l.strip() == ok[0][0]), None)
                    if first is not None:
                        used = {}
                        for k, (t, n) in enumerate(ok):
                            idx = next((q for q in range(first, len(lines)) if lines[q].strip() == t), None)
                            if idx is not None:
                                m = FN.match(lines[idx].strip())
                                lines[idx] = _CIRC143[k] + lines[idx].strip()[m.end():]
                                used[n] = k
                        for n, k in used.items():
                            for q in range(0, first):
                                m2 = _re143.search(r"(?<=[。，；：！？”’）、])%d(?!\d)(?!\s*(?:年|月|日|%%|世纪))" % n, lines[q])
                                if m2:
                                    lines[q] = lines[q][:m2.start()] + _CIRC143[k] + lines[q][m2.end():]
                                    break
            except OSError:
                pass
        out.append("\n".join(lines))
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + suffix


# ---------------- 144 道德错误论：历史、批判、辩护 ----------------
_N144 = "144、道德错误论：历史、批判、辩护"
_F144 = _prepfn143(_scaled143(_N144), 12, 235)
_C144 = [(12, "第一章 导言"), (31, "第一部分 历史"), (32, "第二章 休谟：投射主义者、实在论者、错误论者"), (58, "第三章 哈格斯多姆：投射主义者、非认知主义者、错误论者"),
         (78, "第四章 道德错误论的其他先驱"), (96, "第二部分 批判"), (97, "第五章 如何理解麦凯源自古怪性的论证（一）"), (141, "第六章 如何理解麦凯源自古怪性的论证（二）"),
         (168, "第七章 揭穿道德信念"), (180, "第三部分 辩护"), (181, "第八章 道德错误论的影响"), (212, "第九章 道德错误论，然后呢？")]
_X144 = []
for _p, _k, _s in [(12, 1, 1), (31, 2, 0), (32, 2, 1), (58, 2, 1), (78, 1, 1), (96, 2, 0), (97, 2, 1), (141, 2, 1), (168, 1, 1), (180, 2, 0), (181, 1, 1), (212, 1, 1)]:
    _X144 += _dropt143(_N144, _p, _k, skip=_s)
_S144 = [(12, "1.1", "基本原理与全书简述"), (15, "1.2", "道德错误论和道德投射主义"), (19, "1.3", "不同种类的道德错误论"), (35, "2.1", "休谟的元伦理学：描述性的和修正性的"),
         (44, "2.2", "两个反驳：休谟对美德的友善态度与道德判断的驱动力"), (47, "2.3", "道德错误论：休谟与麦凯"), (59, "3.1", "背景介绍"), (61, "3.2", "哈格斯多姆的早期和后期元伦理学观点"),
         (70, "3.3", "特根的批评"), (79, "4.1", "罗素"), (81, "4.2", "维特根斯坦"), (85, "4.3", "罗宾森"), (89, "4.4", "麦凯1946年的论证：源自相对主义的论证"),
         (105, "5.1", "第一种古怪性论证：随附性"), (117, "5.2", "第二种古怪性论证：知识论"), (120, "5.3", "第三种古怪性论证：驱动性"), (142, "6.1", "第四种古怪性论证：不可还原的规范性"),
         (150, "6.2", "为概念性主张辩护"), (158, "6.3", "古怪性和同罪伙伴"), (169, "7.1", "摩尔论证"), (171, "7.2", "一个具有揭穿性的回应"), (182, "8.1", "错误论和假言理由"),
         (185, "8.2", "错误论和信念的理由"), (201, "8.3", "错误论和思虑"), (213, "9.1", "反对道德废除主义"), (215, "9.2", "反对道德虚构主义"), (223, "9.3", "支持道德保留主义的理由")]
for _p, _n, _t in _S144:
    _X144 += ["--sub-at", f"{_p}|^{_re143.escape(_n)}\\s*{_re143.escape(_t[:6])}.*$|{_n} {_t}"]
_X144 += ["--drop-at", r"44|^态度与道德判断的驱动力$", "--drop-at", r"89|^相对主义的论证$"]
JOBS.update({
    "道德错误论：历史、批判、辩护·致谢": (_F144, ["--quote-block", "--pages", "6-8", "--first", "致谢", "--drop", r"^致\s*谢$", "--drop", ONE]),
    "道德错误论：历史、批判、辩护": (_F144, ["--quote-block", "--pages", "12-235", "--first", "第一章 导言", *at(_C144), *_X144, "--circled-notes",
                               *[a_ for _, t_ in _C144 for a_ in ("--run-head", t_)],
                               "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:.．]", "--drop", ONE]),
})
RENWEN.append({"num": 144, "title": "道德错误论：历史、批判、辩护", "parts": ["道德错误论：历史、批判、辩护·致谢", "道德错误论：历史、批判、辩护"], "author": "约纳斯·奥尔松（Jonas Olson）"})


# ---------------- 146 为历史而战 ----------------
_N146 = "146、为历史而战"
_F146 = _scaled143(_N146)
_P146 = [(18, "第一部分 开宗明义"), (74, "第二部分 赞成与反对"), (178, "第三部分 协作与支持"), (288, "第四部分 关注互不了解的近邻或兄弟学科"), (390, "第五部分 人物与回忆"), (474, "第六部分 最后的期望")]
_G146 = [(180, "语言学"), (241, "心理学"), (290, "文学史学家"), (324, "哲学史学家"), (345, "艺术史学家"), (367, "自然科学史学家")]
_E146 = [(20, 1), (37, 2), (53, 3), (64, 4), (76, 1), (83, 2), (92, 3), (98, 4), (104, 5), (126, 6), (132, 7), (136, 8), (144, 9), (150, 10),
         (180, 1), (192, 2), (204, 3), (219, 4), (241, 1), (248, 2), (262, 3), (281, 4), (290, 1), (309, 2), (316, 3), (324, 1), (333, 2), (339, 3),
         (345, 1), (353, 2), (361, 3), (367, 1), (371, 2), (392, 1), (396, 2), (401, 3), (406, 4), (411, 5), (424, 6), (430, 7), (442, 8), (446, 9), (463, 10), (466, 11), (476, 0)]


def _essay146(folder, page, num):
    """文章首页：版面上的“N.题名”大字行 + 其后的副题行。返回 (标题, [要丢的整行文字])。标题 = 题名（去序号）+ “：”+ 副题；只在本机读 json，不经过 Claude"""
    bs = [(t, b) for t, b in _boxes143(folder, page) if 250 < b[1] < 1100]
    if not bs:
        return "?", []
    h = None
    for k, (t, b) in enumerate(bs):
        if num and _re143.match(r"^\d{1,2}\s*[.．。]\s*\S", t):
            h = k
            break
    if h is None:
        h = 0
    main = _re143.sub(r"^\d{1,2}\s*[.．。]\s*", "", bs[h][0]).strip(" …·.")
    drops, subs = [bs[h][0]], []
    medh = sorted(b[3] - b[1] for t, b in _boxes143(folder, page))[len(bs) // 2 if bs else 0] if bs else 40
    prev = bs[h][1]
    for t, b in bs[h + 1:h + 3]:
        if b[1] - prev[3] < 110 and len(t) <= 40 and "。" not in t and b[0] > 250 and not _re143.match(r"^\d{1,2}\s*[.．。]", t) and (b[3] - b[1]) > 0.9 * medh:
            subs.append(t.strip(" …·."))
            drops.append(t)
            prev = b
        else:
            break
    sub = "".join(subs)
    sep = "——" if (main[-1:] in "？！" or "：" in sub) else "："
    return _clean143(main + (sep + sub if sub else "")), drops


_B146, _D146 = [], []
for _p, _n in _E146:
    _t, _dr = _essay146(_N146, _p, _n)
    _B146 += ["--bef", f"{_p}|^\\s*{_re143.escape(_dr[0][:3].strip()) if _dr else 'x'}|{_t}"]
    for _x in _dr:
        _D146 += ["--drop-at", f"{_p}|^{_re143.escape(_x)}$"]
for _p, _k in [(q, 2) for q, _ in _P146]:
    _D146 += _dropt143(_N146, _p, _k, skip=0)
JOBS.update({
    "为历史而战·前言": (_F146, ["--quote-block", "--pages", "6-12", "--first", "序言", *at([(12, "告读者")]), "--run-head", "为历史而战", "--drop", r"^(序\s*言|告读者)$", "--drop", ONE]),
    "为历史而战": (_F146, ["--quote-block", "--pages", "18-496", "--first", _P146[0][1], *at(sorted(_P146 + _G146)), *_B146, *_D146,
                       "--skip-pages", "75-75,179-179,289-289,391-391,473-473", "--fix", r"^[1lI|一]$=>", "--heading", r"^[一二三四五六七八九十]{1,2}、[^。；“]{2,26}$", "--fold", r"^[一二三四五六七八九十]{1,2}、[^。；“]{2,26}$", "--drop", r"^[一二三四五六七八九十]{1,2}$",
                       *[a_ for _, t_ in _P146 for a_ in ("--run-head", t_.replace(" ", ""))],
                       "--circled-notes", "--mid-sub", "--mid-rel", "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:.．]", "--drop", ONE]),
})
RENWEN.append({"num": 146, "title": "为历史而战", "parts": ["为历史而战·前言", "为历史而战"], "author": "吕西安·费弗尔（Lucien Febvre）"})
