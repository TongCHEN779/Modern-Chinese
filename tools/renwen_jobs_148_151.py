# 《人文与社会译丛》148、149、150、151 号各册（exec 在 mingzhu_jobs.py 的命名空间里；没有 147）
import json as _json148151
import os as _os148151
import re as _re148151
from pathlib import Path as _P148151

# 尾注号掉了的、章末尾注无法对上标记的册子：句末标点后紧跟的 1~3 位小数字（上标号被 OCR 成了正文数字）去掉
_MK148151 = ["--fix", r"(?<=[。！？”’）…；])\d{1,3}(?!\d|[年月日世%％号个位名次岁点米公英里分秒周层条座枚只张人倍]|[-–—]\d)=>"]

_SUF148151 = "·n148"


def _pages148151(folder):
    S = _P148151(ROOT + folder)
    txt = (S / "full.txt").read_text(encoding="utf8")
    parts = _re148151.split(r"(?m)^\[p(\d+)\]\s*$", txt)
    return S, parts, {int(parts[i]): parts[i + 1].split("\n") for i in range(1, len(parts), 2)}


def _write148151(folder, pg, head, kx=1.0, ky=1.0):
    """把 {页: 行} 写成副本 <文件夹>·n148 的 full.txt；json 在副本里是原 src json 的拷贝（kx、ky≠1 时按比例放大版面坐标，
    供 --quote-block 的缩进阈值用）。不动原始 OCR 数据"""
    D = _P148151(ROOT + folder + _SUF148151)
    D.mkdir(parents=True, exist_ok=True)
    lj = D / "json"
    if lj.is_symlink():
        _os148151.unlink(lj)
    lj.mkdir(exist_ok=True)
    for f in (_P148151(ROOT + folder) / "json").iterdir():
        g = lj / f.name
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime and g.stat().st_mtime >= _P148151(__file__).resolve().with_name("renwen_jobs_148_151.py").stat().st_mtime:
            continue
        j = _json148151.load(open(f, encoding="utf8"))
        if kx != 1.0 or ky != 1.0:
            j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
            j["W"], j["H"] = round(j["W"] * kx), round(j["H"] * ky)
        _json148151.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    out = [head]
    for p in sorted(pg):
        out.append(f"[p{p:04d}]\n" + "\n".join(pg[p]).rstrip("\n") + "\n")
    (D / "full.txt").write_text("\n".join(out), encoding="utf8")


def _stale148151(folder):
    S, D = _P148151(ROOT + folder), _P148151(ROOT + folder + _SUF148151)
    me = _P148151(__file__).resolve().with_name("renwen_jobs_148_151.py").stat().st_mtime
    return not (D / "full.txt").exists() or (D / "full.txt").stat().st_mtime < max((S / "full.txt").stat().st_mtime, me)


def _cut148151(folder, heads, kx=1.0, ky=1.0):
    """章末尾注（无法对上正文标记，尾注不收）：在副本里把每个“注释”标题所在页从该标题起截掉（标题后的行全丢）；
    后续的纯尾注页用 --skip-pages 跳过。heads: [页, …]。返回副本文件夹名"""
    name = folder + _SUF148151
    if not (_P148151(ROOT + folder) / "full.txt").exists() or not (_P148151(ROOT + folder) / "json").exists():
        return name
    if not _stale148151(folder):
        return name
    S, parts, pg = _pages148151(folder)
    for p in heads:
        lines = pg.get(p, [])
        k = next((i for i, l in enumerate(lines) if l.strip() in ("注释", "注 释")), None)
        if k is None:      # 标题并进了别的行：按版面里“注释”框的下一行的前 8 字找
            j = _json148151.load(open(S / "json" / f"p{p:04d}.json", encoding="utf8"))
            ix = next((i for i, t in enumerate(j["texts"]) if t.strip() in ("注释", "注 释")), None)
            if ix is not None and ix + 1 < len(j["texts"]):
                key = j["texts"][ix + 1].strip()[:8]
                k = next((i for i, l in enumerate(lines) if l.strip().startswith(key)), None)
        if k is not None:
            pg[p] = lines[:k]
    _write148151(folder, pg, parts[0], kx, ky)
    return name


def _skip148151(rngs):
    return ",".join(f"{a}-{b}" for a, b in rngs if b >= a)


