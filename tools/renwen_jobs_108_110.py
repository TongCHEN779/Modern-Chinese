# 《人文与社会译丛》108、109、110 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json108
import re as _re108
import difflib as _dl108
from pathlib import Path as _P108

# 尾注号（“……。12”）粘在段末：不去掉的话，段末行不以句末标点收尾，会被 build 的断行合并并进下一段
_NOTE108 = ["--fix", r"(?<=[。！？”’）…；])\s*[0-9⁰¹²³⁴-⁹]{1,3}$=>"]


def _sa108(page, title, rx=None):
    """按目次逐个小标题：该页整行匹配（容忍标点异体、行尾脚注号）"""
    r = _re108.escape(rx or title)
    for a, b in (("“", "[“\"]"), ("”", "[”\"]"), ("：", "[：:]"), ("？", "[？?]"), ("，", "[,，]"), ("（", "[(（]"), ("）", "[)）]")):
        r = r.replace(a, b)
    return ["--sub-at", f"{page}|^{r}[①-⑩\\d]*$|{title}"]


def _geo108(folder, a, b, hmin=50, hmax=64, gapmin=80, skip=(), maxlen=28, excl=None, cjk=0.0):
    """版面找小标题：字号 hmin~hmax（以 1654 宽为准）、上方空距≥gapmin、不满版心、无句读的短行 → --sub-at 参数（只在本机读 json，不输出正文）"""
    out = []
    for p in range(a, b + 1):
        f = _P108(ROOT + folder) / "json" / f"p{p:04d}.json"
        if not f.exists() or p in skip:
            continue
        j = _json108.load(open(f, encoding="utf8"))
        sc = j["W"] / 1654
        bs = sorted((bx[1], bx[0], bx[2], bx[3], t.strip()) for t, bx in zip(j["texts"], j["boxes"]) if t.strip())
        for i, (y0, x0, x1, y1, t) in enumerate(bs):
            if not (2 <= len(t) <= maxlen) or _re108.search(r"[。；！？，]", t) or _re108.fullmatch(r"[\d①-⑩\W]+", t) or not _re108.search(r"[一-龥]", t):
                continue
            if y0 > 2250 * sc or y0 < 300 * sc:
                continue
            if excl and _re108.search(excl, t):
                continue
            if cjk and len(_re108.findall(r"[一-龥]", t)) < cjk * len(t):
                continue
            gp = (y0 - bs[i - 1][3]) if i else 999
            if hmin * sc <= (y1 - y0) <= hmax * sc and gp >= gapmin * sc and (x1 - x0) < 1100 * sc:
                out += _sa108(p, t)
    return out


