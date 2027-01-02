import json as _json8991
import re as _re8991

_CIRC8991 = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _prep8991(folder, rules, suffix="·p", affine=None, numnotes=None, strip=None):
    """版面上的章题大字行、图（含图注）会干扰引文块的版面判定：生成一份去掉这些框的副本（<文件夹>·p；未改动的页是指向原文件的符号链接，原始数据不动）。
    rules: {页: [(y下限, y上限)…]}，框的纵向中心落在范围内就删；affine: {页: (旧左缘, 新左缘, 比例)} 把整页偏移的页拉回常规版心；
    numnotes: (起页, 止页)：该页范围里脚注号是普通阿拉伯数字（正文行尾粘着“1”、页脚行以“1 ”起首）时，按页内出现顺序改成①②…，供 --circled-notes 识别
    （只在本机处理 json 与 full.txt，不输出正文）"""
    import os
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + suffix)
    if not (src / "json").exists():
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    affine = affine or {}
    rules = dict(rules)
    for pg in affine:
        rules.setdefault(pg, [])
    _gone, _mk, _fn, _sub = {}, {}, {}, {}
    for f in (src / "json").iterdir():
        g = dst / "json" / f.name
        pg = int(f.stem[1:])
        j = _json8991.load(open(f, encoding="utf8")) if (pg in rules or numnotes or strip) else None
        if j is not None and pg in rules:
            keep = [i for i, b in enumerate(j["boxes"]) if not any(lo <= (b[1] + b[3]) / 2 <= hi for lo, hi in rules[pg])]
            _gone[pg] = {t.strip() for i, t in enumerate(j["texts"]) if i not in keep}
        if j is not None and numnotes and numnotes[0] <= pg <= numnotes[1]:
            H = j["H"]
            T, Bx = j["texts"], j["boxes"]
            mk, fn = [], []
            for i, (t, b) in enumerate(zip(T, Bx)):
                t = t.strip()
                if _re8991.fullmatch(r"\d{1,3}", t) and 0.1 * H < b[1] < 0.9 * H and i > 0:
                    pt = T[i - 1].strip()
                    if pt and not _re8991.fullmatch(r"\d{1,3}", pt) and abs((Bx[i - 1][1] + Bx[i - 1][3]) / 2 - (b[1] + b[3]) / 2) < 60:
                        mk.append((pt[-4:], t))
                elif _re8991.search(r"[。！？”’）」』；：，、…—.)]\d{1,2}$", t) and 0.1 * H < b[1] < 0.9 * H:      # 行尾粘着的脚注号
                    _mt = _re8991.search(r"(.{1,4})(\d{1,2})$", t)
                    mk.append((_mt.group(1), _mt.group(2)))
                elif _re8991.match(r"\d{1,3}\s+\S", t) and b[1] > 0.55 * H:
                    fn.append(_re8991.match(r"\d{1,3}\s+", t).group(0).strip())
            _mk[pg], _fn[pg] = (mk[:len(fn)] if fn else []), fn      # 页上没有页脚注的“标记”不转（会成为没有注文的悬空锚点）
        if j is not None and strip and strip[0] <= pg <= strip[1]:      # 粘在行首/行尾的罗马页码、句末脚注号：本机按版面框找出来，在 full.txt 对应处删掉
            subs = []
            for t in j["texts"]:
                t = t.strip()
                m = _re8991.search(r"(.{1,4}?)\s*((?<![A-Za-z])[ivxl]{1,7})$", t)
                if m and _re8991.search(r"[\u4e00-\u9fff。，]", t) and len(t) > 8:
                    subs.append((_re8991.escape(m.group(1)) + r"\s*" + m.group(2) + r"(?![A-Za-z])", m.group(1)))
                m = _re8991.match(r"([ivxl]{1,7})\s+(.{1,4})", t)
                if m and len(t) > 8 and _re8991.search(r"[\u4e00-\u9fff]", t):
                    subs.append((m.group(1) + r"\s+" + _re8991.escape(m.group(2)), m.group(2)))
                m = _re8991.search(r"([。！？”’）」』；])(\d{1,3})$", t)
                if m and len(t) > 8:
                    subs.append((_re8991.escape(t[max(0, m.start() - 3):m.end() - len(m.group(2))]) + m.group(2) + r"(?!\d)", t[max(0, m.start() - 3):m.end() - len(m.group(2))]))
            _sub[pg] = subs
        if g.exists() or g.is_symlink():
            g.unlink()
        if pg not in rules:
            os.symlink(os.path.realpath(f), g)
            continue
        if pg in affine:      # 整页偏移/放大的页（版心不合其他页）
            _a, _b, _k = affine[pg]
            j["boxes"] = [[_b + (x - _a) * _k if i in (0, 2) else x for i, x in enumerate(bx)] for bx in j["boxes"]]
        n0 = len(j["texts"])
        for k in list(j):
            if isinstance(j[k], list) and len(j[k]) == n0:
                j[k] = [j[k][i] for i in keep]
        _json8991.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    _txt = (src / "full.txt").read_text(encoding="utf8").split("\n")
    _out, _cur, _fi, _nk, _pend = [], None, 0, 0, []
    for _l in _txt:
        _m = _re8991.fullmatch(r"\[p(\d{4})\]", _l.strip())
        if _m:
            _cur = int(_m.group(1))
            _fi = 0
            _nk = 0
            _pend = list(_mk.get(_cur, []))
            _out.append(_l)
            continue
        if _cur in _gone and (_l.strip() in _gone[_cur] or (_re8991.fullmatch(r"[一二三四五六七八九十]{1,3}", _l.strip()) and any(x.isdigit() for x in _gone[_cur]))):      # mingzhu_clean 把孤立的章序号数字改成了汉字数字
            continue
        if strip and _cur is not None and strip[0] <= _cur <= strip[1] and _re8991.search(r"[\u4e00-\u9fff]", _l):
            if _cur <= 46:      # 前言部分：粘在行中的罗马页码
                _l = _re8991.sub(r"(?<=[^\sA-Za-z])[ivxl]{2,7}(?=[^A-Za-z]|$)", "", _l)
            elif not _re8991.match(r"\d{1,3}\s*[.．]", _l):      # 正文：句末标点后粘着的脚注号（本书的脚注号只剩数字、锚点已丢）
                _l = _re8991.sub(r"(?<=[。！？”’）」』；])\d{1,3}(?![\d年月日号%世纪])", "", _l)
        if _cur in _sub:
            for _rx, _rp in list(_sub[_cur]):
                _l2 = _re8991.sub(_rx, lambda m, r=_rp: r, _l, count=1)
                if _l2 != _l:
                    _l = _l2
                    _sub[_cur].remove((_rx, _rp))
        if numnotes and _cur in _mk and _re8991.fullmatch(r"\d{1,2}", _l.strip()) and _out and not _re8991.fullmatch(r"\[p\d{4}\]", _out[-1].strip()):      # 脚注号单独成行：并回上一行行尾
            _hit = next((_it for _it in _pend if _it[1] == _l.strip() and _out[-1].rstrip().endswith(_it[0])), None)
            if _hit and _nk < len(_CIRC8991):
                _out[-1] = _out[-1].rstrip() + _CIRC8991[_nk]
                _nk += 1
                _pend.remove(_hit)
                continue
        if numnotes and _cur in _mk:
            for _it in list(_pend):      # 正文行尾（或行中）的脚注号：按页内顺序改成①②…
                tail, d = _it
                _mm = _re8991.search(_re8991.escape(tail) + r"\s*" + d + r"(?!\d)", _l) if tail else None
                if _mm and _nk < len(_CIRC8991):
                    _l = _l[:_mm.start()] + tail + _CIRC8991[_nk] + _l[_mm.end():]
                    _nk += 1
                    _pend.remove(_it)
            _mf = _re8991.match(r"(\d{1,3})\s+(?=\S)", _l)
            if _mf and _fn.get(_cur) and _mf.group(1) in _fn[_cur] and _fi < len(_CIRC8991):
                _l = _CIRC8991[_fi] + _l[_mf.end():]
                _fi += 1
        _out.append(_l)
    (dst / "full.txt").write_text("\n".join(_out), encoding="utf8")
    return folder + suffix


