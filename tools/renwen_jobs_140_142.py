# 《人文与社会译丛》140、141、142 号（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json140
import os as _os140
import re as _re140
from pathlib import Path as _P140

_CL140 = "/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/"


def _prep140(folder, cutfn, drop_pages=(), mark_pages=None, scale=None, splits=None, brackets=False, spaced=False):
    """在 src 里做一份副本 <册>·n：full.txt 每行是一个合并过的段，所以按“键”截断——cutfn(页, json) 返回该页脚注/尾注区第一行的开头文字，
    从它起到页尾整段删掉；drop_pages 整页不要；splits[页] 是版面上独立成行的小标题文字，在合并行里把它拆成单独一行；
    mark_pages=(a,b) 内去掉正文里紧跟句读的上标注码；scale 不为空时版面坐标按 scale/W 放大（块引文缩进阈值按 1764 宽定）。
    原件和 cluster 数据不动；src 尚未生成时原样返回。返回副本名；统计存在 _STAT140[folder]。"""
    S, D = _P140(ROOT + folder), _P140(ROOT + folder + "·n")
    if not (S / "full.txt").exists():
        return folder + "·n"
    D.mkdir(parents=True, exist_ok=True)
    jl = D / "json"
    if scale:
        if jl.is_symlink():
            _os140.unlink(jl)
        jl.mkdir(exist_ok=True)
        for f in (S / "json").iterdir():
            g = jl / f.name
            if g.exists() and g.stat().st_mtime >= f.stat().st_mtime:
                continue
            j = _json140.load(open(f, encoding="utf8"))
            k = scale / j["W"]
            j["boxes"] = [[v * k for v in b] for b in j["boxes"]]
            j["W"], j["H"] = scale, round(j["H"] * k)
            _json140.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    elif not jl.exists():
        _os140.symlink(_os140.path.realpath(S / "json"), jl)
    st = _STAT140.setdefault(folder, {"cut": 0, "cutmiss": 0, "split": 0, "marks": 0})
    st.update(cut=0, cutmiss=0, split=0, marks=0)
    parts = _re140.split(r"(?m)^(\[p\d+\])", (S / "full.txt").read_text(encoding="utf8"))
    out = [parts[0]]
    for i in range(1, len(parts), 2):
        p = int(parts[i][2:-1])
        body = parts[i + 1]
        if p in drop_pages:
            body = "\n"
        else:
            jj = None
            try:
                jj = _json140.load(open(S / "json" / f"p{p:04d}.json", encoding="utf8"))
            except FileNotFoundError:
                pass
            if jj is not None and cutfn:
                key = cutfn(p, jj)
                if key:
                    pos = body.find(key)
                    if pos < 0 and key.startswith("\n"):      # 页眉与“注释”被合并进同一行时
                        pos = body.find(key[1:])
                    if pos >= 0:
                        body = body[:pos].rstrip("\n") + "\n"
                        st["cut"] += 1
                    else:
                        st["cutmiss"] += 1
            if splits and p in splits:
                # 小标题常与前/后一行被合并进同一个段：按版面里“标题+下一行开头”（或“上一行结尾+标题”）这样的连续文字定位，在标题前后断开
                TT = [x.strip() for x in jj["texts"]] if jj is not None else []
                for h in sorted(splits[p], key=len, reverse=True):
                    if h not in TT:
                        continue
                    i0 = TT.index(h)
                    nxt = TT[i0 + 1][:6] if i0 + 1 < len(TT) else ""
                    prv = TT[i0 - 1][-4:] if i0 > 0 else ""
                    pos = body.find(h + nxt) if nxt else -1
                    if pos < 0 and prv and body.count(prv + h) == 1:
                        pos = body.find(prv + h) + len(prv)
                    if pos >= 0 and body.count(h + nxt) <= 1:
                        body = body[:pos] + "\n" + h + "\n" + body[pos + len(h):]
                        st["split"] += 1
                ls = [x for x in body.split("\n")]
                body = "\n".join(ls)
            if mark_pages and mark_pages[0] <= p <= mark_pages[1]:
                b2 = _re140.sub(r"(?<=[。！？”’）」；])\d{1,2}(?![\d年月日世%号.．)）、])", "", body)
                b2 = _re140.sub(r"(?<=[一-龥”’）」])\d{1,2}(?=[，；：、。！？])", "", b2)
                if spaced:      # 上标号与前后文之间可能隔着空格；行首“n 汉字”的 n 也是上标号
                    b2 = _re140.sub(r"(?<=[。！？”’）」；，])\s?\d{1,2}(?![\d年月日世%号.．)）、])", "", b2)
                    b2 = _re140.sub(r"(?m)^\d{1,2} (?=[一-龥“‘])", "", b2)
                if brackets:
                    b2 = _re140.sub(r"\[\d{1,3}\]", "", b2)
                st["marks"] += len(body) - len(b2)
                body = b2
        out += [parts[i], body]
    (D / "full.txt").write_text("".join(out), encoding="utf8")
    return folder + "·n"