def _parsenotes148151(pg, nlo, nhi, trace=None):
    """尾注区（页 nlo-nhi）→ {序号: 注文}；一行里并了几条的切开，掉了一边括号的行首序号也认"""
    full_ = _re148151.compile(r"[\[［]\s*(\d{1,3})\s*[\]］]")
    lead_ = _re148151.compile(r"^\s*(?:[\[［]\s*(\d{1,3})(?=\D)|(\d{1,3})\s*[\]］])")      # 掉了一边括号的行首序号
    notes, last = {}, 0
    for q in range(nlo, nhi + 1):
        if trace is not None:
            trace[q] = last
        for l in pg.get(q, []):
            if not l.strip() or l.strip() == "注释":
                continue
            ms = [(m.start(), m.end(), int(m.group(1))) for m in full_.finditer(l)]
            m0 = lead_.match(l)
            if m0 and not (ms and ms[0][0] <= m0.end()):
                ms = [(m0.start(), m0.end(), int(m0.group(1) or m0.group(2)))] + [x for x in ms if x[0] >= m0.end()]
            mx_ = _re148151.match(r"^\s*(\d{1,3})(?![\d年月日%])", l)      # 两边括号都掉了：行首恰好是下一个序号
            if mx_ and int(mx_.group(1)) == last + 1 and not any(x[0] <= 2 for x in ms):
                ms.insert(0, (0, mx_.end(), last + 1))
            cuts, lst = [], last
            for a_, b_, k in ms:      # 一行里并了几条注：编号依次为下一号时切开；行首的容许跳号（丢了的）
                if k == lst + 1 or (a_ <= 2 and lst < k <= lst + 3):
                    cuts.append((a_, b_, k))
                    lst = k
            if not cuts:
                if last:
                    t = l.strip()
                    a_, b_ = notes[last][-1:], t[:1]
                    notes[last] += (" " if (a_.isascii() and a_.isalnum() and b_.isascii() and b_.isalnum()) else "") + t
                continue
            if cuts[0][0] > 2 and last:      # 第一个标记之前的是上一条的续行
                notes[last] += l[:cuts[0][0]].strip()
            for j, (a_, b_, k) in enumerate(cuts):
                e_ = cuts[j + 1][0] if j + 1 < len(cuts) else len(l)
                notes[k] = l[b_:e_].strip()
                last = k
    return notes


def _circ148151(folder, lo, hi, nlo, nhi, splits=(), kx=1.0, ky=1.0, retitle=()):
    """全书后置、通篇连续编号的尾注（注首为 [n]，正文标记为 [n] 或掉了左括号的 n]）：按标记所在页，把正文里的标记换成该页的 ①②…，
    把对应注文作为该页页脚的 ①… 行追加到副本 <文件夹>·n148 的 full.txt（页码不变；注释页 nlo-nhi 不再用）。
    标记只认序号单调递增（略过丢失的）、且有对应注文的；标记掉了的注文丢弃。返回副本文件夹名"""
    name = folder + _SUF148151
    if not (_P148151(ROOT + folder) / "full.txt").exists() or not (_P148151(ROOT + folder) / "json").exists():
        return name
    if not _stale148151(folder):
        return name
    S, parts, pg = _pages148151(folder)
    notes = _parsenotes148151(pg, nlo, nhi)
    for q_, old_, new_ in retitle:      # 章题行本身≤8 字会被 --at 当成碎片丢掉：在副本里加个空格撑长，交给 --heading 认成章题
        pg[q_] = [new_ if l.strip() == old_ else l for l in pg.get(q_, [])]
    for q_, nm_ in splits:      # 小标题（人名等）被 OCR 并进了正文行：把它从行里劈出来单成一行
        hit = [i for i, l in enumerate(pg.get(q_, [])) if nm_ in l and l.strip() != nm_]
        if len(hit) == 1:
            l = pg[q_][hit[0]]
            a_, _, b_ = l.partition(nm_)
            pg[q_][hit[0]:hit[0] + 1] = [x for x in (a_.strip(), nm_, b_.strip()) if x]
    CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    pat = _re148151.compile(r"\[\s*(\d{1,3})\s*\]|(?<![\d\[])(\d{1,3})\](?!\d)")
    exp, used = 0, 0
    for q in range(lo, hi + 1):
        if q not in pg:
            continue
        foot, new = [], []
        for l in pg[q]:
            def rep(m):
                nonlocal exp, used
                k = int(m.group(1) or m.group(2))
                if k in notes and exp < k <= exp + 6 and len(foot) < len(CIRC):
                    exp = k
                    if m.start() == 0 and not l[m.end():].strip() or m.start() == 0:      # 标记单独排在行首：并回上一行末尾；页首的（属于上一页）放弃
                        if not new:
                            return ""
                        used += 1
                        foot.append(CIRC[len(foot)] + notes[k])
                        new[-1] += CIRC[len(foot) - 1]
                        return ""
                    used += 1
                    foot.append(CIRC[len(foot)] + notes[k])
                    return CIRC[len(foot) - 1]
                return m.group(0)
            l2 = pat.sub(rep, l)
            l2 = pat.sub(lambda m: "" if int(m.group(1) or m.group(2)) in notes else m.group(0), l2)      # 没接上的（序号乱了的）残留标记去掉
            if l2.strip():
                new.append(l2)
        pg[q] = new + foot
    for q in range(nlo, nhi + 1):
        pg.pop(q, None)
    _write148151(folder, pg, parts[0], kx, ky)
    open(str(_P148151(ROOT + folder + _SUF148151) / "notes.stat"), "w").write(f"notes={len(notes)} attached={used}\n")
    return name