_CIRC108 = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _fixmark108(folder, suffix="·m"):
    """OCR 把正文行末的圈号上标单独成框，full.txt 里排成孤立的“①”行：build 的脚注抽取从孤立圈号行起把之后的正文都当脚注。
    按版面把它接回左邻框所在行的行尾（该框文字之后）。只对 y 在页脚注区之上的孤立圈号做；另存副本 <文件夹>+suffix（json 用符号链接）。"""
    import os
    src, dst = _P108(ROOT + folder), _P108(ROOT + folder + suffix)
    if not (src / "full.txt").exists():
        return folder + suffix
    me = _P108("/Users/tchen/Documents/Github/Modern-Chinese/tools/renwen_jobs_108_110.py")
    stamp = max((src / "full.txt").stat().st_mtime, me.stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + suffix
    dst.mkdir(parents=True, exist_ok=True)
    if not (dst / "json").exists():
        os.symlink(os.path.realpath(src / "json"), dst / "json")
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re108.split(r"^(\[p\d{4}\])\s*$", txt, flags=_re108.M)
    out = [parts[0]]
    for i in range(1, len(parts), 2):
        p = int(parts[i][2:6])
        v = [l for l in parts[i + 1].split("\n")]
        try:
            j = _json108.load(open(src / "json" / f"p{p:04d}.json", encoding="utf8"))
        except Exception:
            j = None
        if j and any(l.strip() in _CIRC108 and len(l.strip()) == 1 for l in v):
            items = [(t.strip(), b) for t, b in zip(j["texts"], j["boxes"]) if t.strip()]
            fn = [b[1] for t, b in items if len(t) > 6 and t[0] in _CIRC108 and b[1] > 0.55 * j["H"]]
            fy = min(fn) if fn else 10 ** 9
            for t, b in items:
                if len(t) == 1 and t in _CIRC108 and b[1] < fy - 30:
                    left = [(abs(b[0] - c[2]), tt) for tt, c in items if tt != t and c[2] <= b[0] + 45 and abs((c[1] + c[3]) / 2 - (b[1] + b[3]) / 2) <= 30 and len(tt) >= 2]
                    if not left:
                        continue
                    T = min(left)[1]
                    ix = next((k for k, l in enumerate(v) if T in l), None)
                    lone = next((k for k, l in enumerate(v) if l.strip() == t), None)
                    if ix is None or lone is None:
                        continue
                    pos = v[ix].find(T) + len(T)
                    v[ix] = v[ix][:pos] + t + v[ix][pos:]
                    del v[lone if lone < ix or lone > ix else lone]
        out += [parts[i], "\n".join(v)]
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + suffix


def _subs108(folder, items, tol=2, thr=0.78):
    """按目录小题 [(标题, 估计页)] 在版面里找对应的短行，生成 --sub-at 参数（页|^原行$|标题）；找不到的只在 stderr 报标题。"""
    import sys
    out = []
    norm = lambda s: _re108.sub(r"[\s“”\"'‘’、，。：:；;（）()]", "", s)
    for title, pg in items:
        best = None
        for p in sorted(range(pg - tol, pg + tol + 1), key=lambda q: abs(q - pg)):
            f = _P108(ROOT + folder) / "json" / f"p{p:04d}.json"
            if not f.exists():
                continue
            j = _json108.load(open(f, encoding="utf8"))
            for t, b in zip(j["texts"], j["boxes"]):
                t = t.strip()
                if not t or len(norm(t)) > len(norm(title)) + 4:
                    continue
                r = _dl108.SequenceMatcher(None, norm(t), norm(title)).ratio()
                if r >= thr and (best is None or r > best[0]):
                    best = (r, p, t)
            if best and best[0] >= 0.95:
                break
        if best:
            out += ["--sub-at", f"{best[1]}|^{_re108.escape(best[2])}$|{title}"]
        else:
            print(f"[108_110] 小题未找到：{title}（约 p{pg}）", file=sys.stderr)
    return out


def _prepq108(folder, suffix="·q", lo=14, hi=359, ky=0.8, rewrap=()):
    """块引文两侧各内缩约 90px（首行不额外缩进），--quote-block 认不出：按版面找出“左缘缩进 60~140、右缘比版心内收 ≥55”的连续 ≥2 行，
    把其首行整体右移 150px（让它满足“首行深缩进”）；页高偏大，y 乘 ky（--quote-block 只看 300<y<2000 的行）；另存副本 <文件夹>+suffix（改过的页写成新 json，其余符号链接）。只在本机处理。"""
    import os
    src, dst = _P108(ROOT + folder), _P108(ROOT + folder + suffix)
    if not (src / "full.txt").exists():
        return folder + suffix
    me = _P108("/Users/tchen/Documents/Github/Modern-Chinese/tools/renwen_jobs_108_110.py")
    stamp = max((src / "full.txt").stat().st_mtime, me.stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    real = _P108(os.path.realpath(src / "json"))
    rew = {}
    for f in real.iterdir():
        if f.suffix != ".json":
            continue
        g = dst / "json" / f.name
        if g.is_symlink() or g.exists():
            g.unlink()
        pn = int(f.stem[1:])
        j = _json108.load(open(f, encoding="utf8"))
        ch = False
        if lo <= pn <= hi:
            bs = sorted(range(len(j["boxes"])), key=lambda i: j["boxes"][i][1])
            wide = [j["boxes"][i] for i in bs if j["boxes"][i][2] - j["boxes"][i][0] > 900 and 300 < j["boxes"][i][1] < 2250]
            if len(wide) >= 6:
                L = sorted(b[0] for b in wide)[len(wide) // 5]
                R = sorted(b[2] for b in wide)[len(wide) * 4 // 5]
                hs = sorted(j["boxes"][i][3] - j["boxes"][i][1] for i in bs)
                med = hs[len(hs) // 2]
                ok = lambda i: (300 < j["boxes"][i][1] < 2250 and len(j["texts"][i].strip()) >= 6 and 60 <= j["boxes"][i][0] - L <= 140 and j["boxes"][i][2] <= R - 55
                                and (j["boxes"][i][3] - j["boxes"][i][1]) >= 0.8 * med)
                k = 0
                while k < len(bs):
                    if ok(bs[k]):
                        e = k
                        while e + 1 < len(bs) and ok(bs[e + 1]):
                            e += 1
                        if e > k:
                            b = j["boxes"][bs[k]]
                            b[0] += 150
                            b[2] += 150
                            ch = True
                        k = e + 1
                    else:
                        k += 1
        if pn in rewrap:      # 整页没被 OCR 合段（每行约 30 字各成一行）：按版面把行接成段（缩进或上一行没写满就另起一段）
            bsr = sorted(((t.strip(), b) for t, b in zip(j["texts"], j["boxes"]) if t.strip() and 330 < b[1] < 2250), key=lambda z: (round(z[1][1] / 20), z[1][0]))
            wd = [b for t, b in bsr if b[2] - b[0] > 900]
            if wd:
                Lr = sorted(b[0] for b in wd)[len(wd) // 5]
                Rr = sorted(b[2] for b in wd)[len(wd) * 4 // 5]
                rl, pv = [], None
                for t, b in bsr:
                    if pv is not None and b[0] - Lr <= 60 and pv[2] >= Rr - 80:
                        rl[-1] += t
                    else:
                        rl.append(t)
                    pv = b
                rew[pn] = rl
        j["boxes"] = [[b[0], b[1] * ky, b[2], b[3] * ky] for b in j["boxes"]]      # 页高 2582：--quote-block 只看 300<y<2000 的行，y 压缩到约 2060 高
        j["H"] = round(j["H"] * ky)
        _json108.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    txt = (src / "full.txt").read_text(encoding="utf8")
    if rew:
        parts = _re108.split(r"^(\[p\d{4}\])\s*$", txt, flags=_re108.M)
        out = [parts[0]]
        for i in range(1, len(parts), 2):
            q = int(parts[i][2:6])
            out += [parts[i], "\n".join(rew[q]) + "\n" if q in rew else parts[i + 1]]
        txt = "\n".join(out)
    (dst / "full.txt").write_text(txt, encoding="utf8")
    return folder + suffix


def _scale108(folder, ky, suffix="·y"):
    """y 坐标乘 ky 的副本（--quote-block 只看 300<y<2000 的行，页高偏大时用）；full.txt 复制，json 写成新文件。只在本机处理。"""
    import os, shutil
    src, dst = _P108(ROOT + folder), _P108(ROOT + folder + suffix)
    if not (src / "full.txt").exists():
        return folder + suffix
    me = _P108("/Users/tchen/Documents/Github/Modern-Chinese/tools/renwen_jobs_108_110.py")
    stamp = max((src / "full.txt").stat().st_mtime, me.stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    real = _P108(os.path.realpath(src / "json"))
    for f in real.iterdir():
        if f.suffix != ".json":
            continue
        g = dst / "json" / f.name
        if g.is_symlink() or g.exists():
            g.unlink()
        j = _json108.load(open(f, encoding="utf8"))
        j["boxes"] = [[b[0], b[1] * ky, b[2], b[3] * ky] for b in j["boxes"]]
        j["H"] = round(j["H"] * ky)
        _json108.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    shutil.copyfile(src / "full.txt", dst / "full.txt")
    return folder + suffix


def _noten108(folder, heads, tails, ky=0.8, suffix="·n"):
    """章末“注释”区（文献出处清单，OCR 混乱）整体去掉：另存副本 <文件夹>+suffix。heads: {页: 页内“注释”标题框的 y}，该页 y≥标题的框去掉并按版面重新接段；
    tails: 页码集合，整页清空。页高 2560：y 乘 ky（--quote-block 只看 300<y<2000 的行）。只在本机处理，不输出正文。"""
    import os
    src, dst = _P108(ROOT + folder), _P108(ROOT + folder + suffix)
    if not (src / "full.txt").exists():
        return folder + suffix
    me = _P108("/Users/tchen/Documents/Github/Modern-Chinese/tools/renwen_jobs_108_110.py")
    stamp = max((src / "full.txt").stat().st_mtime, me.stat().st_mtime)
    if (dst / "full.txt").exists() and (dst / "full.txt").stat().st_mtime >= stamp:
        return folder + suffix
    (dst / "json").mkdir(parents=True, exist_ok=True)
    real = _P108(os.path.realpath(src / "json"))
    rebuilt = {}
    for f in real.iterdir():
        if f.suffix != ".json":
            continue
        g = dst / "json" / f.name
        if g.is_symlink() or g.exists():
            g.unlink()
        pn = int(f.stem[1:])
        j = _json108.load(open(f, encoding="utf8"))
        if pn in tails:
            j["texts"], j["boxes"] = [], []
            rebuilt[pn] = []
        elif pn in heads:
            keep = [i for i, b in enumerate(j["boxes"]) if b[1] < heads[pn] - 1]
            j["texts"] = [j["texts"][i] for i in keep]
            j["boxes"] = [j["boxes"][i] for i in keep]
            bs = sorted(((t.strip(), b) for t, b in zip(j["texts"], j["boxes"]) if t.strip()), key=lambda z: (round(z[1][1] / 20), z[1][0]))
            wd = [b for t, b in bs if b[2] - b[0] > 900]
            rl, pv = [], None
            if bs:
                Lr = min(b[0] for b in wd) if wd else min(b[0] for _, b in bs)
                Rr = max(b[2] for b in wd) if wd else max(b[2] for _, b in bs)
                for t, b in bs:
                    if pv is not None and b[0] <= Lr + 60 and pv[2] >= Rr - 120:
                        rl[-1] += t
                    else:
                        rl.append(t)
                    pv = b
            rebuilt[pn] = rl
        if 21 <= pn <= 418:
            _qrun108(j)
        j["boxes"] = [[b[0], b[1] * ky, b[2], b[3] * ky] for b in j["boxes"]]
        j["H"] = round(j["H"] * ky)
        _json108.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re108.split(r"^(\[p\d{4}\])\s*$", txt, flags=_re108.M)
    out = [parts[0]]
    for i in range(1, len(parts), 2):
        q = int(parts[i][2:6])
        out += [parts[i], "\n".join(rebuilt[q]) + "\n" if q in rebuilt else parts[i + 1]]
    (dst / "full.txt").write_text("\n".join(out), encoding="utf8")
    return folder + suffix


def _qrun108(j, minrun=3, lo=50, hi=140):
    """块引文只在左侧缩进约一个字号、首行不额外缩进：版面上连续 ≥minrun 行左缘缩进 lo~hi（相对版心左缘）的行 = 引文块，把块的首行整体右移 150px（x0、x2），
    让 --quote-block 认出“首行深缩进”。就地修改 j，返回改了几块。"""
    n = len(j["boxes"])
    order = sorted((i for i in range(n) if 300 < j["boxes"][i][1] < 2250 and len(j["texts"][i].strip()) >= 4), key=lambda i: j["boxes"][i][1])
    wide = [j["boxes"][i] for i in order if j["boxes"][i][2] - j["boxes"][i][0] > 900]
    if len(wide) < 6:
        return 0
    L = sorted(b[0] for b in wide)[len(wide) // 10]
    ok = lambda i: lo <= j["boxes"][i][0] - L <= hi
    k, cnt = 0, 0
    while k < len(order):
        if ok(order[k]):
            e = k
            while e + 1 < len(order) and ok(order[e + 1]):
                e += 1
            if e - k + 1 >= minrun:
                b = j["boxes"][order[k]]
                b[0] += 150
                b[2] += 150
                cnt += 1
            k = e + 1
        else:
            k += 1
    return cnt


# ---------- 109 第二人称观点 ----------
_F109B = _fixmark108("109、第二人称观点：道德，尊重与责任")
_F109 = _scale108(_F109B, 0.83)
_C109 = [(21, "第一部分"), (23, "第一章 主要观念（一）"), (48, "第二章 主要观念（二）"), (61, "第三章 第二人称立场与第二人称理由"),
         (85, "第二部分"), (87, "第四章 责任与第二人称"), (115, "第五章 道德义务与责任"), (144, "第六章 尊重与第二人称"),
         (177, "第三部分"), (179, "第七章 第二人称的心理学"), (210, "第八章 插曲：里德论正义对休谟论正义（以及当代的共鸣）"),
         (241, "第四部分"), (243, "第九章 康德哲学中的道德和自主性"), (275, "第十章 尊严与第二人称：费希特主题的诸变化"),
         (310, "第十一章 自由与实践理性"), (334, "第十二章 契约论基础")]
_G109 = _geo108(_F109B, 23, 355)
_TD109 = []
for _p, _r in [(61, "第二人称立场与第二人称理由"), (210, "[(（]以及当代的共鸣[)）]"), (243, "康德哲学中的道德和自主性"), (275, "尊严与第二人称[：:]?"), (275, "费希特主题的诸变化"), (275, "尊严与第二人称[：:]费希特主题的诸变化"), (210, "插曲[：:]里德论正义对休谟论正义"), (210, "插曲[：:]里德论正义对休谟论正义[(（]以及当代的共鸣[)）]")]:
    _TD109 += ["--drop-at", f"{_p}|^{_r}$"]
JOBS.update({
    "第二人称观点·前言": (_F109, ["--quote-block", "--pages", "8-12", "--first", "前言", *_NOTE108, "--circled-notes", "--drop", r"^前言$", "--drop", ONE]),
    "第二人称观点": (_F109, ["--quote-block", "--pages", "21-355", "--first", "第一部分", *at(_C109),
        *_G109, *_TD109, *_NOTE108, "--mid-sub", "--mid-rel", "--drop", r"^[一二三四五六七八九十]{1,3}$", "--run-head", "第二人称观点", "--drop", r"^第八章插曲[：:]里德论正义对休谟论正义.*$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 109, "title": "第二人称观点：道德，尊重与责任", "parts": ["第二人称观点·前言", "第二人称观点"], "author": "斯蒂芬·达尔沃（Stephen Darwall）"})


# ---------- 110 性的起源 ----------
_F110 = _prepq108("110、性的起源：第一次性革命的历史", rewrap=(173, 201, 219, 235, 237, 259))
_C110 = [(14, "引言 戒律的文化"), (48, "第一章 公共惩罚衰亡史"), (87, "第二章 性自由的兴起"), (145, "第三章 诱奸的热潮"), (184, "第四章 男人与女人的新世界"),
         (236, "第五章 白奴制的起源"), (283, "第六章 媒体与信息"), (346, "结语 现代的性文化：从维多利亚时代至21世纪")]
_S110 = _subs108(_F110, [(t, b + 13) for t, b in [
    ("中世纪背景", 4), ("宗教改革下的道德观", 11), ("权力与惩罚", 15), ("性戒律的基础", 26),
    ("欲求完美", 38), ("胜利与失败", 43), ("上帝的革命", 49), ("美德的社团", 52), ("从业余到职业", 58), ("等级制与伪善", 62), ("罪与罚", 67), ("法纪的终结", 72),
    ("宗教与道德宽容", 75), ("自由与良心", 79), ("道德律与道德真理", 88), ("自然法与自然伦理", 93), ("私人恶行与公共利益", 104), ("自由的盈缩", 109), ("思考那不可思考的", 120), ("启蒙的观点", 130),
    ("科学解释？", 134), ("浪荡子登场", 136), ("浪子与娼妓", 145), ("女性的观点", 152), ("新颖的看法", 161),
    ("优雅与感性", 172), ("自然与教养", 181), ("婚姻与金钱", 192), ("惩罚诱奸", 203), ("一夫多妻制与人口", 205), ("现代原则", 221),
    ("卖淫与慈善", 224), ("忏悔与新生", 236), ("性与工作", 239), ("自利与性趣", 245), ("收容所之内", 253), ("贞洁与阶级", 259), ("解救与改造", 266),
    ("大众文化的成长", 271), ("欢场名媛", 289), ("印刷大爆炸", 302), ("操纵舆论", 307), ("私人与公共事务", 316), ("声名与财富", 321), ("自我推销与宣传", 323), ("赞美性爱", 328),
    ("压抑与控制", 334), ("自由与平等", 342)]])
# 尾注号：句末标点后粘着的 1~3 位数字（后接汉字/引号）与行末的号一并去掉；“1768年”“20个”等数量词、年月不动
_NOTE110 = [*_NOTE108, "--fix", r"(?<=[。！？”’）…；])\d{1,3}(?!\d|[年月日世个位名次岁点米公英里分秒周层条座枚只张人倍%％天代便先镑磅]|[-–—]\d)=>"]
# 插图：题注“12. ……”、整页插图（页上英文/碎片）
_FIG110 = [*[x for q, n in ((164, 6), (240, 11), (245, 14), (254, 15), (257, 16), (308, 39), (326, 49), (344, 51)) for x in ("--drop-at", rf"{q}|^{n}[.．]\s*[一-龥《“].*$")],
           "--drop-at", "49|^早期伦敦西区的惊人扩张。$", "--fix", "早期伦敦西区的惊人扩张。=>", "--drop-figs", r"^\d{1,2}(?:[—-]\d{1,2})?[.．]\s*[一-龥《“]", "--drop", r"^[^一-龥]{3,}$", "--skip-pages", "68-68,79-79,212-213"]
_TD110 = []
for _p, _r in [(14, "戒律的文化"), (184, "男人与女人的新世界"), (346, "现代的性文化[：:]?从维多利亚时代至21世纪")]:
    _TD110 += ["--drop-at", f"{_p}|^{_r}$"]
JOBS.update({
    "性的起源·致谢": (_F110, ["--quote-block", "--pages", "8-9", "--first", "致谢", *_NOTE108, "--fix", "读xi者=>读者", "--drop", r"^致谢$", "--run-head", "性的起源", "--drop", ONE]),
    "性的起源": (_F110, ["--quote-block", "--pages", "14-359", "--first", "引言 戒律的文化", *at(_C110), *_S110,
        *_TD110, *_NOTE110, *_FIG110, "--run-head", "性的起源", "--drop", ONE]),
})
RENWEN.append({"num": 110, "title": "性的起源：第一次性革命的历史", "parts": ["性的起源·致谢", "性的起源"], "author": "法拉梅兹·达伯霍瓦拉（Faramerz Dabhoiwala）"})


# ---------- 108 风景与权力 ----------
_H108 = {13: 1189, 20: 1509, 48: 1325, 87: 406, 123: 1166, 146: 398, 198: 1752, 234: 397, 270: 406, 297: 1881, 326: 381, 354: 389, 395: 405, 417: 408}
_T108 = set()
for _a, _b in [(49, 53), (88, 98), (124, 126), (147, 151), (199, 205), (271, 275), (298, 299), (327, 329), (355, 358), (396, 398), (418, 418)]:
    _T108 |= set(range(_a, _b + 1))
_F108 = _noten108("108、风景与权力", _H108, _T108)
_G108 = _geo108("108、风景与权力", 21, 418, hmin=57, hmax=80, gapmin=70, excl=r"^注释|^图\s*\d|Fig|[，：]$|《[^》]*$", cjk=0.6,
                skip={21, 27, 48, 54, 87, 99, 123, 127, 146, 152, 198, 206, 234, 235, 276, 297, 300, 326, 330, 354, 359, 395, 399, 417})
_G108 += [x for q, t in ((116, "三"), (342, "四"), (351, "六"), (235, "导论"), (359, "序言"), (344, "新大陆的虚构")) for x in ("--sub-at", f"{q}|^{t}$|{t}")]
_G108 += ["--sub-at", "348|^[“\"]平静的孤独[”\"]$|“平静的孤独”"]
_TD108 = []
for _p, _r in [(21, r"W\.J\.T\.\s*米切尔"), (54, "[“\"]欧洲大沼泽[”\"]中的竞争共同体[：:]"), (54, "身份认同与17世纪荷兰风景画"), (54, "安·简森·亚当斯"),
               (99, "系统、秩序及抽象[：:]"), (99, "1795年前后英国风景画的政治"), (99, "安·伯明翰"), (127, "伊莉莎白·赫尔辛格"),
               (152, "[“\"]我们的荆编小屋[”\"][：:]"), (152, "托马斯·普林格尔非洲风景中的"), (152, "商业及家庭空间"), (152, "戴维·邦恩"),
               (276, r"爱德华·W\.萨义德"), (300, "神圣的风景[：:]"), (300, "以色列、巴勒斯坦及美国荒野"), (300, r"W\.J\.T\.米切尔"),
               (330, "荒野现场的图画与见证"), (330, "乔纳森·博尔多"), (399, "Hic Jacet[：:].*"), (399, "罗伯特·伯格·哈里森")]:
    _TD108 += ["--drop-at", f"{_p}|^{_r}$"]
_C108 = [(21, "一 帝国的风景"), (54, "二 “欧洲大沼泽”中的竞争共同体：身份认同与17世纪荷兰风景画"), (99, "三 系统、秩序及抽象：1795年前后英国风景画的政治"),
         (127, "四 透纳与英国的代表"), (152, "五 “我们的荆编小屋”：托马斯·普林格尔非洲风景中的商业及家庭空间"), (206, "六 领土摄影"), (235, "七 风景效果"),
         (276, "八 虚构、记忆和地方"), (300, "九 神圣的风景：以色列、巴勒斯坦及美国荒野"), (330, "十 荒野现场的图画与见证"), (359, "十一 海滩（幻想一种）"), (399, "十二 Hic Jacet：这里躺着……")]
JOBS.update({
    "风景与权力·再版序言": (_F108, ["--quote-block", "--pages", "7-13", "--first", "再版序言：空间、地方及风景", *_NOTE110, "--drop-at", "7|^空间、地方及风景$", "--drop-at", r"7|^W\.J\.T\.\s*米切尔$", "--circled-notes", "--drop", r"^再版序言$", "--drop", ONE]),
    "风景与权力·导论": (_F108, ["--quote-block", "--pages", "17-20", "--first", "导论", *_NOTE110, "--drop-at", r"17|^W\.J\.T\.\s*米切尔$", "--circled-notes", "--drop", r"^导论$", "--drop", ONE]),
    "风景与权力": (_F108, ["--quote-block", "--pages", "21-418", "--first", "一 帝国的风景", *at(_C108), *_G108, *_TD108, *_NOTE110, "--drop-figs", r"^图\s*\d{1,2}[.．]\d{1,2}", "--drop", r"^[^一-龥]{3,}$", "--drop", r"^图\s*\d{1,2}[.．]\d{1,2}.{0,70}$", "--run-head", "风景与权力", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 108, "title": "风景与权力", "parts": ["风景与权力·再版序言", "风景与权力·导论", "风景与权力"], "author": "W. J. T. 米切尔（W. J. T. Mitchell）"})