_STAT140 = {}


def _foot140(p, j):
    """页脚注区：正文行距约 73，脚注区与正文之间有 >110 的空隙；空隙之后（页码短行除外）整块是脚注，返回其第一行开头文字"""
    L = sorted(((b[1], b[3], t.strip()) for t, b in zip(j["texts"], j["boxes"]) if t.strip() and b[1] > 230), key=lambda x: x[0])
    prev = None
    for y0, y1, t in L:
        if prev is not None and y0 - prev > 100 and y0 > 400 and _re140.match(r"^\d{1,3}(?!\d)\s*\S", t) and len(t) > 3:
            return t[:10]
        prev = y1
    return None


_N140 = "140、中心与边缘：宏观社会学论集"
_J140 = _P140(_CL140 + _N140 + "/json")

_NUM140 = r"^[一二三四五六七八九十]{1,3}$"
_C140 = [(54, "第一章 中心与边缘"), (70, "第二章 社会：概念及其源头"), (88, "第三章 一般社会和各异社会：宏观社会学观点"), (103, "第四章 社会整合"),
         (149, "第五章 大众社会理论"), (170, "第六章 原生、个人、神圣和公民诸纽带"), (188, "第七章 克里斯玛"), (197, "第八章 加冕礼的意义"),
         (217, "第九章 仪式与危机"), (229, "第十章 共识"), (248, "第十一章 论传统"), (288, "第十二章 生命的神圣性"), (310, "第十三章 权力与地位"),
         (321, "第十四章 论阶级"), (328, "第十五章 克里斯玛、秩序与地位"), (351, "第十六章 论尊敬"), (382, "第十七章 大众社会的分层结构"),
         (396, "第十八章 私生活与权力"), (426, "第十九章 第二次世界大战期间德国国防军的凝聚和解体"), (468, "第二十章 美军里的基本群体"),
         (492, "第二十一章 克里斯玛的集中和分散：及其与不发达国家经济政策的关系"), (511, "第二十二章 亚非新兴国家的反对"),
         (548, "第二十三章 新兴国家政治发展中宪制政府的命运"), (577, "第二十四章 新兴国家政治发展中的军事力量")]
_P140S = [(52, "第一部分 社会"), (168, "第二部分 克里斯玛、仪式与共识"), (308, "第三部分 地位与秩序"),
          (394, "第四部分 中心的扩展与依赖：私生活和基本群体"), (490, "第五部分 抱负与中心的脆弱：传统社会和新兴国家")]
_TITLEPG140 = sorted([p for p, _ in _C140] + [p for p, _ in _P140S] + [7])


def _jp140(p):
    try:
        return _json140.load(open(_J140 / f"p{p:04d}.json", encoding="utf8"))
    except FileNotFoundError:
        return None


def _titlefrag140():
    """章/部起页上的标题大字行（框高 ≥ 60）和“（与…合写）”署名行：整行丢弃（--at 只丢 ≤8 字的碎片）"""
    out = []
    for p in _TITLEPG140:
        j = _jp140(p)
        if not j:
            continue
        for t, b in zip(j["texts"], j["boxes"]):
            t = t.strip()
            if b[1] < 900 and t and (b[3] - b[1] >= 60 or _re140.match(r"^[(（]与.{2,14}合写[)）]$", t)) and b[1] > 230:
                out += ["--drop-at", f"{p}|^{_re140.escape(t)}$"]
    return out


