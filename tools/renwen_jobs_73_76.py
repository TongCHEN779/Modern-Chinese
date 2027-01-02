import difflib as _dl7376
import json as _js7376
import re as _re7376


def _boxes7376(folder, page):
    j = _js7376.load(open(f"{ROOT}{folder}/json/p{page:04d}.json", encoding="utf8"))
    return sorted(zip(j["boxes"], [t.strip() for t in j["texts"]]), key=lambda z: z[0][1])


def _bef7376(folder, page, idx, title):
    """OCR 丢了居中的小节序号：取该页自上而下第 idx 个文本框，在它前面补 title（只在本机读 json）"""
    t = _boxes7376(folder, page)[idx][1]
    return ["--bef", f"{page}|^{_re7376.escape(t[:8])}|{title}"]


def _chap7376(folder, items, ymin=400, ymax=760, skipfirst=False):
    """章题被 OCR 拆成“第N章”“题名”两个大字框：在第一块前插入干净的标题，并丢掉这两块碎片。items=[(页, 标题)]"""
    out = []
    for n_, (p, title) in enumerate(items):
        frags = [t for b, t in _boxes7376(folder, p) if ymin < b[1] < ymax and 0 < len(t) <= 30]
        if not frags:
            continue
        if not (skipfirst and n_ == 0):
            out += ["--bef", f"{p}|^{_re7376.escape(frags[0])}$|{title}"]
        for t in frags:
            out += ["--drop-at", f"{p}|^{_re7376.escape(t)}$"]
    return out


def _norm7376(s):
    return _re7376.sub(r"[\s，。、：:；;（）()“”《》〈〉·\-—…\.　？?！!]", "", s)


def _subs7376(folder, subs, off, win=1, maxlen=34):
    """按目录里的小题（标题, 书页码）在扫描页（书页码+off 上下 win 页）里找版面上最像的短框（或相邻两框拼合），生成 --sub-at / --drop-at"""
    out, lastpos = [], (0, 0)
    for title, bp in subs:
        best = None
        for p in range(bp + off - win, bp + off + win + 1):
            if (p, 0) < (lastpos[0], 0):
                continue
            try:
                bs = _boxes7376(folder, p)
            except Exception:
                continue
            for i, (b, t) in enumerate(bs):
                if (p, b[1]) <= lastpos or b[1] < 230 or b[1] > 2100 or not (1 <= len(t) <= maxlen):
                    continue
                for k in (1, 2):
                    if k == 2:
                        if i + 1 >= len(bs) or not (1 <= len(bs[i + 1][1]) <= maxlen) or bs[i + 1][0][1] - b[3] > 80:
                            continue
                        tt = t + bs[i + 1][1]
                    else:
                        tt = t
                    r = _dl7376.SequenceMatcher(None, _norm7376(tt), _norm7376(title)).ratio()
                    if r >= 0.8 and (best is None or r > best[0] + 0.02):
                        best = (r, p, b[1], t, bs[i + 1][1] if k == 2 else None)
        if best:
            _, p, y, t, t2 = best
            lastpos = (p, y)
            out += ["--sub-at", f"{p}|^{_re7376.escape(t)}$|{title}"]
            if t2:
                out += ["--drop-at", f"{p}|^{_re7376.escape(t2)}$"]
    return out



