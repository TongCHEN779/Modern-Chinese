# 《人文与社会译丛》133、134 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json133134
import re as _re133134
import shutil as _shutil133134
from pathlib import Path as _P133134


def _en134(raw):
    """134 号：全书尾注（p225-242，每章从 1 起，“N. 注文”）。正文里的标记是句末粘着的小数字（有的是 Unicode 上标），OCR 丢了一部分。
    按章顺序匹配：只接受该章注释里确有的编号、且编号单调递增（可跳过至多 6 个丢失的）；匹配上的改写成 (n)，注文改写成 (n)注文 并挪到该章末页，
    交给 --endnotes 挂接；丢了标记的注释不挂（宁缺勿错）。"""
    SUP = str.maketrans("¹²³⁴⁵⁶⁷⁸⁹⁰", "1234567890")
    pg, cur, order = {}, None, []
    for ln in raw:
        m = _re133134.match(r"^\[p(\d+)\]", ln)
        if m:
            cur = int(m.group(1)); pg[cur] = []; order.append(cur)
        elif cur is not None and ln.strip():
            pg[cur].append(ln.strip())
    starts = [15, 37, 65, 99, 133, 162, 185, 225]
    notes = {i: {} for i in range(7)}
    ci, last = -1, 0
    for p in range(225, 243):
        for l in pg.get(p, []):
            m = _re133134.match(r"^第(\d)章", l)
            if m and len(l) <= 30 and not _re133134.search(r"[。，]", l):
                ci, last = int(m.group(1)) - 1, 0
                continue
            if l in ("注释", "民族认同") or ci < 0:
                continue
            m = _re133134.match(r"^(\d{1,3})\s*[.．]\s*(.*)$", l)
            if m and last < int(m.group(1)) <= last + 6:
                last = int(m.group(1)); notes[ci][last] = m.group(2)
            elif last and not _re133134.fullmatch(r"\d{1,3}", l):
                notes[ci][last] += l
    CAND = _re133134.compile(r"(?<=[。！？”’）」，；：、])([0-9¹²³⁴⁵⁶⁷⁸⁹⁰]{1,3})\*?(?![0-9年月日世纪%％])")
    add = {}
    for ci in range(7):
        exp = [1]
        def rep(m, ci=ci, exp=exp):
            v = int(m.group(1).translate(SUP))
            if v in notes[ci] and exp[0] <= v <= exp[0] + 6:
                exp[0] = v + 1
                return f"({v})"
            return m.group(0)
        for p in range(starts[ci], starts[ci + 1]):
            pg[p] = [CAND.sub(rep, l) for l in pg.get(p, [])]
        add[starts[ci + 1] - 1] = [f"({k}){notes[ci].get(k, '')}" for k in range(1, max(notes[ci], default=0) + 1)]      # 编号缺口补空注，保证 --endnotes 要求的连续编号
    out = []
    for p in order:
        out.append(f"[p{p:04d}]")
        out.extend(pg[p])
        out.extend(add.get(p, []))
    return out