def _first140(p):
    """起页上标题之后的第一行正文（用来在它之前插小题“一”）"""
    j = _jp140(p)
    if not j:
        return None
    for t, b in zip(j["texts"], j["boxes"]):
        t = t.strip()
        if len(t) >= 20 and b[3] - b[1] < 60:
            return _re140.escape(t[:8])
    return None


def _insone140(pages, label="一"):
    out = []
    for p in pages:
        k = _first140(p)
        if k:
            out += ["--bef", f"{p}|^{k}|{label}"]
    return out


_TT140 = {t.split(" ", 1)[1] for _, t in _C140 + _P140S}


def _txtsubs140(a, b):
    """无编号的小标题：4~22 字、无句读、不以数字结尾、不是章题的整行（段末残行都带句读，不会混进来）；返回 [(页, 标题)]"""
    out = []
    for p in range(a, b + 1):
        j = _jp140(p)
        if not j:
            continue
        for t, bb in zip(j["texts"], j["boxes"]):
            t = t.strip()
            if 4 <= len(t) <= 22 and 300 < bb[1] < 2050 and not _re140.search(r"[，。；：！？”’）)、\d]$|[，。；：！？“]|^[(（\dA-Za-z]", t) and t != "中心与边缘" and t not in _TT140 and not _re140.match(r"^第.{1,4}章", t):
                out.append((p, t))
    return out


def _subat140(lst):
    return [x for p, t in lst for x in ("--sub-at", f"{p}|^{_re140.escape(t)}$|{t}")]


def _gap140(p, label):
    """版面上本该有小题序号的空隙（上下行距 ≥ 200，序号被 OCR 丢了）：在空隙后第一行之前补小题"""
    j = _jp140(p)
    if not j:
        return []
    L = sorted(((b[1], b[3], t.strip()) for t, b in zip(j["texts"], j["boxes"]) if t.strip() and b[1] > 300), key=lambda x: x[0])
    for a, b in zip(L, L[1:]):
        if b[0] - a[1] >= 200 and b[0] < 2000 and len(b[2]) >= 8:
            return ["--bef", f"{p}|^{_re140.escape(b[2][:8])}|{label}"]
    return []


_RH140 = []
for _p140, _t140 in _C140:
    _RH140 += ["--run-head", _t140.replace(" ", "")]
_RH140 += ["--run-head", "中心与边缘"]

# 无编号小标题的章：七、九、十、十一、十四、十五、十六、十九（两处）、二十四
_ST140 = [*_txtsubs140(188, 196), *_txtsubs140(217, 247), *_txtsubs140(248, 287), *_txtsubs140(321, 381), *_txtsubs140(577, 613),
          (433, "加强基本群体团结的因素"), (436, "削弱基本群体团结的因素"), (218, "仪式，礼仪，礼节"), (222, "死亡，战争，其他苦难"),
          (334, "题外话：秩序的需要的个体变异"), (591, "承袭的文化：传统性，乡土观念"), (594, "现代政治文化：反对心态")]
_SUBTXT140 = _subat140(_ST140)
_F140 = _prep140(_N140, _foot140, mark_pages=(7, 613), splits={p: [t for q, t in _ST140 if q == p] for p, _ in _ST140})
# 以汉字数字作小题的章，OCR 总丢掉开头的“一”，个别章还丢了“二”：在章首第一段前补“一”，在版面空隙处补“二”
_ONE140 = _insone140([54, 88, 103, 149, 170, 197, 288, 310, 382, 396, 426, 468, 492, 511, 548])
_TWO140 = [*_gap140(55, "二"), *_gap140(290, "二"), *_gap140(430, "二"), *_gap140(515, "二")]

