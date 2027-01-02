# 人文与社会译丛 152、153、155、156（没有 154）（exec 在 mingzhu_jobs 的命名空间里）

import re as _re152
import json as _json152
import re as _re152b
import shutil as _shutil152
from pathlib import Path as _P152


def _enmove152(folder, secs, na, nb, tag="n", kx=1.0, repl=()):
    """全书后置尾注、编号贯穿全书（不按章重编）：kawabata_stage 的 --endnotes 只认“每节自 [1] 起”。这里在 mingzhu/src 下另存一份副本 <文件夹>·tag
    （不动原始 OCR 数据）：正文页按 secs=[(首页,末页)…] 排列，各节的尾注（按正文里 [n] 标记出现的先后分到各节）挪到该节末页之后，并按节重编为 [1]、[2]…
    （repl=[(旧页码, 整行正则, 新文字)]：副本里把某页的整行改写，如孤立的罗马数字小节号“II”——kawabata_stage 会把 1~3 位的字母数字短行当杂符丢掉。正文标记同步重编；对不上注的标记改成全角［n］，免得误挂）。kx≠1 时副本里的版面 x 坐标同时按 kx 放大（--quote-block 的缩进阈值按约 1700 宽、首行缩进 >150 定，本书块引文首行只缩进约 125）。返回 (副本文件夹名, 旧页码→新页码函数, 统计信息)。src 未生成时原样返回。只在本机处理，不输出正文。"""
    src, dst = _P152(ROOT + folder), _P152(ROOT + folder + "·" + tag)
    ident = lambda q: q
    if not (src / "full.txt").exists() or not (src / "json").exists():
        return folder, ident, {}
    pg, cur = {}, None      # 同 kawabata_stage.read_pages：full.txt 缺的页退回读 json
    for line in (src / "full.txt").read_text(encoding="utf8").split("\n"):
        m = _re152b.match(r"^\[p(\d+)\]\s*(.*)$", line)
        if m:
            cur = int(m.group(1))
            pg[cur] = []
            if m.group(2).strip():
                pg[cur].append(m.group(2).strip())
        elif cur is not None and line.strip():
            pg[cur].append(line.strip())
    for f in sorted((src / "json").iterdir()):
        q = int(f.stem[1:])
        if not pg.get(q):
            jj = _json152.load(open(f, encoding="utf8"))
            v = [t.strip() for t in jj.get("texts", []) if t.strip() and not _re152b.fullmatch(r"[\d\s\-—·.]*", t.strip())]
            if v:
                pg[q] = v
    # 正文标记：[12]、丢了左括号的 12]、紧跟句读的数字（OCR 常把上标号识成这样）；按出现顺序要求单调递增才算，免得把年份、数目当标记
    MK = _re152b.compile(r"[\[［〔]\s*(\d{1,3})\s*[\]］〕]?|(?<![\d\[［〔])(\d{1,3})[\]］〕]|(?<=[。，；：！？”’）)])(\d{1,3})(?![\d年月日世纪岁%号章页卷节篇.])|(?<![\d.\-—·])(\d{1,3})(?![\d.年月日世纪岁%号章页卷节篇])")
    NP = _re152b.compile(r"^\s*[.．·]?\s*[\[\(［〔]\s*(\d{1,3})\s*[\]\)］〕]")
    # 1) 尾注：行首 [n]（容忍前面的句点、右括号缺失；n 比上一条大 1~12）起一条；行中遇到“恰好下一号”的 [n+1] 时切开（OCR 把相邻两条并成一行）；其余行并入上一条
    notes, last = [], 0
    for q in range(na, nb + 1):
        for l in pg.get(q, []):
            while l.strip():
                m = NP.match(l)
                if m and last < int(m.group(1)) <= last + 12 and (last or int(m.group(1)) == 1):
                    last = int(m.group(1))
                    notes.append([last, []])
                elif not notes:
                    break
                cut = None
                if notes:
                    m2 = _re152b.search(r"[\[［〔]\s*%d\s*[\]］〕]" % (last + 1), l[1:])
                    if m2 and not (m and m.start() == 0 and m.end() >= m2.start() + 1):
                        cut = m2.start() + 1
                if cut:
                    notes[-1][1].append((q, l[:cut]))
                    l = l[cut:]
                    continue
                notes[-1][1].append((q, l))
                break
    # 2) 正文里的 [n] 标记：按出现顺序，n 在“上一个标记+1 ~ +3”内的才算
    exp, acc, first = 1, set(), [None] * len(secs)
    for si, (lo, hi) in enumerate(secs):
        for q in range(lo, hi + 1):
            for li, l in enumerate(pg.get(q, [])):
                for m in MK.finditer(l):
                    n = int(m.group(1) or m.group(2) or m.group(3) or m.group(4))
                    if (exp <= n <= exp + 12) if not m.group(4) else (n == exp):
                        acc.add((q, li, m.start()))
                        if first[si] is None:
                            first[si] = n
                        exp = n + 1
    # 3) 各节分到的注：[该节首个标记号, 下一节首个标记号)
    elig = [i for i in range(len(secs)) if first[i] is not None]
    sec_notes = [[] for _ in secs]
    for n, rows in notes:
        k = elig[0] if elig else 0
        for i in elig:
            if i == elig[0] or first[i] <= n:
                k = i
        sec_notes[k].append((n, rows))
    maps = [{n: i + 1 for i, (n, _) in enumerate(sn)} for sn in sec_notes]
    # 4) 新页码与输出
    new, order, npg = {}, [], 0
    for si, (lo, hi) in enumerate(secs):
        for q in range(lo, hi + 1):
            if q not in pg:
                continue
            npg += 1
            new[q] = npg
            lines = []
            for li, l in enumerate(pg[q]):
                for rq, rrx, rnew in repl:
                    if rq == q and _re152b.fullmatch(rrx, l.strip()):
                        l = rnew
                ms = [m for m in MK.finditer(l) if (q, li, m.start()) in acc]
                for m in reversed(ms):
                    n = int(m.group(1) or m.group(2) or m.group(3) or m.group(4))
                    rep = f"[{maps[si][n]}]" if n in maps[si] else f"［{n}］"
                    l = l[:m.start()] + rep + l[m.end():]
                lines.append(l)
            order.append((npg, q, lines))
        bypage, k = {}, 0
        for i, (n, rows) in enumerate(sec_notes[si]):
            for j, (qq, l) in enumerate(rows):
                if j == 0:
                    l = NP.sub(f"[{i + 1}]", l, count=1)
                bypage.setdefault(qq, []).append(l)
        for qq in sorted(bypage):
            npg += 1
            order.append((npg, qq, bypage[qq]))
    stamp = max((src / "full.txt").stat().st_mtime, _P152(__file__).with_name("renwen_jobs_152_156.py").stat().st_mtime)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < stamp:
        if dst.exists():
            _shutil152.rmtree(dst)
        (dst / "json").mkdir(parents=True)
        out = []
        for nn, q, lines in order:
            out.append(f"[p{nn:04d}]\n" + "\n".join(lines) + "\n")
            f = src / "json" / f"p{q:04d}.json"
            if f.exists():
                j = _json152.load(open(f, encoding="utf8"))
                j["page"] = nn
                if kx != 1.0:
                    j["boxes"] = [[b[0] * kx, b[1], b[2] * kx, b[3]] for b in j["boxes"]]
                    j["W"] = round(j["W"] * kx)
                _json152.dump(j, open(dst / "json" / f"p{nn:04d}.json", "w", encoding="utf8"), ensure_ascii=False)
        (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    info = {"notes": len(notes), "markers": len(acc), "markers_per_sec": [sum(1 for (q, _, _) in acc if lo <= q <= hi) for lo, hi in secs], "per_sec": [len(x) for x in sec_notes], "first": first, "pages": npg}
    return folder + "·" + tag, (lambda q: new.get(q, q)), info


def _first152(folder, page, idx, n=8):
    """版面上自上而下第 idx 个文本框的首 n 字，生成整行起首的正则（只在本机读 json，不输出正文）；json 读不到时返回 None"""
    try:
        j = _json152.load(open(f"{ROOT}{folder}/json/p{page:04d}.json", encoding="utf8"))
    except Exception:
        return None
    bs = sorted(zip(j["boxes"], j["texts"]), key=lambda z: z[0][1])
    return "^" + _re152.escape(bs[idx][1].strip()[:n])


def _at152(M, lst):
    return at([(M(p), t) for p, t in lst])


def _pa152(M, opt, spec):
    """'页|…' 形参数，把页码换成副本里的新页码"""
    p, rest = spec.split("|", 1)
    return [opt, f"{M(int(p))}|{rest}"]




def _sa152(page, title, rx=None):
    """按目次逐个小标题：该页整行匹配（容忍引号、顿号等标点的 OCR 异体、行尾脚注号）"""
    r = _re152.escape(rx or title)
    for a, b in (("“", "[“\"]"), ("”", "[”\"]"), ("：", "[：:]"), ("？", "[？?]"), ("，", "[，,]"), ("、", "[、,，]")):
        r = r.replace(a, b)
    return ["--sub-at", f"{page}|^{r}[①-⑩\\d]*$|{title}"]


# ---------- 152 形象与象征（伊利亚德）----------
_SECS152 = [(8, 9), (10, 22), (23, 44), (45, 75), (76, 100), (101, 116), (117, 135)]
_F152, _M152, _I152 = _enmove152("152、形象与象征", _SECS152, 136, 161)
_C152 = [(10, "前言"), (23, "第一章 “中心”的象征"), (45, "第二章 印度教中时间和永恒的象征"), (76, "第三章 “束缚之神”与结的象征"), (101, "第四章 贝壳的象征"), (117, "第五章 象征与历史")]
_S152 = []
for _p152, _t152 in [(34, "“中心”的象征"), (41, "“中心”的构建"), (51, "关于“瑜伽”的学说"), (59, "“对时间的恐惧”"), (64, "“破壳的卵”"), (71, "“逃离时间”的方法"),
                     (82, "古印度的“束缚之神”"), (85, "色雷斯人、日耳曼人、高加索人"), (95, "“有限处境”的象征意义"), (117, "洗礼、大洪水与水的象征")]:
    _S152 += _sa152(_M152(_p152), _t152)
_X152 = _first152("152、形象与象征", 101, 3)      # 第四章首页：“月亮与水”是第四个以前的短行，会被 --at 当作标题碎片丢掉，改用 --bef + --fold 补成小题
_D152 = [*(_pa152(_M152, "--bef", f"101|{_X152}|月亮与水") + ["--fold", r"^月亮与水$"] if _X152 else []), *_pa152(_M152, "--drop-at", "8|^序言$"),
         *_pa152(_M152, "--drop-at", "45|^(?:第二章|印度教中时间和永恒的|象征)$"), *_pa152(_M152, "--drop-at", "76|^(?:第三章|“束缚之神”与结的象|征)$")]

JOBS.update({
    "形象与象征": (_F152, ["--quote-block", "--pages", f"1-{_I152.get('pages', 999)}", "--first", "序言", *_at152(_M152, _C152), *_D152, *_S152,
                         "--mid-sub", "--mid-rel", "--endnotes", "--drop", ONE]),
})
RENWEN.append({"num": 152, "title": "形象与象征", "parts": ["形象与象征"], "author": "米尔恰·伊利亚德（Mircea Eliade）"})


# ---------- 153 艾希曼审判（利普斯塔特）----------
# 章只有“第一章”之类的序号，无题名（目次亦然）；尾注贯穿全书编号（p146-164），块引文首行缩进约 125，副本里 x 放大 1.6 倍
_SECS153 = [(6, 7), (8, 18), (19, 28), (29, 39), (40, 50), (51, 79), (80, 103), (104, 128), (129, 137), (138, 143), (144, 145)]
_F153, _M153, _I153 = _enmove152("153、艾希曼审判", _SECS153, 146, 164, kx=1.6)
_C153 = [(8, "导言"), (19, "第一章"), (29, "第二章"), (40, "第三章"), (51, "第四章"), (80, "第五章"), (104, "第六章"), (129, "结语"), (138, "大事年表"), (144, "致谢")]
JOBS.update({
    "艾希曼审判": (_F153, ["--quote-block", "--pages", f"1-{_I153.get('pages', 999)}", "--first", "题献", *_at152(_M153, _C153), *_pa152(_M153, "--drop-at", "6|^题献$"),
                        # 扫描件里夹带“松鼠读西游”的推广：p23、p111 整页是广告；p50、p79、p117 有零散的水印框；p1-15 页脚有一行加微信的广告
                        "--skip-pages", f"{_M153(23)}-{_M153(23)},{_M153(111)}-{_M153(111)}", "--drop", r"^加微信songshutaoshu.*$",
                        *_pa152(_M153, "--drop-at", "50|^(?:关注公众号|“松鼠读西游”|回复“1”|领取付费资源)$"), *_pa152(_M153, "--drop-at", "79|^(?:松鼠读西游|关注微信公众号|回复“1”领取付费资源)$"),
                        *_pa152(_M153, "--drop-at", "117|^(?:关注公众号“松鼠读西游”|回复“1”令|领取付费资源)$"),
                        "--mid-sub", "--mid-rel", "--endnotes", "--drop", ONE]),
})
RENWEN.append({"num": 153, "title": "艾希曼审判", "parts": ["艾希曼审判"], "author": "德博拉·E.利普斯塔特（Deborah E. Lipstadt）"})


# ---------- 155 文化绝望的政治（斯特恩）----------
# 三部分、十四章、结语；部题与首章题同页（p26、p88、p142）：部题作 --at，章题用 --bef 补；各章首页的章题行（“第N章题名”连写成一行）、部题行用 --drop-at 去掉。
# 尾注贯穿全书编号（p251-324，约 760 条）；块引文首行缩进约 125，副本里 x 放大 1.6 倍。参考文献（p220-250）不收。
_D155 = "155、文化绝望的政治：日耳曼意识形态崛起研究"
_SECS155 = [(9, 10), (11, 25), (26, 43), (44, 49), (50, 60), (61, 72), (73, 79), (80, 87), (88, 100), (101, 113), (114, 123), (124, 141), (142, 155), (156, 166),
            (167, 182), (183, 198), (199, 217), (218, 219)]
_RP155 = [(11, "[工I1Ⅰ]", "一"), (14, "[IⅡ][IlⅡ1]?", "二"), (20, "[IⅢ][IlⅢ1]{1,2}", "三"), (199, "[I1Ⅰ工]", "一"), (204, "[IⅡ][IlⅡ1]?", "二"), (212, "[IⅢ][IlⅢ1]{1,2}", "三")]      # 前言、结语里的罗马数字小节号，副本里改写成汉字数字
_F155, _M155, _I155 = _enmove152(_D155, _SECS155, 251, 324, kx=1.6, repl=_RP155)
_C155 = [(11, "前言"), (26, "第一部分 保罗·德·拉加德和一种日耳曼宗教"), (44, "第二章 反现代性的理想主义"), (50, "第三章 日耳曼宗教"), (61, "第四章 日耳曼民族"), (73, "第五章 德国教育的腐败"),
         (80, "第六章 被铭记的先知"), (88, "第二部分 尤利乌斯·朗本与日耳曼非理性主义"), (101, "第八章 艺术与反抗现代性"), (114, "第九章 艺术、政治与英雄人物"), (124, "第十章 朗本与19世纪90年代危机"),
         (142, "第三部分 默勒·范登布鲁克和第三帝国"), (156, "第十二章 美学家的政治转向"), (167, "第十三章 右翼的良知"), (183, "第十四章 走向第三帝国"), (199, "结语 从理想主义到虚无主义"), (218, "致谢")]
_X155 = []
for _p155, _t155, _i155 in [(26, "第一章 作为学者的批评家", 3), (88, "第七章 作为失败者的批评家", 2), (142, "第十一章 作为流亡者的批评家", 2)]:
    _rx155 = _first152(_D155, _p155, _i155)
    if _rx155:
        _X155 += _pa152(_M155, "--bef", f"{_p155}|{_rx155}|{_t155}")
_DR155 = []
for _p155 in [26, 44, 50, 61, 73, 80, 88, 101, 114, 124, 142, 156, 167, 183]:      # 章题（含部题的前后两行）
    _DR155 += _pa152(_M155, "--drop-at", f"{_p155}|^第[一二三四五六七八九十]+[章部分]{{1,2}}.{{0,24}}$")
for _p155, _rx155 in [(26, "种日耳曼宗教"), (88, "曼非理性主义"), (142, "三帝国"), (199, "结语.{0,20}"), (9, "1974年平装本序")]:
    _DR155 += _pa152(_M155, "--drop-at", f"{_p155}|^{_rx155}$")
_SU155 = []
for _p155, _rx155, _t155 in _RP155:
    _SU155 += _pa152(_M155, "--sub-at", f"{_p155}|^{_t155}$|{_t155}")
JOBS.update({
    "文化绝望的政治": (_F155, ["--quote-block", "--pages", f"1-{_I155.get('pages', 999)}", "--first", "1974年平装本序", *_at152(_M155, _C155), *_X155, *_DR155, *_SU155,
                          "--mid-sub", "--mid-rel", "--endnotes", "--header-min", "12", "--drop", ONE]),
})
RENWEN.append({"num": 155, "title": "文化绝望的政治：日耳曼意识形态崛起研究", "parts": ["文化绝望的政治"], "author": "弗里茨·R.斯特恩（Fritz R. Stern）"})


# ---------- 156 休谟的人生智慧（巴吉尼）----------
# 电子书版式：正文左缘约 215，段首缩进约 80；块引文各行都缩进约 80（不像别的册只缩首行），续行不缩的是普通段。副本 <文件夹>·q 里把识别出的引文块几何改成 stage 认得的样子
# （首行缩进 >150、续行缩进 60~130）；只在 mingzhu/src 下另存，不动原始 OCR 数据。正文里的【n】是尾注号，但全书没有可对上的注释文本，用 --fix 去掉。
def _quote156(folder="156、休谟的人生智慧", lo=7, hi=248):
    import statistics
    src, dst = _P152(ROOT + folder), _P152(ROOT + folder + "·q")
    if not (src / "full.txt").exists() or not (src / "json").exists():
        return folder
    stamp = max((src / "full.txt").stat().st_mtime, _P152(__file__).with_name("renwen_jobs_152_156.py").stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + "·q"
    if dst.exists():
        _shutil152.rmtree(dst)
    (dst / "json").mkdir(parents=True)
    _shutil152.copyfile(src / "full.txt", dst / "full.txt")
    for f in sorted((src / "json").iterdir()):
        j = _json152.load(open(f, encoding="utf8"))
        q = int(f.stem[1:])
        if lo <= q <= hi:
            rows = sorted(range(len(j["boxes"])), key=lambda i: j["boxes"][i][1])
            body = [i for i in rows if 300 < j["boxes"][i][1] < 2050 and len(j["texts"][i].strip()) >= 6]
            long_ = [i for i in body if len(j["texts"][i].strip()) >= 20]
            if len(long_) >= 6:
                L = statistics.median(sorted(j["boxes"][i][0] for i in long_)[: max(3, len(long_) // 2)])
                R = statistics.median(j["boxes"][i][2] for i in long_)
                band = lambda i: L + 60 <= j["boxes"][i][0] <= L + 100
                full = lambda i: j["boxes"][i][2] >= R - 70
                k = 0
                while k < len(body):
                    if band(body[k]):
                        run = [body[k]]
                        while not full_end(j, run[-1], R) and k + len(run) < len(body) and band(body[k + len(run)]):
                            run.append(body[k + len(run)])
                        if len(run) >= 2:
                            for n, i in enumerate(run):
                                b = j["boxes"][i]
                                b[0] = L + (200 if n == 0 else 70)
                        k += len(run)
                    else:
                        k += 1
        _json152.dump(j, open(dst / "json" / f.name, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·q"


def full_end(j, i, R):
    """（156 用）这一行写满了版心？没写满就是块引文的末行"""
    return j["boxes"][i][2] < R - 70


_D156 = "156、休谟的人生智慧"
_F156 = _quote156(_D156)
_C156 = [(13, "第一章 一位思想家的根基"), (38, "第二章 自然的智慧"), (82, "第三章 成功的意义"), (128, "第四章 保持我们的人性"), (169, "第五章 孜孜以求"), (198, "第六章 向死而生"),
         (226, "致谢"), (227, "附录 源自休谟的格言和箴言")]
_S156 = []
for _p156, _t156 in [(13, "从洛锡安起步"), (18, "对大学的质疑"), (25, "危机和顿悟"), (30, "失败的商人"), (40, "到达拉弗莱什"), (51, "论神迹"), (56, "伊旺多"), (60, "《人性论》"), (68, "理性"), (75, "印象和观念"),
                     (82, "一出版即成死胎的作品"), (92, "居中之位"), (99, "捆束理论"), (107, "回到爱丁堡"), (127, "藏品"), (128, "巴黎的呼唤"), (134, "好人大卫"), (139, "心理学家"),
                     (161, "外交生活"), (165, "再见"), (192, "正义"), (198, "伊壁鸠鲁的猪"), (202, "休谟最后的家"), (215, "迷人的品格")]:
    _S156 += _sa152(_p156, _t156)
_S156 += ["--sub-at", "117|^哲学家的终结[?？]$|哲学家的终结？"]
JOBS.update({
    "休谟的人生智慧": (_F156, ["--quote-block", "--pages", "7-248", "--first", "引言 一枚深藏于苏格兰的宝石", *at(_C156), *_S156,
                          "--drop-at", "7|^(?:引言|一枚深藏于苏格兰的宝石)$", "--drop-at", "227|^(?:附录|源自休谟的格言和箴言)$", "--drop-at", "199|^(?:牛犊头汤|羊肉汤)$", "--drop-at", "203|^(?:NORTH|ST\\. ?DAVID STREET)$", "--drop-at", "151|^二$",
                          "--drop-figs", r"^图\s*\d+", "--fix", r"【\d{1,3}】=>", "--mid-sub", "--mid-rel", "--drop", ONE]),
})
RENWEN.append({"num": 156, "title": "休谟的人生智慧", "parts": ["休谟的人生智慧"], "author": "朱利安·巴吉尼（Julian Baggini）"})
