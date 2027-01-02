# 《人文与社会译丛》30、31、32、33 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json3033
import os
import re as _re3033
import shutil as _shutil3033
from pathlib import Path as _P3033


def _prep3033(folder, epis=None, numfix=(), scale=0):
    """生成 <folder>·e：src 里的 json/full.txt 的拷贝（原始扫描目录不动），只按版面几何改下面两类：
    epis={页: (ylo, yhi, 独占整页?)}：章首页的题词（引语+署名）——引语各行并成一行写进 full.txt，署名行及引语续行的左缘调成
      “缩进一个字号”，首行调成深缩进，让 --quote-block 当作引文块；独占整页的题词页补一个页外的假框来定版心左缘；
    numfix=[页…]：这些页上居中的大号小节标题，OCR 把序号和题名黏在一起（“一消极自由的观念”），在序号后补“、”。"""
    src, dst = _P3033(ROOT + folder), _P3033(ROOT + folder + "·e")
    if not (src / "json").exists():
        return folder + "·e"
    stamp = max((src / "full.txt").stat().st_mtime, _P3033(__file__).resolve().parent.joinpath("renwen_jobs_30_33.py").stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + "·e"
    final = dst
    dst = dst.parent / (dst.name + f".tmp{os.getpid()}")      # 先建临时目录再换名：别的任务文件并发载入时不会撞上半成品
    if dst.exists():
        _shutil3033.rmtree(dst)
    (dst / "json").mkdir(parents=True)
    txt = (src / "full.txt").read_text(encoding="utf8").split("\n")
    pg_of, cur = {}, None
    for i, l in enumerate(txt):
        m = _re3033.match(r"^\[p(\d+)\]", l)
        if m:
            cur = int(m.group(1))
        pg_of[i] = cur
    repl = {}      # 行号 -> 新文本（None=删除）
    for f in sorted((src / "json").iterdir()):
        j = _json3033.load(open(f, encoding="utf8"))
        p = int(f.stem[1:])
        T, B = j["texts"], j["boxes"]
        if epis and p in epis:
            rngs = epis[p] if isinstance(epis[p], list) else [epis[p]]
            if any(r_[2] for r_ in rngs):      # 独占整页的题词页：补页外的假框定版心左缘 L=180（文字不在 full.txt 里，不会进正文）
                for y_ in (250, 1800, 1870, 1940, 1990):
                    T.append("※※※※※※※※"); B.append([180, y_, 1560, y_ + 45])
            for r_ in rngs:
                ylo, yhi, solo = r_[:3]
                attr = r_[3] if len(r_) > 3 else True
                idx = sorted([i for i in range(len(T)) if ylo <= B[i][1] <= yhi and T[i].strip() and not T[i].startswith("※")], key=lambda i: B[i][1])
                if not idx:
                    continue
                others = [B[i][0] for i in range(len(T)) if i not in idx and len(T[i].strip()) >= 12 and 300 < B[i][1] < 2100 and not T[i].startswith("※")]
                L = 180 if solo or not others else sorted(others)[len(others) // 5]
                rr_ = sorted(B[i][2] for i in range(len(T)) if i not in idx and len(T[i].strip()) >= 12 and 300 < B[i][1] < 2100 and not T[i].startswith("※"))
                R0 = 1560 if solo or not rr_ else rr_[len(rr_) // 2]
                body_ = idx[:-1] if (attr and len(idx) >= 2) else idx      # 署名（末行，靠右）不动：它不并入引文，单独成行
                if attr and len(idx) >= 2:      # 署名行左缘推到版心右半（缩进 >400）：确保不被当成引文续行
                    B[idx[-1]][0] = max(B[idx[-1]][0], 900)
                    B[idx[-1]][2] = max(B[idx[-1]][2], B[idx[-1]][0] + 200)
                wmax = max(B[i][2] - B[i][0] for i in body_)
                x_min = min(B[i][0] for i in body_)
                dl = (L + 95 - x_min) if solo else 0
                newp = []      # 各行是否新段首行（原版面缩进比最左行深 60 以上）
                for k, i in enumerate(body_):
                    newp.append(k == 0 or (B[i][0] - x_min > 60 and len(T[i].strip()) >= 7))
                    full_ = B[i][2] - B[i][0] >= 0.9 * wmax
                    if solo:
                        B[i][0] += dl
                        B[i][2] += dl
                        if newp[-1]:
                            B[i][0] = max(B[i][0], L + 190)
                    else:
                        B[i][0] = L + 250 if newp[-1] else L + 95
                    B[i][2] = max(B[i][2], B[i][0] + 40)
                    if full_:
                        B[i][2] = max(B[i][2], R0)      # 写满的行右缘拉到版心右缘：“写满”才会接续后面的缩进行
                # full.txt 里同页的对应行：段末不足 6 字的短行（引文块里写不满 6 字的末行不会被认成引文）并入上一行
                nz = lambda x: _re3033.sub(r"[\s，。、；：！？“”‘’《》（）()\-—…·.,;:!?\"'\ue000\ue001①-⑳\d*]", "", x)
                pls = [i for i, l in enumerate(txt) if pg_of[i] == p]
                ptr, at_ = 0, []
                pls_end = pls
                for i in body_:
                    key_ = nz(T[i])[:5]
                    while ptr < len(pls) and key_ and not nz(txt[pls[ptr]]).startswith(key_):
                        ptr += 1
                    if ptr >= len(pls):
                        break
                    at_.append(pls[ptr]); ptr += 1
                if attr and len(idx) >= 2 and len(at_) == len(body_):      # 署名行 ≥15 字又无句末标点：build 会把它当“断开的段”并进下一段，补一个句号挡住
                    key_ = nz(T[idx[-1]])[:5]
                    q_ = pls.index(at_[-1]) + 1
                    while q_ < len(pls_end) and not (key_ and nz(txt[pls_end[q_]]).startswith(key_)):
                        q_ += 1
                    if q_ < len(pls_end) and len(nz(T[idx[-1]])) >= 12 and txt[pls_end[q_]].rstrip()[-1:] not in "。！？”’）)…":
                        repl[pls_end[q_]] = txt[pls_end[q_]].rstrip() + "。"
                if len(at_) == len(body_):      # 同一引文段的各行并成一行（段首行写进 full.txt，其余行删去）
                    first_ = None
                    for k in range(len(body_)):
                        if newp[k] or first_ is None:
                            first_ = at_[k]
                        else:
                            repl[first_] = repl.get(first_, txt[first_]).rstrip() + txt[at_[k]].strip()
                            repl[at_[k]] = None
        if p in numfix:
            W = j["W"]
            for i in range(len(T)):
                t = T[i].strip()
                m = _re3033.fullmatch(r"([一二三四五六七八九十]{1,3})([^、一二三四五六七八九十，。；：！？“”（）()\d][^，。；：！？“”（）()\d]{1,18})", t)
                cx = (B[i][0] + B[i][2]) / 2
                if t == "八一与多":
                    m = _re3033.fullmatch(r"(八)(一与多)", t)
                if m and abs(cx - W / 2) < 0.12 * W and B[i][0] > 0.17 * W and 300 < B[i][1] < 2150:
                    new = m.group(1) + "、" + m.group(2)
                    for k, l in enumerate(txt):
                        if pg_of[k] == p and l.strip() == t:
                            repl[k] = new
                    T[i] = new
        _json3033.dump(j, open(dst / "json" / f.name, "w", encoding="utf8"), ensure_ascii=False)
    out = [repl.get(i, l) for i, l in enumerate(txt) if repl.get(i, l) is not None]
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    _shutil3033.rmtree(final, ignore_errors=True)
    try:
        dst.rename(final)
    except OSError:
        _shutil3033.rmtree(dst, ignore_errors=True)
    return folder + "·e"


def _bef3033(folder, page, y, title):
    """OCR 丢了居中的小节序号：取该页 y 之后的第一行（版面上序号本该排在它前面），生成 --bef 参数（只读 json，不输出正文）"""
    try:
        j = _json3033.load(open(f"{ROOT}{folder}/json/p{page:04d}.json", encoding="utf8"))
    except OSError:      # 还没跑 mingzhu_clean
        return []
    r = sorted((b[1], t.strip()) for b, t in zip(j["boxes"], j["texts"]) if b[1] > y + 20 and len(t.strip()) >= 8)
    return ["--bef", f"{page}|^{_re3033.escape(r[0][1][:8])}|{title}"]


_T30 = [(35, "导言"), (87, "二十世纪的政治观念"), (125, "历史必然性"), (199, "两种自由概念"), (254, "穆勒与生活的目的"), (290, "自由立于希望与恐惧"),
        (319, "论自由的其他作品"), (321, "自由"), (325, "希腊个人主义的兴起"), (361, "最后的回顾"), (369, "传记性附录"), (371, "目的证明手段合理"),
        (376, "致乔治·凯南的信"), (385, "关于偏见的笔记"), (389, "伯林及其批评者"), (409, "附记")]
_F30 = _prep3033("30、自由论", epis={35: (1089, 1240, False), 87: (1085, 1160, False), 125: (1099, 1170, False), 254: (1088, 1240, False)}, numfix=range(35, 410))
_H30 = r"^[一二三四五六七八九十]、[^。，；：！？“”]{1,26}$"
_F30R = r"^(?:[一二三四五六七八九十]、[^。，；：！？“”]{1,26}|[一二三四五六七八九十])$"
_B30 = [*_bef3033("30、自由论", 256, 352, "二"), *_bef3033("30、自由论", 327, 1585, "二"), *_bef3033("30、自由论", 372, 763 - 1, "二")]
_D30 = r"^(?:" + "|".join(t for _, t in _T30 if t not in ("导言",)) + r")[①*]?$"
JOBS.update({
    "自由论·编者絮语": ("30、自由论", ["--quote-block", "--pages", "7-30", "--first", "编者絮语", "--mid-sub", "--mid-rel", "--circled-notes", "--drop", r"^编者絮语$", "--drop", ONE]),
    "自由论": (_F30, ["--quote-block", "--pages", "33-409", "--first", "自由五论", *at(_T30), "--drop", r"^自由五论$", "--drop", _D30,
              *_B30, "--heading", _H30, "--fold", _F30R, "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 30, "title": "自由论", "parts": ["自由论·编者絮语", "自由论"], "author": "以赛亚·伯林（Isaiah Berlin）"})


# ---- 31 保守主义
_MK31 = r"[①-⑳*\ue000\ue001\d]{0,6}"
_T31 = [r"1\s*[.．]?\s*问题的提出", r"2\s*[.．]?\s*德国保守主义与历史问题", r"3\s*[.．]?\s*现代结构关系", r"4\s*[.．]?\s*现代理性化问题", r"5\s*[.．]?\s*反资本主义的反对派[和与]非理性派",
        r"1\s*[.．]?\s*传统主义与保守主义", r"2\s*[.．]?\s*政治保守主义概念的历史注[释脚]", r"3\s*[.．]?\s*保守主义的社会学背景", r"4\s*[.．]?\s*保守主义思想的形态学",
        r"[（(]a[）)]\s*保守主义思想的基本设计", r"[（(]b[）)]\s*保守主义思想的理论核心", r"A\s*[.．]\s*攻击自然法思想的内容", r"B\s*[.．]\s*反对自然法思想的特有方法",
        r"1\s*[.．]?\s*最初的保守主义", r"2\s*[.．]?\s*[“\"]历史学派[”\"]的立场"]
_SUB31 = r"^(?:" + "|".join(_T31) + r")[^。，；！？]{0,20}" + _MK31 + "$"
JOBS.update({
    "保守主义·英文版导言": ("31、保守主义", ["--quote-block", "--pages", "7-38", "--first", "英文版导言", "--run-head", "英文版导言",
        *sum([["--sub-at", f"{p_}|^{t_}{_MK31}$|{t_}"] for p_, t_ in [(9, "曼海姆的经验转向"), (14, "安身立业"), (17, "学术实验"), (21, "社会根源：说明与论证"), (26, "保守主义的思想方式"), (31, "介于黑格尔和韦伯之间的曼海姆")]], []),
        "--circled-notes", "--drop", r"^英文版导言" + _MK31 + "$", "--drop", ONE]),
    "保守主义": ("31、保守主义", ["--quote-block", "--pages", "43-274", "--first", "第一部分 一般问题", "--skip-pages", "159-159",
        *at([(43, "第一部分 一般问题"), (97, "第二部分 保守主义：概念和本质"), (157, "第三部分 德国早期保守主义")]),
        "--drop", r"^第[一二三]?部分[^，。；！？]{0,16}$", "--fix", r"^(\d{1,2}) ?[.．] ?(?=[一-龥“])=>\1 ", "--fix", r"^([AB]) ?[.．] ?(?=[一-龥])=>\1. ",
        "--sub", _SUB31, "--circled-notes", "--drop", ONE]),
    "保守主义·英译本说明": ("31、保守主义", ["--quote-block", "--pages", "291-300", "--first", "英译本说明", "--circled-notes", "--drop", r"^英译本说明" + _MK31 + "$", "--drop", ONE]),
})
RENWEN.append({"num": 31, "title": "保守主义", "parts": ["保守主义·英文版导言", "保守主义", "保守主义·英译本说明"], "author": "卡尔·曼海姆（Karl Mannheim）"})

# ---- 32 科学的反革命
_N32 = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二", "十三", "十四", "十五", "十六", "十七"]
_T32 = ["自然科学对社会科学的影响", "自然科学的问题与方法", "社会科学素材的主观性", "社会科学的个人主义和“综合”方法", "唯科学主义立场的客观主义", "唯科学主义立场的集体主义",
        "唯科学主义立场的历史主义", "“有意图的”社会形态", "“自觉”支配与理性的成长", "工程师和计划者", "唯科学主义狂妄态度的根源：巴黎综合工科学院", "“观念的助产士”：圣西门",
        "社会物理学：圣西门和孔德", "工程师的宗教：昂方坦和圣西门主义者", "圣西门主义的影响", "社会学：孔德及其后学", "孔德和黑格尔"]
_P32 = [15, 20, 29, 41, 50, 59, 70, 87, 94, 101, 115, 133, 148, 166, 184, 206, 235]
_AT32 = [(13, "第一部分 唯科学主义与社会研究")] + [(p, f"{n} {t}") for p, n, t in zip(_P32[:10], _N32[:10], _T32[:10])] + [(113, "第二部分 科学的反革命")] \
        + [(p, f"{n} {t}") for p, n, t in zip(_P32[10:16], _N32[10:16], _T32[10:16])] + [(233, "第三部分 孔德和黑格尔"), (235, "十七 孔德和黑格尔")]
_F32 = _prep3033("32、科学的反革命：理性滥用之研究", epis={14: (900, 1400, True), 114: (900, 1100, True)})
_NUM32 = r"[一二三四五六七八九十]{1,3}"
_TT32 = [t.replace("“", "[“\"]").replace("”", "[”\"]") for t in _T32]
_D32 = r"^[”“]?(?:" + _NUM32 + r"\s*)?(?:" + "|".join(_TT32) + r")[①*]?$"
_B32 = [*_bef3033("32、科学的反革命：理性滥用之研究", 120, 937, "二"), *_bef3033("32、科学的反革命：理性滥用之研究", 150, 1369, "二"), *_bef3033("32、科学的反革命：理性滥用之研究", 168, 429, "二")]
JOBS.update({
    "科学的反革命·前言": ("32、科学的反革命：理性滥用之研究", ["--quote-block", "--pages", "9-11", "--first", "德文版（1959年）前言", *at([(11, "美国版（1952年）前言")]), "--circled-notes", "--drop", r"^(德文版|美国版)[(（]\d{4}年[)）]前言$", "--drop", ONE]),
    "科学的反革命": (_F32, ["--quote-block", "--pages", "13-257", "--first", "第一部分 唯科学主义与社会研究", *at(_AT32), *_B32,
        "--drop-at", r"115|^(唯科学主义狂妄态度的根源：|巴黎综合工科学院)$", "--drop-at", r"13|^唯科学主义与社会研究$", "--drop", _D32, "--fold", r"^[一二三四五六七八九十]{1,3}$",
        "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 32, "title": "科学的反革命：理性滥用之研究", "parts": ["科学的反革命·前言", "科学的反革命"], "author": "弗里德里希·A.哈耶克（Friedrich A. Hayek）"})

# ---- 33 实践感
_AT33 = [(9, "绪论"), (43, "卷一 理论理性批判"), (45, "前言（卷一）"), (52, "第一章 客观化的客观化"), (71, "第二章 主观主义的想像人类学"), (87, "第三章 结构、习性、实践活动"),
         (109, "第四章 信念与身体"), (132, "第五章 实践逻辑"), (162, "第六章 时间的作用"), (185, "第七章 象征资本"), (201, "第八章 支配方式"), (224, "第九章 主观的客观性"),
         (237, "卷二 实践逻辑"), (239, "前言（卷二）"), (242, "第一章 土地与婚姻策略"), (263, "第二章 亲属关系的社会用途"), (324, "第三章 类比的化身"), (433, "附录 住宅或颠倒的世界")]
_F33 = _prep3033("33、实践感", epis={9: (800, 1760, True), 45: (800, 2000, True), 242: (820, 1000, False), 263: (820, 1210, False, False), 324: [(790, 1200, False), (1300, 1650, False)]})
_S33 = [(265, "新近的理论"), (271, "关系的功能与集团的基础"), (290, "平常与非常"), (304, "婚姻策略与社会再生产"), (338, "生成公式"), (357, "基本划分"), (365, "门槛与过渡"),
        (374, "被否认的违犯"), (404, "图式转换与相同性"), (420, "不确定性的用法")]
JOBS.update({
    "实践感": (_F33, ["--quote-block", "--pages", "9-451", "--first", "绪论", *at(_AT33), "--skip-pages", "289-289,330-330,409-409",
        "--drop-figs", r"^图表\s*\d+\s*[:：]", *sum([["--drop-at", f"{p_}|^.{{1,12}}$"] for p_ in (166, 282, 434, 450, 345, 350, 352, 402, 405, 410, 418)], []),
        *sum([["--sub-at", f"{p_}|^{t_}$|{t_}"] for p_, t_ in _S33], []),
        "--drop-at", r"352|^四$", "--drop-at", r"405|^四$", "--drop-at", r"423|^三$", "--drop", r"^第[一二三四五六七八九]章.{0,20}$", "--drop", r"^绪论$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 33, "title": "实践感", "parts": ["实践感"], "author": "皮埃尔·布迪厄（Pierre Bourdieu）"})