def _prep133134(folder, starts=(), bounds=(), fallback=None, target=1764, en=False, boxfix=None, zw=()):
    """两册扫描图都只有约 1100 像素宽（引文缩进阈值按约 1764 宽定的）：生成一份按比例放大了版面 x、y 坐标的副本 <文件夹>·x，任务改读副本。
    133 号每章末尾是尾注（“注释”标记行之后到下一章/部扉页之前），尾注的标记在扫描里已丢失，无法与正文挂接，副本的 full.txt 里把尾注行去掉：
    starts 是各章起页，bounds 是所有章/部起页（用来确定章尾）；fallback={章起页: 尾注首页} 用于没有“注释”标记行的章。
    返回 (副本文件夹名, 整页都是尾注因而要 --skip-pages 的页段串)"""
    src, dst = _P133134(ROOT + folder), _P133134(ROOT + folder + "·x")
    if not (src / "json").exists() or not (src / "full.txt").exists():
        return folder + "·x", ""
    (dst / "json").mkdir(parents=True, exist_ok=True)
    raw = (src / "full.txt").read_text(encoding="utf8").split("\n")
    if en:
        raw = _en134(raw)
    if zw:      # kawabata_stage 按“行首 8 个字”全书通用地匹配引文块：个别正文行与别处引文块的行首 8 字相同会被整段误当引文。在这些行的第 2 字后插一个零宽空格（U+200B）使键值不同（build 时须去掉 U+200B）
        cur_, out_ = None, []
        for ln in raw:
            m = _re133134.match(r"^\[p(\d+)\]", ln)
            if m:
                cur_ = int(m.group(1))
            elif (cur_, len(ln.strip())) in zw:
                ln = ln.lstrip()[:2] + "\u200b" + ln.lstrip()[2:]
            out_.append(ln)
        raw = out_
    skip = []
    if starts:
        bs = sorted(set(bounds) | set(starts))
        cur, notes, out, pagelines = None, False, [], {}
        chap_of = {}
        for p in range(1, 2000):
            c = [s for s in starts if s <= p and not any(b > s and b <= p for b in bs)]
            chap_of[p] = c[0] if c else None
        keep_by_page = {}
        for ln in raw:
            m = _re133134.match(r"^\[p(\d+)\]", ln)
            if m:
                cur = int(m.group(1))
                c = chap_of.get(cur)
                if c is not None and cur == c:
                    notes = False
                if c is None:
                    notes = False
                keep_by_page[cur] = 0
                out.append(ln)
                continue
            c = chap_of.get(cur)
            if c is not None and not notes:
                s = ln.strip()
                if (len(s) <= 22 and s.endswith("注释")) or (fallback and c in fallback and cur >= fallback[c] and _re133134.match(r"^0*1\s*[.．]", s)):
                    notes = True
                    continue
            if notes:
                continue
            if ln.strip():
                keep_by_page[cur] = keep_by_page.get(cur, 0) + 1
            out.append(ln)
        (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
        emptied = sorted(p for p, n in keep_by_page.items() if n == 0 and chap_of.get(p) is not None and any(p > s for s in starts if s == chap_of[p]))
        # 压缩成页段
        segs, a = [], None
        for p in emptied:
            if a is None:
                a = b_ = p
            elif p == b_ + 1:
                b_ = p
            else:
                segs.append((a, b_)); a = b_ = p
        if a is not None:
            segs.append((a, b_))
        skip = [f"{x}-{y}" for x, y in segs]
    else:
        (dst / "full.txt").write_text("\n".join(raw), encoding="utf8")
    for f in (src / "json").iterdir():
        g = dst / "json" / f.name
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime:
            continue
        j = _json133134.load(open(f, encoding="utf8"))
        if boxfix and int(f.stem[1:]) in boxfix:      # 版面坐标订正：p91 一个列表项（编号短行）的末行因悬挂缩进被误当作引文块首行，把它的左缘移回正文左缘
            for y0_, y1_, x_ in boxfix[int(f.stem[1:])]:
                j["boxes"] = [[x_, b[1], max(b[2], x_ + 1), b[3]] if y0_ <= b[1] <= y1_ else b for b in j["boxes"]]
        k = target / j["W"]
        j["boxes"] = [[v * k for v in b] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * k)
        _json133134.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x", ",".join(skip)


# ---- 133、16和17世纪英格兰大众信仰研究（基思·托马斯《宗教与魔法的衰落》）----
_C133 = [(27, "第一章 大环境"), (53, "第二章 中世纪教会的巫术"), (87, "第三章 宗教改革的影响"), (124, "第四章 天命"), (171, "第五章 祈祷与预言"), (221, "第六章 宗教与大众"),
         (255, "第七章 巫术疗法"), (302, "第八章 术士与大众巫术"), (356, "第九章 巫术与宗教"), (393, "第十章 占星术：实践与范围"), (446, "第十一章 占星术：其社会与知识的作用"),
         (492, "第十二章 占星术与宗教"), (533, "第十三章 古代预言"), (595, "第十四章 英格兰的妖术：罪行及其历史"), (640, "第十五章 妖术与宗教"), (684, "第十六章 妖巫的诞生"),
         (726, "第十七章 妖术及其社会环境"), (771, "第十八章 妖术的衰落"), (791, "第十九章 幽灵与妖仙"), (828, "第二十章 时节与预兆"), (849, "第二十一章 若干相互关系"), (862, "第二十二章 巫术的衰落")]
_P133 = [(51, "宗教"), (253, "巫术"), (391, "占星术"), (531, "往昔的魅力"), (593, "妖术"), (789, "共生的信仰"), (847, "尾声")]
_F133, _SK133 = _prep133134("133、16和17世纪英格兰大众信仰研究", zw={(53, 19), (698, 202)}, starts=[p for p, _ in _C133], bounds=[p for p, _ in _P133] + [897], fallback={771: 784})
# 注：序曲（p25）的页眉行等由 --first 序曲 + 丢弃“序曲”行处理；第一章紧接其后
_H133 = []
for _p133134, _t133134 in _C133:
    _H133 += ["--run-head", _t133134.replace(" ", "")]
_ORPH133 = r"(?<=[。！？”）」；])\d{1,3}(?![\d年月日世纪%％])=>"      # 句末粘着的脚注上标号（尾注标记已无法与注释对上，只清孤立的数字）

JOBS.update({
    "16和17世纪英格兰大众信仰研究·前言": (_F133, ["--quote-block", "--pages", "9-14", "--first", "前言", *at([(12, "致谢"), (14, "参考文献说明")]), "--drop", r"^前言$", "--drop", ONE]),
    "16和17世纪英格兰大众信仰研究": (_F133, ["--quote-block", "--pages", "25-896", "--skip-pages", ",".join(x for x in ["26-26", "52-52", "252-252", "254-254", "390-392", "532-532", "594-594", "790-790", "848-848", _SK133] if x),
        "--first", "序曲", *at(sorted([(25, "序曲")] + _C133 + _P133)), *_H133, "--drop", r"^序曲$", "--fix", _ORPH133,
        "--fix", r"^([一二三四五六七八九])(?!十)([^。，；：！？、“”《》（）()\s]{2,16})$=>\1 \2",      # 小题的序号与题名在 OCR 里粘在一起：“一祈祷”→“一 祈祷”
        "--sub-at", r"256|^魔咒师与术士$|一 魔咒师与术士", "--sub-at", r"447|^求知欲$|一 求知欲",      # 第七、十一章首个小题的序号“一”在 OCR 里丢了（题名在版面上就是小题）
        "--drop-at", r"357|^一$", "--sub-at", r"357|^宗教与巫术的对抗$|一 宗教与巫术的对抗", "--sub-at", r"620|^附录一“妖术”一词的含义$|附录一 “妖术”一词的含义", "--drop-at", r"373|^五$", "--drop-at", r"863|^三$",      # 第九章小题“一”与题名分行；两处脚注号残行
        "--drop", r"^[一二三四五六七八九]?十[一二三四五六七八九]?$", "--mid-sub", "--mid-rel", "--drop", ONE]),
})

# ---- 134、民族认同 ----
_C134 = [(11, "导论"), (15, "第1章 民族认同与其他认同"), (37, "第2章 民族认同的族裔基础"), (65, "第3章 民族的兴起"), (99, "第4章 民族主义与文化认同"),
         (133, "第5章 民族是被设计出来的吗？"), (162, "第6章 分离主义与多元民族主义"), (185, "第7章 超越民族认同？")]
_SUB134 = []
for _p133134, _t133134 in [(24, "“民族”认同的要素"), (48, "族裔变迁、消亡与存续"), (59, "“核心族群”与民族形成"), (66, "民族先于民族主义？"), (87, "“垂直”族群与方言动员"), (100, "民族主义：意识形态、语言、情感"),
                           (112, "1. 领土民族主义"), (113, "2. 族裔民族主义"), (146, "民族是被“发明”的吗？"), (154, "知识阶层的“公民民族”"), (216, "超越民族的民族主义？")]:
    _SUB134 += ["--sub-at", f"{_p133134}|^{_re133134.escape(_t133134).replace(chr(92) + ' ', chr(92) + 's*')}$|{_t133134}"]
_DAT134 = []      # 章题第二行（> 8 字，--at 丢不掉）
for _p133134, _t133134 in _C134[1:]:
    _DAT134 += ["--drop-at", f"{_p133134}|^{_re133134.escape(_t133134.split(' ', 1)[1])}$"]
_F134, _ = _prep133134("134、民族认同", en=True, boxfix={91: [(490, 500, 55)]})
JOBS.update({
    "民族认同": (_F134, ["--quote-block", "--pages", "11-224", "--first", "导论", *at(_C134[1:]),
        "--run-head", "民族认同", *sum([["--run-head", t.replace(" ", "")] for _, t in _C134[1:]], []), "--drop", r"^导论$", "--drop", r"^四十六$", "--fix", r"日X$=>日", "--mid-sub", "--mid-rel", *_SUB134, *_DAT134, "--endnotes", "--circled-notes", "--drop", ONE]),
})

RENWEN.extend([
    {"num": 133, "title": "16和17世纪英格兰大众信仰研究", "parts": ["16和17世纪英格兰大众信仰研究·前言", "16和17世纪英格兰大众信仰研究"], "author": "基思·托马斯（Keith Thomas）"},
    {"num": 134, "title": "民族认同", "parts": ["民族认同"], "author": "安东尼·D.史密斯（Anthony D. Smith）"},
])
