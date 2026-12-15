import json as _json2123
import re as _re2123


def _qprep2123(j, st):
    """21 号的块引文是整块左缩进约两字（首行不比续行更深，有的整页都是引文）：按版面找连续 ≥2 行、左缘比版心缩进 50~78、除末行外都写满版心的块，
    把块内每一行再右移 50（成为深缩进行，--quote-block 才逐行认得）；整页都是引文的页（前页引文未完、本页无正文）用前页版心与右缘推算版心。
    kawabata_stage 要有 ≥4 行顶格正文才定得出版心：不足的页补几个看不见的占位框（文字为 xxxxxxxx，对不上任何正文）。返回改动行数；st 在页间传递"""
    import statistics as _st
    from collections import Counter as _C
    T, B = j["texts"], j["boxes"]
    f = j["W"] / 1111      # 版面坐标相对 1111 宽扫描的倍数（下面的像素阈值都按 1111 宽定，乘 f）
    idx = sorted((i for i in range(len(T)) if len(T[i].strip()) >= 8 and 90 * f < B[i][1] < 1480 * j["H"] / 1596), key=lambda i: B[i][1])
    n = len(idx)
    if n < 6:
        st["open"] = False
        return 0, False
    cl = _C(round(B[i][0] / (6 * f)) * (6 * f) for i in idx)
    cand = [x for x, c in cl.items() if c >= 3]
    Lm = min(cand) if cand else min(cl)
    R = _st.median(sorted(B[i][2] for i in idx if len(T[i].strip()) >= 24)[-max(3, n // 3):])
    if st.get("open") and st.get("Lm") is not None:
        est = st["Lm"] + (R - st["R"])
        if 45 * f <= Lm - est <= 85 * f:
            Lm = est
    ind = lambda i: Lm + 50 * f <= B[i][0] <= Lm + 78 * f
    full = lambda i: B[i][2] >= R - 40 * f
    k, ch, runs = 0, 0, []
    while k < n:
        if ind(idx[k]) and k + 1 < n and ind(idx[k + 1]) and full(idx[k]):
            e = k
            while e + 1 < n and ind(idx[e + 1]) and full(idx[e]):
                e += 1
            runs.append((k, e))
            for m in range(k, e + 1):
                B[idx[m]][0] += 50 * f
                ch += 1
            k = e + 1
        else:
            k += 1
    allb = sorted((i for i in range(len(T)) if len(T[i].strip()) >= 2 and not T[i].strip().isdigit() and 90 * f < B[i][1] < 1480 * j["H"] / 1596), key=lambda i: B[i][1])
    pos = {b_: q for q, b_ in enumerate(allb)}
    rid = {idx[m] for a_, e_ in runs for m in range(a_, e_ + 1)}
    for q in range(1, len(allb)):      # 块里的短行（<8 字，没进 idx）：紧接在块内一行之后、同样缩进（块末行，或块内一段的末行）
        nb, pv = allb[q], allb[q - 1]
        if pv in rid and nb not in rid and len(T[nb].strip()) < 8 and Lm + 50 * f <= B[nb][0] <= Lm + 78 * f and B[nb][1] - B[pv][1] <= 70 * f and B[nb][2] < R - 60 * f:
            B[nb][0] += 50 * f
            ch += 1
            st.setdefault("tails", []).append((j["page"], T[pv].strip(), T[nb].strip()))
    if st.get("open") and not (runs and runs[0][0] == 0):      # 上页引文在页底未完：本页最上面一行若是缩进的短行（块末行），也是引文
        top = sorted((i for i in range(len(T)) if len(T[i].strip()) >= 2 and not T[i].strip().isdigit() and 90 < B[i][1] < 1480 * j["H"] / 1596), key=lambda i: B[i][1])
        if top and Lm + 50 * f <= B[top[0]][0] <= Lm + 78 * f and B[top[0]][2] < R - 60 * f:
            B[top[0]][0] += 50 * f
            ch += 1
    inrun = {m for a_, e_ in runs for m in range(a_, e_ + 1)}
    k = 0      # 居中的诗行块（≥3 行、左缘对齐、深缩进、窄）：居中的行被 kawabata_stage 当标题；左移 80 使其偏离版心中线又不超过缩进上限
    while k < n:
        e = k
        while e + 1 < n and k not in inrun and e + 1 not in inrun and B[idx[e]][0] >= Lm + 130 * f and B[idx[e + 1]][0] >= Lm + 130 * f and abs(B[idx[e + 1]][0] - B[idx[k]][0]) <= 10 * f \
                and B[idx[e + 1]][1] - B[idx[e]][1] <= 80 * f and B[idx[e]][2] - B[idx[e]][0] < 0.7 * (R - Lm) and B[idx[e + 1]][2] - B[idx[e + 1]][0] < 0.7 * (R - Lm):
            e += 1
        if e - k >= 2:
            for m in range(k, e + 1):
                B[idx[m]][0] -= 80 * f
                B[idx[m]][2] -= 80 * f
                ch += 1
        k = e + 1
    body = sum(1 for m in range(n) if m not in inrun and Lm - 12 * f <= B[idx[m]][0] <= Lm + 24 * f and B[idx[m]][2] - B[idx[m]][0] > 450 * f)
    st["Lm"], st["R"] = Lm, R
    st["open"] = bool(runs) and runs[-1][1] >= n - 1 - sum(1 for m in range(n) if B[idx[m]][1] > 1262 * f and m not in inrun)
    return ch, bool(runs) and body < 4, Lm, R, max(5, ch // 2 + 3)


def _ymap2123(y):
    """页面正文区原来延伸到 y≈1380~1400（按 1111 宽计），而 kawabata_stage 只看 300<y<2000 的行（按 1764 宽放大后）：把 y 压进这个范围（保持顺序）"""
    return 310 + (y - 150) * 1.34


def _scaled2123(folder, target=1764, qshift=False, ymap=False):
    """21、22 号扫描图只有 1111 像素宽，--quote-block 的缩进阈值按约 1764 宽定的：生成按比例放大版面坐标的副本（<文件夹>·x）；
    qshift：先按版面修正整块缩进的引文（见 _qprep2123）；ymap：压缩 y 坐标（见 _ymap2123）"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·x")
    if not (src / "json").exists():
        return folder + "·x"
    (dst / "json").mkdir(parents=True, exist_ok=True)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < (src / "full.txt").stat().st_mtime:
        shutil.copyfile(src / "full.txt", dst / "full.txt")
    me = _P("/Users/tchen/Documents/Github/Modern-Chinese/tools/renwen_jobs_21_23.py").stat().st_mtime
    files = sorted((f for f in (src / "json").iterdir() if f.suffix == ".json"), key=lambda f: f.name)
    if all((dst / "json" / f.name).exists() and (dst / "json" / f.name).stat().st_mtime >= max(f.stat().st_mtime, me) for f in files):
        return folder + "·x"
    st = {}
    for f in files:
        j = _json2123.load(open(f, encoding="utf8"))
        dummy = None
        if qshift:
            r = _qprep2123(j, st)
            if len(r) == 5 and r[1]:
                dummy = r[2:]
        k = target / j["W"]
        ff = j["W"] / 1111
        j["boxes"] = [[b[0] * k, (_ymap2123(b[1] / ff) if ymap else b[1] * k), b[2] * k, (_ymap2123(b[3] / ff) if ymap else b[3] * k)] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * k)
        if dummy:
            Lm, R, nd = dummy
            hs = sorted(b[3] - b[1] for b in j["boxes"])
            h = hs[len(hs) // 2]
            for q in range(nd):
                y = 1950 + q * 40 / nd
                j["texts"].append("xxxxxxxx")
                j["scores"].append(1.0)
                j["boxes"].append([Lm * k, y, R * k, y + h])
        _json2123.dump(j, open(dst / "json" / f.name, "w", encoding="utf8"), ensure_ascii=False)
    if st.get("tails"):      # 块末的短行（如 2~5 字）OCR 单独成行：并回上一行，否则它凑不到 6 字、认不成引文
        ft = (dst / "full.txt").read_text(encoding="utf8").split("\n")
        cur = None
        tl = {}
        for pg_, a_, b_ in st["tails"]:
            tl.setdefault(pg_, []).append((a_, b_))
        out = []
        for l in ft:
            m = _re2123.match(r"^\[p(\d+)\]$", l.strip())
            if m:
                cur = int(m.group(1))
            if cur in tl and out and l.strip() == tl[cur][0][1] and out[-1].strip().endswith(tl[cur][0][0][-6:]):
                out[-1] = out[-1].rstrip() + l.strip()
                tl[cur].pop(0)
                if not tl[cur]:
                    del tl[cur]
                continue
            out.append(l)
        (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + "·x"


def _subat2123(folder, a, b, rx, norm=lambda t: _re2123.sub(r"\s+", "", t)):
    """在页 a~b 里找整行匹配 rx 的短行，生成 --sub-at 参数（小题写成去掉空白后的文字）；只在本机读 full.txt，不输出正文"""
    import os
    f = ROOT + folder + "/full.txt"
    if not os.path.exists(f):
        return []
    out, pg = [], None
    for l in open(f, encoding="utf8").read().split("\n"):
        m = _re2123.match(r"^\[p(\d+)\]$", l.strip())
        if m:
            pg = int(m.group(1))
        elif pg is not None and a <= pg <= b and _re2123.fullmatch(rx, l.strip()) and len(l.strip()) <= 20:
            out += ["--sub-at", f"{pg}|^{_re2123.escape(l.strip())}$|{norm(l.strip())}"]
    return out


_T22 = "两次俄国革命 20世纪30年代的牛津 卡尔·马克思：我的第一次接受委托 维也纳小组 阿赫马托娃和帕斯捷尔纳克 奥斯威辛的发现 哲学家还是思想史家？ 没有哲学家的哲学？ 列奥·施特劳斯的“魔眼” 关于文化的差异 文化相对主义和人权 两种自由概念 关于多元论的争论 理想的追求 马基雅维里：政治的自律性 国家与托马斯·霍布斯 斯宾诺莎和一元论 维柯或一种新科学 关于汉娜·阿伦特 身为今日之犹太人 赫尔德和社会观 接受委托或候车 德国人的耻辱感 赫尔德、民族主义和犹太复国主义 18世纪的相对主义 道德与宗教 休谟和英国哲学 人权 威尔第、斯特拉文斯基、瓦格纳 摩西·赫斯：犹太复国主义者 马克思和19世纪的社会主义运动 斯蒂芬·斯彭德：60年的友谊 哲学的目标 多元论与民主 平等和自由 牛津哲学和实证主义 19世纪的俄国思想 涅恰耶夫和虚无主义 屠格涅夫 陀思妥耶夫斯基 赫尔岑 知识分子和知识阶层 1848年 从帕斯捷尔纳克到布罗茨基 丘吉尔、魏茨曼和尼赫鲁 乔治·索雷尔和伯纳德·拉扎尔".split()


def _toc2123(folder, a, b, titles, thr=0.7):
    """按目录小标题逐个在页 a~b 的短行里找最相近的整行（OCR 小错、阿拉伯/汉字数字之别都容忍），生成 --sub-at 参数（小题取正文里该行的文字）；只在本机读 full.txt，不输出正文"""
    import difflib
    import os
    f = ROOT + folder + "/full.txt"
    if not os.path.exists(f):
        return []
    pages, pg = {}, None
    for l in open(f, encoding="utf8").read().split("\n"):
        m = _re2123.match(r"^\[p(\d+)\]$", l.strip())
        if m:
            pg = int(m.group(1))
        elif pg is not None and a <= pg <= b and l.strip():
            pages.setdefault(pg, []).append(l.strip())
    nm = lambda x: _re2123.sub(r"[\s·“”\"：:？?，、]", "", x)
    out = []
    for t in titles:
        best = (0, None, None)
        for pg, ls in pages.items():
            for l in ls:
                if len(l) <= len(t) + 8:
                    r = difflib.SequenceMatcher(None, nm(l), nm(t)).ratio()
                    if r > best[0]:
                        best = (r, pg, l)
        if best[0] >= thr:
            out += ["--sub-at", f"{best[1]}|^{_re2123.escape(best[2])}$|{best[2]}"]
    return out


def _side2123(folder, a, b):
    """左缘竖排的丛书/书名边栏（OCR 成零碎的字：级、会新讲、六 …）：按版面找出 x1<140、高大于宽 1.5 倍的框，生成 --drop-at；只在本机读 json，不输出正文"""
    import os
    out = []
    for pg in range(a, b + 1):
        f = f"{ROOT}{folder}/json/p{pg:04d}.json"
        if not os.path.exists(f):
            continue
        j = _json2123.load(open(f, encoding="utf8"))
        for bx, t in zip(j["boxes"], j["texts"]):
            t = t.strip()
            if t and bx[2] < 140 and (bx[3] - bx[1]) > 1.5 * (bx[2] - bx[0]) and not t.isdigit():
                out += ["--drop-at", f"{pg}|^{_re2123.escape(t)}$"]
    return out


_F21 = _scaled2123("21、自由史论", qshift=True, ymap=True)
_C21 = [(17, "第一部分 自由史"), (19, "一 古代自由史"), (43, "二 基督教自由史"), (68, "三 欧洲民主政治史"), (101, "第二部分 英美的自由传统"), (103, "四 清教革命"), (113, "五 辉格党的兴起"), (124, "六 英国革命"), (136, "七 汉诺威嗣位"),
        (148, "八 论英吉利共和国"), (152, "九 论伯克"), (159, "十 对18世纪观念的反叛"), (166, "十一 违反自由精神的自由主义"), (170, "十二 麦考莱与辉格党理论的两个传统"), (175, "十三 利物浦伯爵的平庸"), (177, "十四 女王日志"),
        (181, "十五 妥协是政治的灵魂"), (199, "十六 殖民地"), (212, "十七 美国革命"), (221, "十八 美国的影响"), (238, "十九 论汉密尔顿"), (241, "二十 美国革命的政治原因"), (291, "二十一 美国内战的历史地位"), (308, "二十二 美国内战记"),
        (390, "二十三 阿克顿—李将军通信"), (397, "二十四 奴隶制与自由"), (401, "二十五 分离运动作为英国自由主义的阶段"), (403, "二十六 内战史评论"), (406, "二十七 美国的媒体、大学与国会"), (418, "二十八 美国英语"),
        (424, "二十九 公正对待保守主义"), (437, "第三部分 自由与现代民族国家"), (439, "三十 民族性"), (466, "三十一 加富尔"), (496, "三十二 意大利的宪政精神"), (504, "三十三 普鲁士改革与日耳曼政治传统"),
        (515, "三十四 从保守的自由主义观点看"), (555, "三十五 官僚主义与两种政治思维")]

_H21 = []
for _p2123, _t2123 in _C21:
    if not _t2123.startswith("第"):
        _n2123, _x2123 = _t2123.split(" ", 1)
        _H21 += ["--run-head", f"{_n2123}、{_x2123}", "--run-head", _x2123]

JOBS.update({
    "自由史论·前言": (_F21, ["--quote-block", "--pages", "6-14", "--first", "前言", "--circled-notes", "--drop", r"^前言$", "--drop", ONE]),
    "自由史论": (_F21, ["--quote-block", "--pages", "17-570", "--first", "第一部分 自由史", "--drop-at", r"437|^自由与现代民族国家$",
        *at([x for x in _C21 if x[0] != 308]), "--bef", "308|^1861年3月$|二十二 美国内战记", *_H21,
        *[x for _p in (473, 485, 495) for x in ("--drop-at", rf"{_p}|^高尔$")], *[x for _p in (483, 491) for x in ("--drop-at", rf"{_p}|^加尔$")],
        "--drop-at", r"291|^二十一、美国内战的历史地位$", "--drop-at", r"27|^、中代门山史$", "--drop-at", r"511|^上售1革与日曼政治传统$", "--drop-at", r"523|^保等的出义观点看$",
        *_subat2123(_F21, 308, 390, r"18\d\d\s*年\s*\d{1,2}\s*月"), "--sub-at", "308|^美国北部联盟$|美国北部联盟", "--sub-at", "383|^北美各州$|北美各州", "--sub-at", "528|^意大利革命$|意大利革命", "--sub-at", "515|^1860年7月，议会改革$|1860年7月，议会改革", "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE, "--drop", r"^\d{1,3}$"]),
})
_F22 = _scaled2123("22、伯林谈话录")
_C22 = [(14, "第一次对话 从波罗的海到泰晤士河"), (60, "第二次对话 现代政治学的诞生"), (100, "第三次对话 政治思想：时间的检验"), (136, "第四次对话 自由哲学"), (160, "第五次对话 个人印象")]

JOBS.update({
    "伯林谈话录·序": (_F22, ["--quote-block", "--pages", "6-10", "--first", "序", "--circled-notes", "--drop", r"^序$", "--drop", ONE]),
    "伯林谈话录": (_F22, ["--quote-block", "--pages", "14-198", "--first", "第一次对话 从波罗的海到泰晤士河", *at(_C22[1:]),
        "--drop-at", r"14|^(?:第一次对话|从波罗的海到泰晤士河)$", "--drop-at", r"60|^现代政治学的诞生$", "--drop-at", r"100|^政治思想[：:]时间的检验$", "--drop-at", r"136|^自由哲学$", "--drop-at", r"160|^个人印象$",
        *_toc2123(_F22, 14, 198, _T22), "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE, "--drop", r"^\d{1,3}$"]),
})
_F23 = _scaled2123("23、阶级斗争：工业社会新讲", target=1764, qshift=True, ymap=True)
_C23 = [(18, "第一讲 回顾与展望"), (29, "第二讲 马克思主义的阶级概念"), (43, "第三讲 阶级的两个定义"), (56, "第四讲 定义、调查、问题"), (69, "第五讲 资本主义社会中的阶级"), (82, "第六讲 阶级利益和阶级斗争"),
        (94, "第七讲 苏联社会中的阶级关系"), (107, "第八讲 从社会阶级到政权"), (119, "第九讲 分离的领导者和统一的领导者"), (130, "第十讲 对领导阶级的比较"), (143, "第十一讲 社会发展趋向"),
        (155, "第十二讲 从阶级斗争到既满意又争论"), (167, "第十三讲 客观区分、社会差别、阶级意识"), (179, "第十四讲 阶级和社会流动"), (195, "第十五讲 从社会流动到人才流动"),
        (208, "第十六讲 展望西方各类领导"), (221, "第十七讲 评苏联式制度的变化"), (233, "第十八讲 展望苏联各类领导"), (246, "第十九讲 结论"), (260, "附录")]
_X23 = []
for _p2123, _t2123 in _C23:
    if _t2123.startswith("第"):
        _n2123, _x2123 = _t2123.split(" ", 1)
        _X23 += ["--drop-at", rf"{_p2123}|^(?:{_n2123}|{_x2123})$", "--run-head", _n2123 + _x2123]

JOBS.update({
    "阶级斗争·前言": (_F23, ["--quote-block", "--pages", "7-13", "--first", "前言", "--circled-notes", "--drop", r"^前言$", "--drop", ONE]),
    "阶级斗争": (_F23, ["--quote-block", "--pages", "18-266", "--first", "第一讲 回顾与展望", *at(_C23[1:]), *_X23, "--drop-at", r"246|^结论$", "--drop-at", r"260|^附录$", *_side2123("23、阶级斗争：工业社会新讲", 18, 266), "--skip-pages", "190-190", "--drop", r"^(?:阶级今一|[」「]业社新计车内止|[一二三四五六七八九十])$",
        *[x for _p in (191, 192) for x in ("--drop-at", rf"{_p}|^(?!.*[。！？]$).{{1,16}}$")],
        "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE, "--drop", r"^\d{1,3}$"]),
})
RENWEN.append({"num": 23, "title": "阶级斗争：工业社会新讲", "parts": ["阶级斗争·前言", "阶级斗争"], "author": "雷蒙·阿隆（Raymond Aron）"})
RENWEN.append({"num": 22, "title": "伯林谈话录", "parts": ["伯林谈话录·序", "伯林谈话录"], "author": "拉明·贾汉贝格鲁（Ramin Jahanbegloo）"})
RENWEN.append({"num": 21, "title": "自由史论", "parts": ["自由史论·前言", "自由史论"], "author": "约翰·阿克顿（John Acton）"})