def _gapsub148151(folder, page, label, lo=200, hi=300):
    """扫描里丢了小节号（大字“二”等）的位置：版面上该处的行距约为正常行距的三倍（200~300px）。取该处下一行的前 6 字作定位，在其前插入小题"""
    f = _P148151(ROOT + folder) / "json" / f"p{page:04d}.json"
    if not f.exists():
        return []
    j = _json148151.load(open(f, encoding="utf8"))
    rows = sorted([(b[1], b[3], t.strip()) for b, t in zip(j["boxes"], j["texts"]) if 250 < b[1] < 2330 and t.strip()])
    hit = [b for a, b in zip(rows, rows[1:]) if lo < b[0] - a[1] < hi]
    if len(hit) != 1:
        return []
    return ["--bef", f"{page}|^{_re148151.escape(hit[0][2][:6])}|{label}"]



_NUM148151 = "一二三四五六七八九十"


def _numfill148151(folder, chaps, glo=215, ghi=320, log=None, first_gap=False):
    """章内小节号（居中的大字“二”等）有些被 OCR 丢了：版面上丢处的行距约为正常小节号两侧行距之和（glo~ghi px）。
    chaps: [(章首页, 末页)]。按章把“已识别的小节号行”与“丢号的空隙”按版面顺序合排并依次编号：已识别的号与顺序号全都对得上的章，
    才在空隙处补小题（--bef 到该处下一行之前）；对不上的章不补（登记在 log 里）。返回 --bef 参数表"""
    out = []
    for c0, c1 in chaps:
        ev = []
        for pg_ in range(c0, c1 + 1):
            f = _P148151(ROOT + folder) / "json" / f"p{pg_:04d}.json"
            if not f.exists():
                continue
            j = _json148151.load(open(f, encoding="utf8"))
            H = j["H"]
            rows = sorted([(b[1], b[3], t.strip()) for b, t in zip(j["boxes"], j["texts"]) if 200 < b[1] < H - 250 and t.strip()])
            gaps = []
            for k, (a_, b_) in enumerate(zip(rows, rows[1:])):
                if glo < b_[0] - a_[1] < ghi and not _re148151.fullmatch(r"[一二三四五六七八九十]", a_[2]) and not _re148151.fullmatch(r"[一二三四五六七八九十]", b_[2]):
                    gaps.append((pg_, b_[0], "gap", b_[2]))
            if pg_ == c0 and gaps and not first_gap:
                gaps = gaps[1:]      # 章首页：标题与正文之间的空隙（first_gap：该空隙就是被 OCR 丢掉的“一”）
            ev += gaps
            ev += [(pg_, r[0], "num", r[2]) for r in rows if _re148151.fullmatch(r"[一二三四五六七八九十]", r[2])]
        ev.sort(key=lambda e: (e[0], e[1]))
        nums = [e for e in ev if e[2] == "num"]
        gaps_ = [e for e in ev if e[2] == "gap"]
        off = next((o for o in (0, 1) if all(i + o < len(_NUM148151) and _NUM148151[i + o] == e[3] for i, e in enumerate(ev) if e[2] == "num")), None)
        if log is not None:
            log.append(f"章 p{c0}: 识别号{len(nums)} 空隙{len(gaps_)} " + ("无需补" if not gaps_ else (f"补（起号偏移{off}）" if off is not None else "序号对不上，不补")))
        if off == 1 and nums:      # 最前面的“一”整个没认出来、也没有空隙：它在章首（标题之后、第一行正文之前）
            f0 = _P148151(ROOT + folder) / "json" / f"p{c0:04d}.json"
            j0 = _json148151.load(open(f0, encoding="utf8"))
            first = next((t.strip() for b, t in sorted(zip(j0["boxes"], j0["texts"]), key=lambda z: z[0][1]) if b[1] > 250 and len(t.strip()) >= 20), None)
            if first:
                out += ["--bef", f"{c0}|^{_re148151.escape(first[:6])}|一"]
        if off is not None:
            for i, e in enumerate(ev):
                if e[2] == "gap" and i + off < len(_NUM148151):
                    out += ["--bef", f"{e[0]}|^{_re148151.escape(e[3][:6])}|{_NUM148151[i + off]}"]
    seen, res = set(), []
    for k in range(0, len(out), 2):
        pg_ = out[k + 1].split("|", 1)[0]
        if pg_ in seen:
            if log is not None:
                log.append(f"p{pg_} 同页两处要补：只能补一处（工具限制），后一处未补")
            continue
        seen.add(pg_)
        res += out[k:k + 2]
    return res