def _suba8991(folder, page, idx, strip_tail=r"\d+$"):
    """版面上居中的大字小标题，但太长/带引号不便手写：按版面框序号取出该行文字，生成 --sub-at 参数（只在本机读 json，不输出正文）"""
    j = _json8991.load(open(f"{ROOT}{folder}/json/p{page:04d}.json", encoding="utf8"))
    t = j["texts"][idx].strip()
    return ["--sub-at", f"{page}|^{_re8991.escape(t)}$|{t}"]


def _headsub8991(folder, a, b, skip=(), maxlen=24):
    """左缘顶格、与正文同号、独占一行（或两行）、无句末标点、下一行是缩进的段首行的短行，是小标题（本书没有大字小标题）：
    按版面生成 --sub-at（两行的标题，第二行 --drop-at）。只在本机读 json，不输出正文。返回 (参数, 个数)"""
    out, n = [], 0
    end = _re8991.compile(r"[。！？”’）」』；：，、…—.)\d]$")
    for pg in range(a, b + 1):
        if pg in skip:
            continue
        try:
            j = _json8991.load(open(f"{ROOT}{folder}/json/p{pg:04d}.json", encoding="utf8"))
        except Exception:
            continue
        T, B = [t.strip() for t in j["texts"]], j["boxes"]
        v = [bx for t, bx in zip(T, B) if 300 < bx[1] < 2200 and bx[2] - bx[0] > 700 and len(t) >= 6]
        if len(v) < 8:
            continue
        ls = sorted(bx[0] for bx in v)
        L = next((x for x in ls if sum(1 for y in ls if x - 12 <= y <= x + 24) >= 4), ls[0])
        R = sorted(bx[2] for bx in v)[len(v) // 2]
        hs = sorted(bx[3] - bx[1] for bx in v)
        med = hs[len(hs) // 2]
        def head(i):
            return 0 <= i < len(T) and 4 <= len(T[i]) and not end.search(T[i]) and abs(B[i][0] - L) <= 22 and B[i][2] < R - 250 and 300 < B[i][1] < 2200 \
                and not _re8991.search(r"[A-Za-z]", T[i]) and abs((B[i][3] - B[i][1]) - med) <= 0.2 * med
        def indented(i):
            return 0 <= i < len(T) and B[i][0] - L > 50 and len(T[i]) >= 8
        for i in range(1, len(T) - 1):
            if len(T[i]) > maxlen or not head(i):
                continue
            prev_ok = i <= 1 or end.search(T[i - 1]) is not None or T[i - 1][-1:] in "。！？”’）」』；" or B[i - 1][1] < 300
            if indented(i + 1) and prev_ok:
                out += ["--sub-at", f"{pg}|^{_re8991.escape(T[i])}$|{T[i]}"]
                n += 1
            elif head(i + 1) and len(T[i + 1]) <= 16 and indented(i + 2) and prev_ok and len(T[i]) + len(T[i + 1]) <= 32:
                out += ["--sub-at", f"{pg}|^{_re8991.escape(T[i])}$|{T[i]}{T[i + 1]}", "--drop-at", f"{pg}|^{_re8991.escape(T[i + 1])}$"]
                n += 1
    return out, n


# 《人文与社会译丛》89、90、91 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
_C91 = [(13, "第一部分 自然"), (15, "第一章 阿拉斯加的希什马廖夫村"), (35, "第二章 变暖的天气"), (42, "第三章 冰川之下"), (58, "第四章 蝴蝶和蟾蜍"), (75, "第二部分 人类"), (77, "第五章 阿卡德诅咒"),
        (98, "第六章 漂浮的房子"), (106, "第七章 一切如常"), (117, "第八章 京都之后"), (132, "第九章 佛蒙特州的伯林顿"), (139, "第十章 人类世的人类"), (144, "后记（06年版）"), (150, "后记（09年版）")]
_R91 = {}
for _p8991 in (15, 35, 42, 58, 77, 98, 106, 117, 132, 139, 144, 150):
    _R91[_p8991] = [(600, 1000)]      # 章题大字
_R91.update({30: [(1000, 1350)], 41: [(480, 1545)], 47: [(420, 1600)], 67: [(670, 1500)], 85: [(440, 2230)], 103: [(1080, 2330)], 110: [(660, 1750)]})      # 图与图注
_F91 = _prep8991("91、灾异手记：人类、自然和气候变化", _R91, affine={78: (268, 186, 0.978)})
_D91 = []
for _p8991, _rx8991 in [(13, "第一部分|自然"), (75, "第二部分|人类")]:
    _D91 += ["--drop-at", rf"{_p8991}|^(?:{_rx8991})$"]
_RH91 = []
for _p8991, _t8991 in _C91:
    if _t8991.startswith("第") and "章" in _t8991[:4]:
        _RH91 += ["--run-head", _t8991.replace(" ", "")]

JOBS.update({
    "灾异手记·序言": (_F91, ["--quote-block", "--pages", "9-12", "--first", "序言", "--run-head", "序言", "--run-head", "灾异手记", "--circled-notes", "--drop", r"^[序言]$", "--drop", r"^[o!]?\d{2,4}[|!]?$", "--drop", ONE]),
    "灾异手记": (_F91, ["--quote-block", "--pages", "13-155", "--first", "第一部分 自然", *at(_C91), *_D91, *_RH91,
        "--run-head", "灾异手记", "--run-head", "后记(06年版)", "--run-head", "后记(09年版)", "--circled-notes", "--drop", r"^[o!]?\d{2,4}[|!]?$", "--drop", ONE]),
})
RENWEN.append({"num": 91, "title": "灾异手记：人类、自然和气候变化", "parts": ["灾异手记·序言", "灾异手记"], "author": "伊丽莎白·科尔伯特（Elizabeth Kolbert）"})

_C90 = [(46, "第一部分 民族主义的长弧"), (48, "1 民族主义、认同与序列逻辑"), (70, "2 复制品、光晕和晚近的民族主义想象"), (85, "3 远距民族主义"),
        (108, "第二部分 东南亚：国别研究"), (110, "4 黑暗之时和光明之时"), (148, "5 专业梦想"), (182, "6 雅加达鞋里的沙子"), (192, "7 撤退症状"), (239, "8 现代暹罗的谋杀与演进"),
        (260, "9 菲律宾的地方巨头民主制"), (306, "10 第一个菲律宾人"), (316, "11 难以想象"),
        (354, "第三部分 东南亚：比较研究"), (356, "12 东南亚的选举"), (379, "13 共产主义之后的激进主义"), (395, "14 各寻生路"), (418, "15 多数族群和少数族群"),
        (434, "第四部分 所遗何物？"), (436, "16 倒霉的国家"), (472, "17 民族之善")]
_R90 = {p: [(550, 1000)] for p, t in _C90 if not t.startswith("第")}
_R90.update({96: [(1190, 1480)], 198: [(1500, 2150)], 199: [(1650, 2100)], 202: [(1080, 1650)], 206: [(1500, 2150)], 207: [(440, 1850)], 208: [(430, 1950)], 210: [(1000, 1560)], 214: [(1150, 1500)], 220: [(1730, 2200)]})      # 表格（只剩零散数字）
_F90 = _prep8991("90、比较的幽灵：民族主义、东南亚与世界", _R90, numnotes=(9, 482))
_D90 = ["--drop-at", r"14|^比较的幽灵$", "--sub-at", "16|^“东南亚”的诸起源$|“东南亚”的诸起源", "--sub-at", "33|^东南亚：作为一个政治集团？$|东南亚：作为一个政治集团？",
        "--sub-at", "283|^费迪南德·马科斯：最高巨头$|费迪南德·马科斯：最高巨头", "--sub-at", "356|^通论$|通论", *_suba8991("90、比较的幽灵：民族主义、东南亚与世界", 28, 8), "--sub-at", "293|^借势“人民权力革命”$|借势“人民权力革命”", "--sub-at", r"320|^.{1,6}[(（]Demodernization[)）]$|去现代化（Demodernization）"]
for _p8991, _rx8991 in [(46, "第一部分|民族主义的长弧"), (108, "第二部分|东南亚：国别研究"), (354, "第三部分|东南亚：比较研究"), (434, "第四部分|所遗何物？")]:
    _D90 += ["--drop-at", rf"{_p8991}|^(?:{_rx8991})$"]

JOBS.update({
    "比较的幽灵·前言": (_F90, ["--quote-block", "--pages", "9-11", "--first", "题记", "--at", "10:致谢", "--run-head", "致谢", "--circled-notes", "--drop", r"^[o!]?\d{2,4}[|!]?$", "--drop", ONE]),
    "比较的幽灵": (_F90, ["--quote-block", "--pages", "14-482", "--first", "导言", *at(_C90), *_D90, "--run-head", "比较的幽灵", "--run-head", "导言", "--mid-sub", "--mid-rel",
        "--circled-notes", "--drop", r"^[o!]?\d{2,4}[|!]?$", "--drop", ONE]),
})
RENWEN.append({"num": 90, "title": "比较的幽灵：民族主义、东南亚与世界", "parts": ["比较的幽灵·前言", "比较的幽灵"], "author": "本尼迪克特·安德森（Benedict Anderson）"})

_C89 = [(49, "总论 资本主义精神与批判的作用"), (109, "第一部分 一种新意识形态型构的出现"), (111, "第一章 20世纪90年代的管理语言"), (163, "第二章 项目型城市的形成"),
        (237, "第二部分 资本主义的转型与批判的中立化"), (239, "第三章 1968年：资本主义的危机与复兴"), (298, "第四章 拆除工作世界"), (366, "第五章 破坏工作世界的防卫"),
        (449, "第三部分 资本主义的新精神与批判的新形式"), (451, "第六章 社会批判的复兴"), (537, "第七章 艺术批判的检验"), (610, "结论 批判的力量"), (660, "后记 社会学对宿命论")]
_R89 = {p: [(550, 1000)] for p in (7, 28, 32, 49, 111, 163, 239, 298, 366, 451, 537, 610, 660, 669)}
_R89.update({172: [(1780, 2370)], 173: [(860, 1720)], 180: [(570, 1510)], 201: [(1670, 2250)]})      # 表格（只剩零散词语、数字）
_F89 = _prep8991("89、资本主义的新精神", _R89, strip=(7, 671))
_D89 = []
for _p8991, _rx8991 in [(109, "第一部分|一种新意识形态型构的出现"), (237, "第二部分|资本主义的转型与批判的中立化"), (449, "第三部分|资本主义的新精神与批判的新形式")]:
    _D89 += ["--drop-at", rf"{_p8991}|^(?:{_rx8991})$"]
_SA89 = [*_suba8991("89、资本主义的新精神", 119, 1), *_suba8991("89、资本主义的新精神", 618, 1), "--fix", r"^注释：$=>注释", "--sub", r"^注释$"]
_HS89, _N89 = _headsub8991("89、资本主义的新精神", 49, 666, skip=range(172, 183))
_RH89 = []
for _t8991 in ["总论资本主义精神与批判的作用", "第一章20世纪90年代的管理语言", "第二章项目型城市的形成", "第三章1968年资本主义的危机与复兴", "第四章拆除工作世界", "第五章破坏工作世界的防卫", "第六章社会批判的复兴", "第七章艺术批判的检验", "结论批判的力量", "后记社会学对宿命论", "资本主义的新精神"]:
    _RH89 += ["--run-head", _t8991]

JOBS.update({
    "资本主义的新精神·前言": (_F89, ["--quote-block", "--pages", "7-46", "--first", "英文版序", *at([(28, "鸣谢"), (32, "前言")]), "--fix", r"^注释：$=>注释", "--sub", r"^注释$", "--drop-at", r"7|^19942003$", "--run-head", "英文版序", "--run-head", "鸣谢", "--run-head", "前言", "--run-head", "资本主义的新精神",
        "--mid-sub", "--mid-rel", "--drop", r"^[ivxl]{1,7}$", "--drop", r"^[o!]?\d{2,4}[|!]?$", "--drop", ONE]),
    "资本主义的新精神": (_F89, ["--quote-block", "--pages", "49-666", "--first", "总论 资本主义精神与批判的作用", *at(_C89), *_D89, *_SA89, *_HS89, *_RH89,
        "--mid-sub", "--mid-rel", "--drop", r"^[o!]?\d{2,4}[|!]?$", "--drop", ONE]),
})
RENWEN.append({"num": 89, "title": "资本主义的新精神", "parts": ["资本主义的新精神·前言", "资本主义的新精神"], "author": "吕克·博尔坦斯基（Luc Boltanski）、夏娃·希亚佩洛（Eve Chiapello）"})