def _mid7376(folder, pages, skip=(), avoid=(), gapmin=70):
    """居中的小标题（与正文同号、上下留白大）：按版面几何找出，生成 --sub-at（“附录”后紧跟的一两行并成一个小题）；表图碎片多的页不取"""
    import statistics
    out = []
    mk = r"[①-⑳\ue000\ue001\d]*"
    for p in pages:
        if p in skip:
            continue
        try:
            bs = _boxes7376(folder, p)
        except Exception:
            continue
        full = [(b[0] + b[2]) / 2 for b, t in bs if len(t) >= 20 and b[2] - b[0] > 1000]
        if len(full) < 4:
            continue
        c0 = statistics.median(full)
        mh = statistics.median([b[3] - b[1] for b, t in bs])
        if sum(1 for b, t in bs if len(t) <= 12 and not t.isdigit()) > 12:
            continue

        def core(i):
            b, t = bs[i]
            t = _re7376.sub(r"[①-⑳]", "", t)
            if not (2 <= len(t) <= 30) or b[1] < 240 or b[3] > 2150 or i == 0 or i + 1 >= len(bs):
                return None
            if p in avoid and b[1] < 800:
                return None
            if abs((b[0] + b[2]) / 2 - c0) > 45 or b[2] - b[0] > 900 or b[3] - b[1] > 1.5 * mh or b[3] - b[1] < 0.8 * mh:
                return None
            if _re7376.search(r"[，。；！]", t) or _re7376.fullmatch(r"[\d\s.·\-—一二三四五六七八九十]+", t):
                return None
            if any(abs(b2[1] - b[1]) < 25 for j2, (b2, t2) in enumerate(bs) if j2 != i):
                return None
            return t

        used = set()
        for i in range(len(bs)):
            if i in used:
                continue
            t = core(i)
            if t is None:
                continue
            b = bs[i][0]
            if b[1] - bs[i - 1][0][3] < gapmin:
                continue
            chain = [t]
            if _re7376.sub(r"\s", "", t) == "附录":
                k = i + 1
                while k < len(bs) and len(chain) < 3 and core(k) is not None and bs[k][0][1] - bs[k - 1][0][3] < 45:
                    chain.append(core(k)); used.add(k); k += 1
                if len(chain) == 1:
                    continue
                last = bs[k - 1][0]
                if (bs[k][0][1] if k < len(bs) else 9999) - last[3] < gapmin * 0.6:
                    continue
                for c in chain[1:]:
                    out += ["--drop-at", f"{p}|^{_re7376.escape(c)}{mk}$"]
                out += ["--sub-at", f"{p}|^{_re7376.escape(t)}{mk}$|附录 {''.join(chain[1:])}"]
            else:
                if bs[i + 1][0][1] - b[3] < gapmin * 0.6:
                    continue
                out += ["--sub-at", f"{p}|^{_re7376.escape(t)}{mk}$|{_re7376.sub('(?<=自由派)一(?=劳工)', '—', t)}"]
    return out



def _figabove7376(folder, pages, skip=()):
    """图/表题注在图下方时，图中文字碎片排在题注之前：把“上一个满版心正文行”与题注之间的窄框逐个丢掉（至少 3 个才算图）"""
    out = []
    for p in pages:
        if p in skip:
            continue
        try:
            bs = _boxes7376(folder, p)
        except Exception:
            continue
        for ci, (b, t) in enumerate(bs):
            if _re7376.match(r"^\s*[图表]\s*[A-B\d]+[.．]\d+", t) and b[1] > 400:
                k = ci - 1
                frag = []
                while k >= 0 and not (len(bs[k][1]) >= 18 and bs[k][0][2] - bs[k][0][0] > 1000):
                    if bs[k][0][1] > 250 and bs[k][1]:
                        frag.append(bs[k][1])
                    k -= 1
                if len(frag) >= 3:
                    for f in frag:
                        out += ["--drop-at", f"{p}|^{_re7376.escape(f)}$"]
    return out


def _scaled7376(folder, target=1764):
    """75 号扫描图只有 1390 像素宽，--quote-block 的缩进阈值按约 1764 宽定的：生成一份按比例放大了版面坐标的副本（<文件夹>·x），任务改读副本"""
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
        j = _js7376.load(open(f, encoding="utf8"))
        k = target / j["W"]
        j["boxes"] = [[v * k for v in b] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * k)
        _js7376.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"

_N73 = r"^[一二三四五六七八九十]$"
_F73 = "73、卢梭问题"
_F74 = "74、男性气概"
_F75 = "75、战争与和平的权利：从格劳秀斯到康德的政治思想与国际秩序"
_F76 = "76、谁统治美国：权力、政治和社会变迁"