def _td148151(items):
    """章首页上与标题重复的行：[(页, 整行原文), …] → --drop-at 参数"""
    out = []
    for p, t in items:
        out += ["--drop-at", f"{p}|^{_re148151.escape(t)}$"]
    return out


# ---------- 148 我们中的我：承认理论研究 ----------
_N148 = "148、我们中的我：承认理论研究"
_F148 = _cut148151(_N148, [29, 43, 64, 87, 111, 135, 153, 172, 189, 213, 227, 244, 261, 271])
_SK148 = _skip148151([(30, 30), (44, 45), (65, 69), (88, 90), (112, 114), (136, 137), (154, 155), (173, 174), (190, 191), (214, 217), (228, 228), (245, 246), (262, 263), (272, 272)])
_C148 = [(12, "第一部分 黑格尔主义的根基"), (14, "第一章 从欲望到承认：黑格尔自我意识的基础"), (31, "第二章 实现了自由的王国：黑格尔的“法哲学”概念"),
         (46, "第二部分 系统性的后果"), (48, "第三章 正义的构造：论当代程序主义的限度"), (70, "第四章 劳动与承认：一个再定义"),
         (91, "第五章 作为意识形态的承认：道德与权力间的关联"), (115, "第六章 社会的解体：吕克·布尔当斯基和劳伦·泰弗诺的社会理论"),
         (138, "第七章 作为社会研究的哲学：戴维·米勒的正义理论"), (156, "第三部分 社会的和理论的应用"), (158, "第八章 国家间的承认：论国际关系的道德基底"),
         (175, "第九章 组织化的自我实现：个体化的悖论"), (192, "第十章 资本主义现代化的悖论：一个研究纲领"), (218, "第四部分 精神分析学的衍生"),
         (220, "第十一章 否定性的作用：对精神分析学的一个承认理论的修正"), (229, "第十二章 “我们”中的我：作为一种群体形成之驱动力的承认"),
         (247, "第十三章 前社会自我的诸面向：对乔尔·怀特布克的反驳"), (264, "第十四章 削弱现实的力量：安慰的世俗形式")]
_TD148 = _td148151([
    (12, "第一部分"), (12, "黑格尔主义的根基"), (14, "第一章"), (14, "从欲望到承认：黑格尔"), (14, "自我意识的基础"),
    (31, "第二章"), (31, "实现了自由的王国："), (31, "黑格尔的“法哲学”概念"), (46, "第二部分"), (46, "系统性的后果"),
    (48, "第三章"), (48, "正义的构造：论当代"), (48, "程序主义的限度"), (70, "第四章"), (70, "劳动与承认：一个再定义"),
    (91, "第五章"), (91, "作为意识形态的承认："), (91, "道德与权力间的关联"), (115, "第六章"), (115, "社会的解体：吕克·布尔当斯基和"), (115, "劳伦·泰弗诺的社会理论"),
    (138, "第七章"), (138, "作为社会研究的哲学："), (138, "戴维·米勒的正义理论"), (156, "第三部分"), (156, "社会的和理论的应用"),
    (158, "第八章"), (158, "国家间的承认："), (158, "论国际关系的道德基底"), (175, "第九章"), (175, "组织化的自我实现："), (175, "个体化的悖论"),
    (192, "第十章"), (192, "资本主义现代化的悖论："), (192, "一个研究纲领"), (218, "第四部分"), (218, "精神分析学的衍生"),
    (220, "第十一章"), (220, "否定性的作用：对精神分析学的"), (220, "一个承认理论的修正"), (229, "第十二章"), (229, "“我们”中的我：作为一种群体"), (229, "形成之驱动力的承认"),
    (247, "第十三章"), (247, "前社会自我的诸面向："), (247, "对乔尔·怀特布克的反驳"), (264, "第十四章"), (264, "削弱现实的力量："), (264, "安慰的世俗形式")])