JOBS.update({
    "中心与边缘·导论": (_F140, ["--quote-block", "--pages", "7-48", "--first", "导论", *at([(7, "导论")]), *_titlefrag140(),
                            "--heading", _NUM140, "--fold", _NUM140, *_insone140([7]), *_gap140(14, "二"), "--run-head", "导论", "--run-head", "中心与边缘",
                            "--circled-notes", "--drop", ONE]),
    "中心与边缘": (_F140, ["--quote-block", "--pages", "52-613", "--first", "第一部分 社会", *at(sorted(_P140S + _C140)), *_titlefrag140(),
                       "--heading", _NUM140, "--fold", _NUM140, *_ONE140, *_TWO140, *_SUBTXT140, *_RH140, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 140, "title": "中心与边缘：宏观社会学论集", "parts": ["中心与边缘·导论", "中心与边缘"], "author": "爱德华·希尔斯（Edward Shils）"})


# ---------- 141、自足的世俗社会 ----------
# 注释是全书后置的尾注（p287-305，不收）；正文里的 [n] 和句读后的上标数字去掉。小标题（访谈对象名等）大多被合并进后一段，按版面拆开。
_N141 = "141、自足的世俗社会"
_J141 = _P140(_CL140 + _N141 + "/json")


def _subs141(a, b, xlo=195, xhi=222):
    """左缘顶格（x0 195~222）、2~20 字、只含汉字和少量符号、无句读的整行 → 小标题；返回 [(页, 标题)]"""
    out = []
    for p in range(a, b + 1):
        try:
            j = _json140.load(open(_J141 / f"p{p:04d}.json", encoding="utf8"))
        except FileNotFoundError:
            continue
        L = [(t.strip(), bb) for t, bb in zip(j["texts"], j["boxes"]) if t.strip()]
        for i, (t, bb) in enumerate(L):
            if i > 1 and 2 <= len(t) <= 20 and 250 < bb[1] < j["H"] - 250 and xlo <= bb[0] <= xhi and _re140.fullmatch(r"[一-龥、·/（）—\-A-Za-z ]+", t) and not _re140.search(r"[，。；：！？]", t):
                out.append((p, t))
    return out


_ST141 = _subs141(9, 227)
_F141 = _prep140(_N141, None, mark_pages=(8, 230), brackets=True, splits={p: [t for q, t in _ST141 if q == p] for p, _ in _ST141})
_C141 = [(26, "第一章 没有上帝的社会"), (46, "第二章 延斯、安妮和克里斯蒂安"), (75, "第三章 死亡的恐惧和生命的意义"), (99, "第四章 莱娜、桑尼和吉特"),
         (125, "第五章 世俗化状态"), (142, "第六章 为什么？"), (160, "第七章 多尔特、劳拉和约翰妮"), (188, "第八章 充当文化角色的宗教"),
         (208, "第九章 回到美国"), (228, "附录 采样说明及研究方法")]
_SUB141 = [x for p, t in _ST141 for x in ("--sub-at", f"{p}|^{_re140.escape(t)}$|{t}")]
JOBS.update({
    "自足的世俗社会·前言": (_F141, ["--quote-block", "--pages", "8-25", "--first", "致谢", *at([(8, "致谢"), (9, "引言")]), "--circled-notes", "--drop", ONE]),
    "自足的世俗社会": (_F141, ["--quote-block", "--pages", "26-230", "--first", "第一章 没有上帝的社会", *at(_C141), *_SUB141,
                          "--drop-at", r"228|^采样说明及研究方法$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 141, "title": "自足的世俗社会", "parts": ["自足的世俗社会·前言", "自足的世俗社会"], "author": "菲尔·朱克曼（Phil Zuckerman）"})


# ---------- 142、历史与记忆 ----------
# 注释是各章末尾的尾注（引言 p35 起、第一章 p78 起、第二章 p128 起、第三章 p193 起、第四章 p222 起、第五章 p277 起；不收），
# 在副本里按“注释”行截断并去掉整页尾注页，上标号去掉；扫描图宽 1139，版面坐标放大到 1764 宽（块引文缩进阈值按此定）
_N142 = "142、历史与记忆"
_J142 = _P140(_CL140 + _N142 + "/json")
_NOTE142 = {35, 78, 128, 193, 222, 277}
_NOTEPG142 = set(range(36, 40)) | set(range(79, 83)) | set(range(129, 138)) | set(range(194, 200)) | set(range(223, 226)) | set(range(278, 288))
_SUBT142 = {41: "过去与现在", 44: "历史与记忆：联系与区隔", 54: "历史与集体记忆", 64: "历史与纪念", 73: "后续", 84: "定义与方法", 91: "作为重构的记忆",
            106: "记忆、自我与叙事性", 145: "记忆与社会互动", 152: "记忆、群体与社会归属", 161: "记忆与文化技策", 175: "社会记忆理论的建立：巴特莱特、阿尔布瓦克斯及其他",
            204: "传统", 207: "传播媒介", 217: "物质和环境方面", 233: "事件及其后世遭遇", 241: "关联与纪念", 249: "冲突与争论", 258: "个体的和集体的过去",
            269: "处于危机中的记忆？"}


def _note142(p, j):
    return "\n注释" if p in _NOTE142 else None


def _heads142():
    """目录里的小标题（节名）在版面上就在起页：按 json 行找到它们（175 页的长标题折成两行），返回 {页: [json 行文字]} 和 sub-at/drop-at 参数"""
    norm = lambda t: _re140.sub(r"[\s·.。…]", "", t)
    spl, args = {}, []
    for p, h in _SUBT142.items():
        try:
            j = _json140.load(open(_J142 / f"p{p:04d}.json", encoding="utf8"))
        except FileNotFoundError:
            continue
        T = [t.strip() for t in j["texts"]]
        for i, t in enumerate(T):
            if len(t) >= 2 and norm(h).startswith(norm(t)) and len(norm(t)) >= min(len(norm(h)), 5) and j["boxes"][i][1] > 330 and 380 < (j["boxes"][i][0] + j["boxes"][i][2]) / 2 < 760:
                spl.setdefault(p, []).append(t)
                if norm(t) == norm(h):
                    args += ["--sub-at", f"{p}|^{_re140.escape(t)}$|{h}"]
                else:
                    args += ["--sub-at", f"{p}|^{_re140.escape(t)}({_re140.escape(h[len(t):])})?$|{h}", "--drop-at", f"{p}|^{_re140.escape(h[len(t):])}$"]
                break
    return spl, args


_SPL142, _ARGS142 = _heads142()
_F142 = _prep140(_N142, _note142, drop_pages=_NOTEPG142, mark_pages=(11, 287), scale=1764, splits=_SPL142, spaced=True)
_C142 = [(40, "第一章 历史与记忆：一种想象的关系"), (83, "第二章 记忆与个体"), (138, "第三章 社会中的记忆"), (200, "第四章 记忆与传递"), (226, "第五章 社会记忆与集体过去")]
_TF142 = []
for _p142, _t142 in _C142:
    try:
        _j142 = _json140.load(open(_J142 / f"p{_p142:04d}.json", encoding="utf8"))
        for _t, _b in list(zip(_j142["texts"], _j142["boxes"]))[:3]:
            if _b[1] < 700 and _t.strip():
                _TF142 += ["--drop-at", f"{_p142}|^{_re140.escape(_t.strip())}$"]
    except FileNotFoundError:
        pass
_RH142 = ["--run-head", "历史与记忆", "--run-head", "引言"]
for _p142, _t142 in _C142:
    _RH142 += ["--run-head", _t142, "--run-head", _t142.replace(" ", "")]
JOBS.update({
    "历史与记忆·前言": (_F142, ["--quote-block", "--pages", "11-39", "--first", "致谢", *at([(11, "致谢"), (13, "引言")]), "--run-head", "历史与记忆", "--run-head", "引言",
                           "--circled-notes", "--drop", ONE]),
    "历史与记忆": (_F142, ["--quote-block", "--pages", "40-287", "--first", "第一章 历史与记忆：一种想象的关系", *at(_C142), *_TF142, *_ARGS142, *_RH142,
                      "--drop-at", r"140|^二$", "--drop-at", r"155|^一$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 142, "title": "历史与记忆", "parts": ["历史与记忆·前言", "历史与记忆"], "author": "杰弗里·丘比特（Geoffrey Cubitt）"})