_C74 = [(15, "第一章 性别中立社会"), (42, "第二章 流俗看法中的男性气概"), (83, "第三章 具有男性气概的坚定主张"), (127, "第四章 具有男性气概的虚无主义"),
        (181, "第五章 女性的虚无主义"), (235, "第六章 具有男性气概的自由主义者"), (269, "第七章 具有男性气概的德性"), (319, "结论 未得到应用的男性气概")]
_C75 = [(29, "第一章 人文主义"), (73, "第二章 经院哲学"), (106, "第三章 格劳秀斯"), (143, "第四章 霍布斯"), (181, "第五章 普芬多夫"),
        (210, "第六章 从洛克到瓦泰勒"), (246, "第七章 卢梭与康德"), (280, "结论")]
_S75 = [("贞提利", 18), ("先发制人的攻击", 20), ("爱国主义相对论", 37), ("人类的自然社会（一）", 41), ("人类的自然社会（二）", 49), ("对空地的占领", 57),
        ("古代哲学", 62), ("奥古斯丁", 66), ("世界统治权", 70), ("海洋法", 76), ("自然奴隶", 79), ("托马斯主义", 82),
        ("简介", 95), ("《论印度》：基础", 96), ("《论印度》：实践意义", 108), ("《战争与和平法》：社会性", 114), ("《战争与和平法》：原住民族", 124),
        ("塞尔登", 137), ("对荒地的占领", 145), ("霍布斯：简介", 152), ("霍布斯：恐惧作为战争基础", 157), ("霍布斯：最低限度的社会性", 160), ("霍布斯：自然状态", 164),
        ("德国对格劳秀斯的批评", 175), ("普芬多夫对霍布斯的批评", 179), ("普芬多夫对格劳秀斯的批评之一：社会性", 184), ("普芬多夫对格劳秀斯的批评之二：财产权", 187), ("普芬多夫对格劳秀斯的批评之三：国际惩罚", 191),
        ("洛克对普芬多夫的批评", 200), ("普芬多夫的评论者们", 216), ("孟德斯鸠", 220), ("沃尔夫", 223), ("瓦泰勒", 228),
        ("卢梭的霍布斯主义之一：社会性", 235), ("卢梭的霍布斯主义之二：国家", 239), ("卢梭的霍布斯主义之三：战争状态", 242),
        ("康德的霍布斯主义之一：自然状态", 248), ("康德的霍布斯主义之二：国家权利", 257), ("康德的霍布斯主义之三：世界主义", 263)]
_C76 = [(40, "第一章 美国的阶级和权力"), (87, "第二章 企业共同体"), (150, "第三章 企业共同体和上层阶级"), (243, "第四章 政策研制网络"), (283, "第五章 公共舆论的作用"),
        (317, "第六章 政党和选举"), (352, "第七章 权力精英如何支配政府"), (400, "第八章 大图景"), (424, "附录A 如何研究权力"), (434, "附录B 上层阶级身份的指标")]