_NF148 = _numfill148151(_N148, [(14, 28), (31, 42), (48, 63), (70, 86), (91, 110), (115, 134), (138, 152), (158, 171), (175, 188), (192, 212), (220, 226), (229, 243), (247, 260), (264, 270)], 200, 300)
_RH148 = [x for _, t in _C148 if t.startswith("第") and "章" in t[:5] for x in ("--run-head", t.replace(" ", "", 1))]

JOBS.update({
    "我们中的我·前言": (_N148, ["--quote-block", "--pages", "5-8", "--first", "前言", "--drop", r"^前言$", "--run-head", "前言", *_MK148151, "--circled-notes", "--drop", ONE]),
    "我们中的我": (_F148, ["--quote-block", "--pages", "12-271", "--skip-pages", _SK148, "--first", "第一部分 黑格尔主义的根基", *at(_C148), *_TD148,
        *_NF148,
        "--fold", SUBNUM,
        "--sub-at", "31|^一本书的背景$|一 本书的背景", "--sub-at", "32|^二文本的基础概念和架构$|二 文本的基础概念和架构", "--sub-at", "42|^三这部作品的影响$|三 这部作品的影响",
        "--drop-at", "193|^一$", "--sub-at", "193|^资本主义社会的规范性潜力$|一 资本主义社会的规范性潜力", "--sub-at", "195|^二社会民主主义时代的道德进步$|二 社会民主主义时代的道德进步",
        "--sub-at", "197|^三新自由主义革命$|三 新自由主义革命", "--sub-at", "200|^四论悖论的概念$|四 论悖论的概念", "--sub-at", "203|^五资本主义现代化的悖论$|五 资本主义现代化的悖论",
        "--run-head", "我们中的我：承认理论研究", *_RH148, *_MK148151, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 148, "title": "我们中的我：承认理论研究", "parts": ["我们中的我·前言", "我们中的我"], "author": "阿克塞尔·霍耐特（Axel Honneth）"})


# ---------- 149 人文学科与公共生活 ----------
_N149 = "149、人文学科与公共生活"
_F149 = _circ148151(_N149, 7, 129, 135, 148, splits=[(88, "威廉姆·杰尔马诺")], kx=1.3)
_C149 = [(7, "导论（彼得·布鲁克斯）"), (20, "日常，不敢相信（朱迪斯·巴特勒）"), (39, "第一部分 阅读伦理学存在吗？"), (47, "阅读伦理学（查尔斯·拉莫尔）"), (52, "第一部分 回应与讨论"),
         (67, "第二部分 阅读伦理学与职业"), (84, "第二部分 回应与讨论"), (97, "第三部分 人文学科与人权"), (103, "论人文学科与人权（保罗·W.卡恩）"), (109, "第三部分 回应与讨论"),
         (120, "总结讨论：人文学科与公共空间")]
_TD149 = _td148151([(7, "导论"), (7, "彼得·布鲁克斯"), (20, "日常，不敢相信"), (20, "朱迪斯·巴特勒"), (39, "第一部分"), (39, "阅读伦理学存在吗？"), (39, "伊莱恩·斯凯瑞"),
                    (47, "阅读伦理学"), (47, "查尔斯·拉莫尔"), (52, "回应与讨论"), (67, "第二部分"), (67, "阅读伦理学与职业"), (67, "帕特丽夏·威廉姆斯"), (75, "克服通往王国和命运的障碍：阅读伦理学和大学的管"),
                    (75, "理者"), (75, "拉尔夫·赫克斯特(与克雷格·巴克沃尔德）"), (84, "回应与讨论"), (97, "第三部分"), (97, "人文学科与人权"), (97, "乔纳森·李尔"), (103, "论人文学科与人权"),
                    (103, "保罗·W.卡恩"), (109, "回应与讨论"), (120, "总结讨论"), (120, "人文学科与公共空间"), (109, "人文主义的战术：人权与人文学科"), (112, "人文学科和人权的五个对应点")])
_S149 = []
for _p, _t in [(52, "奎迈·安东尼·阿皮亚"), (58, "德里克·阿特里奇"), (62, "讨论环节1：阅读伦理学"), (67, "高音谱号"), (69, "中音谱号"), (72, "低音谱号"), (72, "尾声"),
               (75, "挑战之一：合乎伦理之理解的认识论问题"), (77, "挑战之二：团体阅读（corporate reading）"), (79, "挑战之三：冲突的主旨，冲突的阅读技巧"), (80, "挑战之四：道德的勇气"),
               (81, "阅读中，不以结果评判手段"), (81, "重视团体阅读的挑战和人文学科的异质性"), (85, "迈克尔·罗斯"), (88, "威廉姆·杰尔马诺"),
               (92, "讨论环节2：阅读伦理学与职业"), (109, "金姆·莱恩·谢佩勒：人文主义的战术：人权与人文学科"), (112, "迪迪埃·法桑：人文学科和人权的五个对应点"), (114, "讨论环节3：人文学科与人权")]:
    _S149 += ["--sub-at", f"{_p}|^{_re148151.escape(_t.split('：', 1)[0] if _p in (109, 112) else _t).replace('（', '[（(]').replace('）', '[）)]')}$|{_t}"]

JOBS.update({
    "人文学科与公共生活": (_F149, ["--quote-block", "--pages", "7-129", "--first", "导论（彼得·布鲁克斯）", *at(_C149),
        "--bef", "39|^诗歌、伤害与阅读伦理学$|诗歌、伤害与阅读伦理学（伊莱恩·斯凯瑞）",
        "--bef", "67|^生与半熟$|生与半熟（帕特丽夏·威廉姆斯）", "--bef", "75|^克服通往王国和命运的障碍|克服通往王国和命运的障碍：阅读伦理学和大学的管理者（拉尔夫·赫克斯特、克雷格·巴克沃尔德）",
        "--bef", "97|^另一个人的呼告$|另一个人的呼告（乔纳森·李尔）",
        "--bef", "84|.|理查德·森尼特", "--fold", r"^理查德·森尼特$",
        *_TD149, "--drop-at", "75|^克服通往王国和命运的障碍.*$", *_S149, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 149, "title": "人文学科与公共生活", "parts": ["人文学科与公共生活"], "author": "彼得·布鲁克斯（Peter Brooks）、希拉里·杰维特（Hilary Jewett）"})

# ---------- 150 美国生活中的反智主义 ----------
_N150 = "150、美国生活中的反智主义"
_F150 = _circ148151(_N150, 7, 359, 364, 443, kx=1.3, retitle=[(52, "第三章福音派精神", "第三章 福音派精神"), (123, "第六章绅士的衰落", "第六章 绅士的衰落"), (194, "第九章商业与智识", "第九章 商业与智识")])
_P150 = [(8, "第一部分", "导论", "第一章", "我们时代的反智主义"), (27, None, None, "第二章", "论智识的不受欢迎"), (52, "第二部分", "内心的宗教", "第三章", "福音派精神"),
         (74, None, None, "第四章", "福音主义和信仰复兴派"), (103, None, None, "第五章", "反抗现代性"), (123, "第三部分", "民主政治", "第六章", "绅士的衰落"),
         (146, None, None, "第七章", "改革者的命运"), (166, None, None, "第八章", "专家的兴起"), (194, "第四部分", "实干文化", "第九章", "商业与智识"),
         (211, None, None, "第十章", "自立和信仰科技"), (227, None, None, "第十一章", "主题的变奏"), (247, "第五部分", "民主制的教育", "第十二章", "学校和教师"),
         (266, None, None, "第十三章", "适应生活之路"), (295, None, None, "第十四章", "儿童与世界"), (323, "第六部分", "结论", "第十五章", "知识分子：疏离与顺从")]
_C150, _B150, _D150 = [(7, "引言")], [], []
_CS150 = [x[0] for x in _P150]
for _p, _pn, _pt, _cn, _ct in _P150:
    if _pn:
        _C150.append((_p, f"{_pn} {_pt}"))
        _D150 += [(_p, _pn + _pt)]
    else:
        _C150.append((_p, f"{_cn} {_ct}"))
        _D150 += [(_p, _cn + _ct)]
_L150 = []
_NF150 = _numfill148151(_N150, [(a_, (_CS150[i_ + 1] - 1 if i_ + 1 < len(_CS150) else 359)) for i_, a_ in enumerate(_CS150)], log=_L150, first_gap=True)
JOBS.update({
    "美国生活中的反智主义": (_F150, ["--quote-block", "--pages", "7-359", "--first", "引言", *at(_C150), *_B150, *_td148151(_D150), *_NF150, "--heading", r"^(?:第[一二三四五六七八九十百零〇]+[章节回]?|[０-９0-9]{1,3}|[一二三四五六七八九十]+[、．.]|第[一二三四五六七八九十]+章.{1,25})$", "--fold", SUBNUM, *_MK148151, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 150, "title": "美国生活中的反智主义", "parts": ["美国生活中的反智主义"], "author": "理查德·霍夫施塔特（Richard Hofstadter）"})

# ---------- 151 关怀伦理与移情 ----------
_N151 = "151、关怀伦理与移情"
_F151 = _cut148151(_N151, [23, 38, 60, 81, 96, 125, 142, 166, 177], 1.55, 1.25)      # 扫描图只有 1099 宽：版面坐标放大，--quote-block 的缩进阈值才认得出块引文
_SK151 = _skip148151([(24, 25), (39, 40), (61, 67), (82, 84), (97, 99), (126, 133), (143, 145), (167, 171)])
_C151 = [(14, "导言"), (26, "第一章 基于移情的关怀"), (41, "第二章 我们帮助他人的义务"), (68, "第三章 义务论"), (85, "第四章 自主和移情"), (100, "第五章 关怀伦理 vs. 自由主义"),
         (134, "第六章 社会正义"), (146, "第七章 关怀和理性"), (172, "结语")]
_S151 = []
for _p, _n, _t in [(26, 1, "关怀的伦理"), (30, 2, "移情的本质"), (34, 3, "移情和堕胎的道德"), (41, 1, "即时性和距离"), (49, 2, "移情和义务的限制"), (68, 1, "移情与伤害"), (72, 2, "财产、承诺和诚实"),
                   (85, 1, "尊重"), (90, 2, "自主"), (100, 1, "定义问题"), (108, 2, "反对自由主义的论证"), (121, 3, "家长式作风"), (134, 1, "正义中的移情"), (137, 2, "分配正义"),
                   (147, 1, "道德必然是理性的吗？"), (152, 2, "实践理性诸观点"), (156, 3, "理性自利与工具理性"), (160, 4, "关怀与自利")]:
    _S151 += ["--sub-at", f"{_p}|^{_n}\\s*[.．]\\s*{_re148151.escape(_t).replace('？', '[？?]')}$|{_n}. {_t}"]
_RH151 = [x for t in ["关怀伦理与移情", "导言", "结语", "第一章基于移情的关怀", "第二章我们帮助他人的义务", "第三章义务论", "第四章自主和移情", "第五章关怀伦理vs.自由主义", "第六章社会正义", "第七章关怀和理性"]
          for x in ("--run-head", t)]
JOBS.update({
    "关怀伦理与移情·前言": (_N151, ["--pages", "8-9", "--first", "前言", "--drop", r"^前言$", "--run-head", "关怀伦理与移情", *_MK148151, "--drop", ONE]),
    "关怀伦理与移情": (_F151, ["--quote-block", "--pages", "14-177", "--skip-pages", _SK151, "--first", "导言", *at(_C151),
        *_td148151([(41, "我们帮助他人的义务"), (100, "关怀伦理vs.自由主义"), (100, "关怀伦理 vs.自由主义"), (100, "关怀伦理vs. 自由主义")]), *_S151,
        "--drop-at", r"22|^导言$", "--bef", "26|.|1. 关怀的伦理", "--bef", "68|.|1. 移情与伤害", "--fold", r"^\d\. \S.*$",
        *_RH151, *_MK148151, "--drop", ONE]),
})
RENWEN.append({"num": 151, "title": "关怀伦理与移情", "parts": ["关怀伦理与移情·前言", "关怀伦理与移情"], "author": "迈克尔·斯洛特（Michael Slote）"})