JOBS.update({
    "卢梭问题·导言": (_F73, ["--quote-block", "--pages", "8-36", "--first", "导言", "--drop-at", r"8|^言$",
        *_bef7376(_F73, 8, 4, "一"), *_bef7376(_F73, 10, 2, "二"),
        "--heading", _N73, "--fold", _N73, "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE]),
    "卢梭问题": (_F73, ["--quote-block", "--pages", "38-131", "--first", "卢梭问题一", "--drop-at", r"38|^卢梭问题$",
        *at([(82, "卢梭问题二"), (121, "致谢"), (122, "跋")]),
        "--drop-at", r"115|^二$", "--run-head", "卢梭问题一", "--run-head", "卢梭问题二", "--run-head", "跋", "--circled-notes", "--drop", ONE]),
    "卢梭问题·附录": (_F73, ["--quote-block", "--pages", "140-162", "--first", "附录 让一雅克·卢梭著作的统一性", "--drop-at", r"140|^.{12,17}$",
        "--run-head", "让一雅克·卢梭著作的统一性", "--circled-notes", "--drop", ONE]),

    "男性气概·前言": (_F74, ["--quote-block", "--pages", "9-14", "--first", "前言", "--drop", r"^前言$", "--circled-notes", "--drop", ONE]),
    "男性气概": (_F74, ["--quote-block", "--pages", "15-336", "--first", "第一章 性别中立社会",
        *_chap7376(_F74, _C74, skipfirst=True),
        "--run-head", "男性气概", *[x for _, t in _C74 for x in ("--run-head", t.replace(" ", ""))],
        "--circled-notes", "--drop", ONE]),

    "战争与和平的权利·前言": (_scaled7376(_F75), ["--quote-block", "--pages", "7-8", "--first", "前言", "--drop", r"^前言$", "--circled-notes", "--drop", ONE]),
    "战争与和平的权利": (_scaled7376(_F75), ["--quote-block", "--pages", "12-288", "--first", "导言", "--drop", r"^导言$",
        *_chap7376(_F75, _C75),
        *_subs7376(_F75, _S75, 11), "--drop-at", r"49|^二$",
        "--run-head", "战争与和平的权利", "--run-head", "导言", "--drop", r"^第[一二三四五六七八九十]章(?:人文主义|经院哲学|格劳秀斯|霍布斯|普芬多夫|从洛克到瓦泰勒|卢梭[与和]康德)$",
        "--circled-notes", "--drop", ONE]),

    "谁统治美国·中文版序": (_F76, ["--quote-block", "--pages", "7-21", "--first", "中文版序", "--drop", r"^中文版序$", "--drop", r"^[一二三四五六七八九十]$", "--circled-notes", "--drop", ONE]),
    "谁统治美国·序言": (_F76, ["--quote-block", "--pages", "22-23", "--first", "序言", "--drop", r"^序言$", "--circled-notes", "--drop", ONE]),
    "谁统治美国": (_F76, ["--quote-block", "--pages", "30-441", "--first", "导言 为什么要麻烦您读这本书？",
        *_chap7376(_F76, _C76),
        "--drop-at", r"30|^导$", "--drop-at", r"30|^为什么要麻烦您读这本书？$",
        "--run-head", "谁统治美国", "--run-head", "导言", *[x for _, t in _C76 for x in ("--run-head", t.replace(" ", ""))],
        "--skip-pages", "108-108,262-262,278-278", "--drop-figs", r"^[图表]\s*[A-B\d]+[.．]\d+",
        *_figabove7376(_F76, range(30, 442), skip=(108, 262, 278)),
        *_mid7376(_F76, range(30, 442), skip=(108, 262, 278), avoid=(30, 40, 87, 150, 243, 283, 317, 352, 400, 424, 434)),
        "--drop", r"^[一二三四五六七八九十]{1,3}$", "--circled-notes", "--drop", ONE]),
})
RENWEN.extend([
    {"num": 73, "title": "卢梭问题", "parts": ["卢梭问题·导言", "卢梭问题", "卢梭问题·附录"], "author": "恩斯特·卡西勒（Ernst Cassirer）"},
    {"num": 74, "title": "男性气概", "parts": ["男性气概·前言", "男性气概"], "author": "哈维·C. 曼斯菲尔德（Harvey C. Mansfield）"},
    {"num": 75, "title": "战争与和平的权利：从格劳秀斯到康德的政治思想与国际秩序", "parts": ["战争与和平的权利·前言", "战争与和平的权利"], "author": "理查德·塔克（Richard Tuck）"},
    {"num": 76, "title": "谁统治美国：权力、政治和社会变迁", "parts": ["谁统治美国·中文版序", "谁统治美国·序言", "谁统治美国"], "author": "G. 威廉·多姆霍夫（G. William Domhoff）"},
])
