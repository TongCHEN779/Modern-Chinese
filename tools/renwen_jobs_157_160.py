import json as _json157
import os as _os157
import re as _re157
from pathlib import Path as _P157

# 《人文与社会译丛》157、158、159、160 号（exec 在 mingzhu_jobs.py 的命名空间里）
_OCR157 = _P157("/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/")


def _footstart157(j, gapk=1.45, tightk=0.9):
    """页脚注起点：与上一行拉开 ≥gapk×此前的正文行距、之后行距收紧（≤tightk×正文行距）、字不大于正文×1.25 的第一行（至少已有 4 行正文）；
    返回 json 行下标，无脚注为 None"""
    sc = j["W"] / 1654
    L = []
    for i, (s, b) in enumerate(zip(j["texts"], j["boxes"])):
        s = s.strip()
        if not s or ((b[2] - b[0]) < 120 * sc and len(s) <= 3) or (b[1] > j["H"] * 0.85 and _re157.fullmatch(r"[\d\s|]+", s)):
            continue
        L.append((i, b, s))
    for k in range(5, len(L)):
        i, b, s = L[k]
        if b[1] < 260 * sc:
            continue
        ds = sorted(L[m][1][1] - L[m - 1][1][1] for m in range(2, k))
        hs = sorted(L[m][1][3] - L[m][1][1] for m in range(1, k) if len(L[m][2]) >= 18)
        if not ds or not hs:
            continue
        pb, mh = ds[len(ds) // 2], hs[len(hs) // 2]
        if (b[3] - b[1]) > 1.4 * mh or b[1] - L[k - 1][1][1] < gapk * pb or b[1] < j["H"] * 0.35:
            continue
        if k + 1 < len(L):
            if L[k + 1][1][1] - b[1] <= tightk * pb:
                return i
        elif b[1] > j["H"] * 0.75:
            return i
    return None


_MARK157 = [(_re157.compile(r"(?<=[。！？”’）)」；：，、…—])\d{1,3}(?![\d年月日世%号纪])"), ""),
            (_re157.compile(r"(?<=[一-龥])\d{1,3}(?=[，；：、。])"), ""),
            (_re157.compile(r"(?m)^\d{1,3}\s*(?=[一-龥“‘《（(…])(?![年世月日%号纪个代位次条岁种类章节部卷页期周小大多万千亿倍])"), "")]      # 末一条：脚注号独立成框、被并到下一行行首


_CIRC157 = _re157.compile(r"[①-⑳]+")


def _unmark157(t, arabic=True):
    t = _CIRC157.sub("", t)
    if arabic:
        for rx, rep in _MARK157:
            t = rx.sub(rep, t)
    return t


_SUPER157 = _re157.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_HEADCONT157 = {45: 1, 131: 1, 141: 1, 173: 1, 234: 1, 244: 1}      # 157 号小标题折成两行的页：标题框之后再并几个框


def _margin157(S, lo, hi, footstart):
    """原书页码（边码）：嵌在行首（左缘比正文左缘再靠左）或行末（右缘比正文右缘再靠右）的 1~3 位数，随页严格递增（每次 ≤+8）；
    返回 {页: [(行下标, 'L'/'T', 数字串)]}"""
    out, last = {}, 0
    for p in range(lo, hi + 1):
        jf = S / "json" / f"p{p:04d}.json"
        if not jf.exists():
            continue
        j = _json157.load(open(jf, encoding="utf8"))
        sc = j["W"] / 1654
        fs = footstart(j)
        rows = [(i, s.strip(), b) for i, (s, b) in enumerate(zip(j["texts"], j["boxes"])) if (fs is None or i < fs) and s.strip() and 260 * sc < b[1] < j["H"] * 0.9]
        wide = [(s, b) for _, s, b in rows if len(s) >= 18]
        if len(wide) < 5:
            continue
        L0 = sorted(b[0] for _, b in wide)[len(wide) // 5]
        R0 = sorted(b[2] for _, b in wide)[len(wide) // 2]
        for i, s, b in rows:
            m = _re157.match(r"^(\d{1,3})\s*(?=[一-龥“‘《（(…])(?![年世月日%号纪个代位次条])", s) if b[0] < L0 - 25 * sc else None
            kind = "L"
            if not m and b[2] > R0 + 8 * sc:
                m = _re157.search(r"(?<=[一-龥”’)）A-Za-z])(\d{1,3})$", s) or _re157.search(r"(?<=[。！？；，：”’)）])\d{1,3}(\d{2,3})$", s)
                kind = "T"
            if m and last < int(m.group(1)) <= last + 8:
                out.setdefault(p, []).append((i, kind, m.group(1)))
                last = int(m.group(1))
    return out


def _quote_runs157(T, B, W, H, carry, target=1764, ymax=1950):
    """按 kawabata_stage 的引文块规则（首行缩进 >150、续行缩进 50~135 并随“上一行写满版心”接续）在版面里找引文行的下标区间；返回 (区间表, 是否有引文延续到下页)"""
    kx = target / W
    ky = min(kx, ymax / H)
    v = [(i, T[i].strip(), [b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky]) for i, b in enumerate(B) if T[i].strip()]
    v.sort(key=lambda x: x[2][1])
    if len([1 for _, t, _b in v if len(t) >= 6]) < 6:
        return [], False
    wide = [b for _, t, b in v if 300 < b[1] < 2000 and b[2] - b[0] > 700 and len(t) >= 6]
    if len(wide) < 5:
        return [], False
    hs = sorted(b[3] - b[1] for b in wide)
    mh = hs[len(hs) // 2]
    nw = [b for b in wide if abs((b[3] - b[1]) - mh) <= 0.18 * mh] or wide
    ls = sorted(b[0] for b in nw)
    L = next((x for x in ls if sum(1 for y in ls if x - 12 <= y <= x + 24) >= 4), ls[0])
    R = sorted(b[2] for b in nw)[len(nw) // 2]
    med = sorted(b[3] - b[1] for _, _t, b in v)[len(v) // 2]
    body = [k for k in range(len(v)) if 300 < v[k][2][1] < 2000 and len(v[k][1]) >= 3]
    ind = lambda k: v[k][2][0] - L
    full = lambda k: v[k][2][2] >= R - 70
    flag = [150 < ind(k) < 400 and len(v[k][1]) >= 6 and (v[k][2][3] - v[k][2][1]) >= 0.8 * med and k in body and (v[k][2][2] - v[k][2][0] > 0.6 * (R - L) or abs((v[k][2][0] + v[k][2][2]) / 2 - (L + R) / 2) > 0.08 * (R - L)) for k in range(len(v))]

    def ext(j0, prev_full):
        pf, q = prev_full, j0
        while q in body and 50 < ind(q) <= 135 and pf:
            nxt = q + 1
            if q - 2 >= 0 and q - 1 in body and q - 2 in body and v[q - 1][2][2] < v[q - 2][2][2] - 25 and nxt in body and ind(nxt) <= 50:
                break
            if not (not full(q) or q == body[-1] or (nxt in body and 50 < ind(nxt) <= 135)):
                break
            flag[q] = True
            pf = True
            q += 1

    for k in body:
        if flag[k] and ind(k) > 150:
            ext(k + 1, full(k))
    if carry and body:
        ext(body[0], True)
    runs, k = [], 0
    while k < len(v):
        if flag[k]:
            e = k
            while e + 1 < len(v) and flag[e + 1]:
                e += 1
            runs.append((v[k][0], v[e][0]))
            k = e + 1
        else:
            k += 1
    return runs, bool(body and flag[body[-1]] and full(body[-1]))


def _splitq157(body, T, runs):
    """在 full.txt 的页文本里，把引文块（json 行下标区间）与前后正文切开成独立的行（OCR 常把引文与其后顶格续写的正文并成一段）；返回 (新文本, 失败的块数)"""
    bad = 0
    for a_, b_ in runs:
        ka, kb = _re157.sub(r"\s", "", T[a_]), _re157.sub(r"\s", "", T[b_])
        fl = [(m.start(), m.group(0)) for m in _re157.finditer(r"\S", body)]
        fs = "".join(c for _, c in fl)
        pa = fs.find(ka[:12]) if ka else -1
        pb = fs.find(kb[-12:], max(pa, 0)) if (kb and pa >= 0) else -1
        if pa < 0 or pb < 0:
            bad += 1
            continue
        pb += len(kb[-12:])
        cut_b = fl[pb - 1][0] + 1 if pb <= len(fl) else len(body)
        cut_a = fl[pa][0]
        body = body[:cut_a].rstrip(" \t") + "\n" + body[cut_a:cut_b].strip() + "\n" + body[cut_b:].lstrip(" \t")
    return body, bad


def _prep157(folder, lo, hi, target=1764, ymax=1950, margin=True, heads=True, arabic=True, notes=True, junk=None):
    """脚注（页脚、阿拉伯数字上标）不收：在 src 副本“<册>·n”里按版面截掉页脚注区，去掉正文里的上标数字与嵌在行首/行末的原书页码；
    小标题（x.y 开头、字号偏大）单独成行（折成两行的并成一行）；json 副本的坐标放大到约 1764 宽。返回 (副本名, 失败记录)"""
    S, Dn = _OCR157 / folder, _P157(ROOT + folder + "·n")
    if not (S / "full.txt").exists():
        return folder + "·n", []
    (Dn / "json").mkdir(parents=True, exist_ok=True)
    fails = []
    marg = _margin157(S, lo, hi, _footstart157) if margin else {}
    carry = False
    parts = _re157.split(r"(?m)^(\[p\d+\])", (S / "full.txt").read_text(encoding="utf8"))
    out = [parts[0]]

    def flat(body):
        fl = [(m.start(), m.group(0)) for m in _re157.finditer(r"\S", body)]
        return fl, "".join(c for _, c in fl)

    for i in range(1, len(parts), 2):
        p = int(parts[i][2:-1])
        body = parts[i + 1]
        jf = S / "json" / f"p{p:04d}.json"
        if jf.exists() and lo <= p <= hi:
            j = _json157.load(open(jf, encoding="utf8"))
            T = [t.strip() for t in j["texts"]]
            B = [list(b) for b in j["boxes"]]
            k = _footstart157(j) if notes else None
            if k is not None:
                fl, fs = flat(body)
                kk = _re157.sub(r"[\s①-⑳]", "", T[k])
                pos = fs.find(kk[:6]) if kk else -1
                if pos < 0 and len(kk) > 12:
                    pos = fs.find(kk[3:12])
                if pos >= 0:
                    body = body[:fl[pos][0]].rstrip() + "\n"
                else:
                    fails.append(("note", p))
                T, B = T[:k], B[:k]
            # 图中文字碎片（junk 函数按版面给出 [(碎片框, 其下题注框)]）：从正文里去掉（在题注之前找）
            drop = set()
            if junk:
                jr = junk(p, T, B)
                for x, cx in sorted(jr):
                    key = _re157.sub(r"\s", "", T[x])
                    ck = _re157.sub(r"\s", "", T[cx])[:6]
                    fl, fs = flat(body)
                    pc = fs.find(ck) if ck else -1
                    if key and pc > 0:
                        pos = fs.rfind(key, 0, pc + 1)
                        if pos >= 0:
                            body = body[:fl[pos][0]] + body[fl[pos + len(key) - 1][0] + 1:]
                drop = {x for x, _ in jr}
                keep0 = [x for x in range(len(T)) if x not in drop]
                T, B = [T[x] for x in keep0], [B[x] for x in keep0]
                drop = set()
            # 引文块与正文切开（跨页的引文延续用 carry）
            runs, carry = _quote_runs157(T, B, j["W"], j["H"], carry)
            if runs:
                body, nb = _splitq157(body, T, runs)
                if nb:
                    fails.append(("quote", p))
            # 小标题：每项 (起始框, 后续并入的框数, 标题)
            hl = []
            if callable(heads):
                hl = heads(p, T, B)
            elif heads:
                for x in range(len(T)):
                    if not _re157.match(r"^\d{1,2}\.\d{1,2}(?!\d)", T[x]) or (B[x][3] - B[x][1]) < 49 or B[x][1] < 250 or len(T[x]) > 70:
                        continue
                    nc = _HEADCONT157.get(p, 0)
                    raw = T[x] + "".join(T[x + 1 + c] for c in range(nc))
                    hl.append((x, nc, _re157.sub(r"^(\d{1,2}\.\d{1,2})\s*", r"\1 ", _unmark157(_SUPER157.sub("", raw), arabic))))
            for hh in hl:
                x, nc, title = hh[:3]
                ctx = _re157.sub(r"\s", "", hh[3]) if len(hh) > 3 else ""      # 上文（同一页上一框的末几字）：标题很短时靠它定位
                if x in drop:
                    continue
                raw = T[x] + "".join(T[x + 1 + c] for c in range(nc))
                fl, fs = flat(body)
                key = _re157.sub(r"\s", "", raw)
                pos = fs.find(ctx + key) + len(ctx) if (ctx and fs.find(ctx + key) >= 0) else fs.find(key)
                if pos < 0 and "別" in key:
                    key = key.replace("別", "别")
                    pos = fs.find(key)
                if pos < 0 and nc > 0 and _re157.fullmatch(r"\d{1,2}\.\d{1,2}", T[x]):      # full.txt 把孤立的小节号当页码丢了：只按标题找
                    key = _re157.sub(r"\s", "", "".join(T[x + 1 + c] for c in range(nc))).replace("別", "别")
                    pos = fs.find(key)
                if pos < 0 and len(hh) > 3 and x + 1 < len(T):      # full.txt 里整行标题丢了：插在下一框之前
                    k2 = _re157.sub(r"\s", "", T[x + 1])[:8]
                    p2 = fs.find(k2) if k2 else -1
                    if p2 >= 0:
                        body = body[:fl[p2][0]].rstrip(" \t") + "\n" + title + "\n" + body[fl[p2][0]:]
                        key = None
                    else:
                        fails.append(("head", p))
                        key = None
                elif pos < 0:
                    fails.append(("head", p))
                else:
                    body = body[:fl[pos][0]].rstrip(" \t") + "\n" + title + "\n" + body[fl[pos + len(key) - 1][0] + 1:].lstrip(" \t")
                for c in range(nc):
                    drop.add(x + 1 + c)
                T[x] = title
            # 原书页码
            for (x, kind, num) in marg.get(p, []):
                fl, fs = flat(body)
                key = _re157.sub(r"\s", "", j["texts"][x])
                pos = fs.find(key)
                if pos < 0 or x >= len(T):
                    fails.append(("margin", p))
                    continue
                if kind == "L":
                    a_, b_ = pos, pos + len(num)
                    T[x] = _re157.sub(r"^\d{1,3}\s*", "", T[x])
                else:
                    a_, b_ = pos + len(key) - len(num), pos + len(key)
                    T[x] = T[x].rstrip()[:-len(num)]
                body = body[:fl[a_][0]] + body[fl[b_ - 1][0] + 1:]
            keep = [x for x in range(len(T)) if x not in drop and not ((B[x][2] - B[x][0]) < 120 and _re157.fullmatch(r"\d{1,3}", T[x]) and B[x][1] < j["H"] * 0.9)]
            kx = target / j["W"]
            ky = min(kx, ymax / j["H"])
            j2 = dict(j)
            j2["texts"] = [_unmark157(_SUPER157.sub("", T[x]), arabic) for x in keep]
            j2["boxes"] = [[B[x][0] * kx, B[x][1] * ky, B[x][2] * kx, B[x][3] * ky] for x in keep]
            j2["W"], j2["H"] = target, round(j["H"] * ky)
            _json157.dump(j2, open(Dn / "json" / jf.name, "w", encoding="utf8"), ensure_ascii=False)
            body = _unmark157(_SUPER157.sub("", body), arabic)
        elif jf.exists():
            j = _json157.load(open(jf, encoding="utf8"))
            kx = target / j["W"]
            ky = min(kx, ymax / j["H"])
            j["boxes"] = [[b[0] * kx, b[1] * ky, b[2] * kx, b[3] * ky] for b in j["boxes"]]
            j["W"], j["H"] = target, round(j["H"] * ky)
            _json157.dump(j, open(Dn / "json" / jf.name, "w", encoding="utf8"), ensure_ascii=False)
        out += [parts[i], body]
    (Dn / "full.txt").write_text("".join(out), encoding="utf8")
    return folder + "·n", fails


_F157, _FAIL157 = _prep157("157、一种思想及其时代：以赛亚·伯林政治思想的发展", 7, 313)
_C157 = [(20, "第一章 “一个不太政治的思想家？”伯林的学术发展（1928—1939）"), (85, "第二章 战争与和平"), (103, "第三章 伯林与冷战政治"),
         (131, "第四章 反对“人类灵魂的工程师”：伯林的“反管理主义”的自由主义"), (160, "第五章 在现实主义与乌托邦之间：中庸的政治道德"),
         (185, "第六章 通往自由之路：伯林早期自由观念的形成"), (202, "第七章 构想自由：先驱、影响、同时代之人"), (256, "第八章 内部的庇护所：伯林的自由观念"),
         (298, "结论 一种思想及其时代")]
_SUB157 = r"^\d{1,2}\.\d{1,2} .{2,70}(?<![。；])$"
JOBS.update({
    "一种思想及其时代·前言": (_F157, ["--quote-block", "--pages", "7-15", "--first", "前言", *at([(12, "致谢")]), "--run-head", "一种思想及其时代",
                                 "--drop-at", r"7|^前言$", "--drop-at", r"12|^致谢$", "--drop", ONE]),
    "一种思想及其时代": (_F157, ["--quote-block", "--pages", "20-313", "--first", _C157[0][1], *at(_C157), "--run-head", "一种思想及其时代",
                            "--heading", _SUB157, "--fold", _SUB157,
                            "--drop-at", r"20|^“一个不太政治的思想家？”$", "--drop-at", r"20|^伯林的学术发展[(（]1928.1939[)）]$",
                            "--drop-at", r"131|^反对“人类灵魂的工程师”：$", "--drop-at", r"131|^伯林的“反管理主义”的自由主义$",
                            "--drop-at", r"185|^通往自由之路：伯林早期自由观念的形成$", "--drop-at", r"202|^构想自由：先驱、影响、同时代之人$",
                            "--drop-at", r"256|^内部的庇护所：伯林的自由观念$", "--drop-at", r"298|^一种思想及其时代$", "--drop", ONE]),
})
RENWEN.append({"num": 157, "title": "一种思想及其时代：以赛亚·伯林政治思想的发展", "parts": ["一种思想及其时代·前言", "一种思想及其时代"], "author": "乔舒亚·L.彻尼斯（Joshua L. Cherniss）"})


# ---------- 158、康德与现代政治哲学 ----------
def _subat157(items):
    """--sub-at 参数：(页, 序号, 标题)；整行匹配（标点异体容忍，序号与标题间空格可有可无），写成“序号 标题”"""
    out = []
    for p, num, t in items:
        rx = _re157.sub(r"[：:，。、；？！“”‘’《》（）()\s]", lambda m: "" if m.group(0).isspace() else ".?", t)
        out += ["--sub-at", f"{p}|^{num}?\\s*{rx}$|{num} {t}" if num else f"{p}|^{rx}$|{t}"]
    return out


_F158, _FAIL158 = _prep157("158、康德与现代政治哲学", 12, 240, margin=True, heads=False, arabic=False)
_C158 = [(16, "导论"), (28, "第一章 当代自由主义中的康德式形而上学"), (70, "第二章 自由的形而上学：自由作为理性的一个观念"), (104, "第三章 外在自由的道德"),
         (139, "第四章 许可法则：《法权论》中的财产权与政治义务"), (174, "第五章 普遍统一意志与世界公民法权"), (212, "第六章 康德的世界主义的形而上学")]
_S158 = [(16, "一", "康德与当代自由主义"), (21, "二", "《法权论》"), (25, "三", "康德式术语"),
         (28, "一", "引言"), (30, "二", "对“康德式形而上学”的不同构想"), (37, "三", "形而上学思想的私有化"), (48, "四", "私人信念与范畴框架"),
         (55, "五", "内在形而上学与超验形而上学"), (64, "六", "重塑内在性与超越性"), (67, "七", "康德《法权论》中的形而上学"),
         (70, "一", "引言"), (75, "二", "对因果性和自由的一些初步评论"), (82, "三", "第三个二律背反概述"), (91, "四", "自由与理性的兴趣：从宇宙论到实践理性"), (97, "五", "自由的法则与自然的法则"),
         (104, "一", "引言"), (110, "二", "内在自由与外在自由"), (117, "三", "外在自由：审慎还是美德？"), (122, "四", "外在自由、欲望与本性"), (130, "五", "外在自由、欲望与理性"), (137, "六", "结语"),
         (139, "一", "引言"), (144, "二", "先天权利与既得权利"), (148, "三", "法权的二律背反：形式性论证"), (158, "四", "法权的二律背反：实质性论证"), (163, "五", "许可法则与“阴暗的初步判断”"), (169, "六", "反思判断与政治义务"),
         (174, "一", "引言"), (178, "二", "普遍意志、契约与自然法"), (183, "三", "原初获取与原初共有"), (195, "四", "作为理性的一个先验观念的普遍统一意志"), (201, "五", "契约主义还是世界主义？"), (210, "六", "结语"),
         (213, "一", "引言"), (216, "二", "当今康德的世界主义"), (224, "三", "康德的世界主义中的自由和有限性"), (233, "四", "世界主义与经济能动性"), (239, "五", "结语")]
JOBS.update({
    "康德与现代政治哲学·前言": (_F158, ["--quote-block", "--pages", "12-13", "--first", "致谢", "--run-head", "康德与现代政治哲学", "--drop-at", r"12|^致谢$", "--circled-notes", "--drop", ONE]),
    "康德与现代政治哲学": (_F158, ["--quote-block", "--pages", "16-240", "--first", "导论", *at(_C158), "--run-head", "康德与现代政治哲学",
                              *_subat157(_S158),
                              "--drop-at", r"28|^当代自由主义中的康德式形而上学$", "--drop-at", r"70|^自由的形而上学[：:]?$", "--drop-at", r"70|^自由作为理性的一个观念$",
                              "--drop-at", r"139|^许可法则[：:]《法权论》中的$", "--drop-at", r"139|^财产权与政治义务$", "--drop-at", r"174|^普遍统一意志与世界公民法权$",
                              "--drop-at", r"212|^第六章$", "--drop-at", r"212|^康德的世界主义的形而上学$",
                              "--drop-at", r"117|^“?二$", "--drop-at", r"216|^二$", "--drop-at", r"149|^一$",
                              "--drop", r"^[:：;；!！.,]{1,4}$", "--drop", r"^贵州省?.{0,3}$", "--drop", r"^[A-Za-zé0-9“]{1,2}[!.:：]$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 158, "title": "康德与现代政治哲学", "parts": ["康德与现代政治哲学·前言", "康德与现代政治哲学"], "author": "卡特琳·弗利克舒（Katrin Flikschuh）"})


# ---------- 159、多元社会中的正义 ----------
_TFIX159 = {"告別": "告别"}


def _heads159(p, T, B):
    """第N节（页首大字，节题在下一框）与 d.d 小节号（独占一框，标题在其后）：并成一行小标题；返回 [(起始框, 并入框数, 标题)]"""
    hs = sorted(b[3] - b[1] for b, t in zip(B, T) if len(t) >= 20)
    if len(hs) < 4:
        return []
    mh = hs[len(hs) // 2]
    R = sorted(b[2] for b, t in zip(B, T) if len(t) >= 20)[len(hs) // 2]
    out = []
    for x, t in enumerate(T):
        if x + 1 >= len(T):
            break
        isec = _re157.fullmatch(r"第[一二三四五六七八九十]+节", t) and B[x][1] < 700
        isub = _re157.fullmatch(r"\d{1,2}\.\d{1,2}", t) and (B[x][3] - B[x][1]) >= 45 and B[x][1] > 150
        if not (isec or isub):
            continue
        nc = 1
        while isub and x + 1 + nc < len(T) and len(T[x + nc]) >= 3 and len(T[x + 1 + nc]) <= 30 and B[x + 1 + nc][0] < B[x + nc][0] - 40 and B[x + 1 + nc][2] < R - 100 and (B[x + 1 + nc][3] - B[x + 1 + nc][1]) >= 1.1 * mh and nc < 3:
            nc += 1
        title = "".join(T[x + 1 + c] for c in range(nc))
        for a_, b_ in _TFIX159.items():
            title = title.replace(a_, b_)
        out.append((x, nc, f"{t} {title}"))
    return out


_F159, _FAIL159 = _prep157("159、多元社会中的正义", 5, 264, margin=False, heads=_heads159, arabic=False, notes=False)
_C159 = [(13, "第一章 理想的诱惑：为寻求正义定向"), (57, "第二章 难以捉摸的理想：单一视角的探索"), (115, "第三章 破碎的理想：不同视角的探索"), (158, "第四章 非理想：开放社会"), (242, "第五章 从堡垒出发")]
_SUB159 = r"^(?:第[一二三四五六七八九十]+节|\d{1,2}\.\d{1,2}) .{2,40}$"
JOBS.update({
    "多元社会中的正义·前言": (_F159, ["--quote-block", "--pages", "5-12", "--first", "前言", "--drop-at", r"5|^前言$", "--drop", ONE]),
    "多元社会中的正义": (_F159, ["--quote-block", "--pages", "13-252", "--first", _C159[0][1], *at(_C159), "--heading", _SUB159, "--fold", _SUB159,
                            *[x for p_, t_ in _C159 for x in ("--drop-at", rf"{p_}|^{_re157.escape(t_.split(' ', 1)[1])}$")],
                            "--sub-at", r"49|^理想理论的目标$|3.2 理想理论的目标",       # 小节号在上页页末（full.txt 里丢了）、标题在本页页首
                            "--sub-at", r"193|^自由、禁令，和探索$|2.3 自由、禁令，和探索",
                            "--drop", ONE]),
})
_APX159 = r"^[一二三四五六七八九十]、[^。，；：！？]{1,26}$"
JOBS.update({
    "多元社会中的正义·附录": (_F159, ["--quote-block", "--pages", "253-264", "--first", "附录A 测量相似性", *at([(253, "附录A 测量相似性"), (262, "附录B 预测的多样性")]),
                              "--heading", _APX159, "--fold", _APX159, "--drop-at", r"253|^测量相似性$", "--drop-at", r"262|^预测的多样性$",
                              "--drop", r"^[\d.\s%\-—]+$", "--drop", ONE]),
})
RENWEN.append({"num": 159, "title": "多元社会中的正义", "parts": ["多元社会中的正义·前言", "多元社会中的正义", "多元社会中的正义·附录"], "author": "杰拉德·高斯（Gerald Gaus）"})


# ---------- 160、荒原：一部文化史 ----------
# 无目录；章题取自章起页（页首大字）与页眉；节内小标题靠版面（左缘与正文齐、独占一行、上下留白、字略大）找出，可能有漏
def _junk160(p, T, B):
    """图的题注（“图N.”）排在图下面：其上方、窄而短或以拉丁字母为主的框是图中文字碎片（遇到宽的汉字行即止）"""
    out = []
    for c, t in enumerate(T):
        if not _re157.match(r"^图\s*\d+\s*[.．]", t):
            continue
        y = c - 1
        while y >= 0:
            w = B[y][2] - B[y][0]
            lat = len(_re157.findall(r"[A-Za-z]", T[y])) / max(1, len(T[y]))
            if w < 1000 and (len(T[y]) <= 4 or lat > 0.4):
                out.append((y, c))
                y -= 1
            else:
                break
    return out


_H160 = {p_: t_ for p_, t_ in ((80, "作为公地的荒原"), (165, "厌恶"), (257, "优美、崇高、风景如画和厌恶"))}      # full.txt 里标题被并进了上一段的页


def _heads160(p, T, B):
    t_ = _H160.get(p)
    if not t_:
        return []
    k_ = _re157.sub(r"[：:，。、；？！“”‘’《》（）()\s]", "", t_)
    return [(x, 0, T[x], T[x - 1][-6:]) for x in range(1, len(T)) if _re157.sub(r"[：:，。、；？！“”‘’《》（）()\s]", "", T[x]) == k_]


_F160, _FAIL160 = _prep157("160、荒原：一部文化史", 40, 361, margin=False, heads=_heads160, arabic=False, notes=False, junk=_junk160)


def _skip160():
    """整页只有图中文字（汉字不足 10 个）的页（章序号页除外）"""
    out = []
    for p in range(49, 362):
        jf = _OCR157 / "160、荒原：一部文化史" / "json" / f"p{p:04d}.json"
        if not jf.exists() or p in (63, 98, 155, 207, 269, 340):
            continue
        T = [t.strip() for t in _json157.load(open(jf, encoding="utf8"))["texts"]]
        if T and sum(len(_re157.findall(r"[一-龥]", t)) for t in T) < 10:
            out.append(p)
    return out


_SKIP160 = ",".join(f"{p}-{p}" for p in _skip160())
_C160 = [(63, "第一章 荒原"), (98, "第二章 改良"), (155, "第三章 沼泽"), (207, "第四章 山脉"), (269, "第五章 森林"), (340, "第六章 荒野、荒原和花园")]
_S160 = [(53, "景观和厌恶情绪"), (70, "救赎的景观"), (73, "令人恐惧的生态"), (76, "无用地区和有潜在价值地带"), (80, "作为公地的荒原"), (88, "拾落穗、搜寻和偷猎"), (95, "边缘上的乌托邦"),
         (102, "模仿与改良：弗朗西斯·培根爵士的遗产"), (107, "土壤与灵魂：塞缪尔·哈特利布与农业改革"), (125, "景观列表：英国皇家学会"), (132, "制图学的改良：约翰·奥格尔比的《不列颠志》"),
         (144, "自然与数字：格雷戈里·金的政治算术"), (147, "圈地的改良与进程"), (159, "作为荒原的湿地"), (165, "厌恶"), (177, "芬斯沼地的排水"), (187, "动植物、沼地居民和觅食者"),
         (197, "风车时代"), (212, "峰区奇观"), (218, "从奇观到资源"), (227, "我们肮脏的小星球"), (237, "令人愉快的恐惧和无限的快乐"), (242, "荒原变成艺术品"),
         (253, "厌恶和崇高"), (257, "优美、崇高、风景如画和厌恶"), (264, "模糊、无限与启示录"), (281, "作为木材的树木"), (288, "约翰·伊夫林的《林木志》"),
         (298, "森林花园"), (305, "营利与享乐"), (316, "模仿与改良：韦斯特猎园"), (328, "庚斯博罗的森林"), (331, "回归森林"), (353, "荒野与荒原")]
JOBS.update({
    "荒原·前言": (_F160, ["--quote-block", "--pages", "40-47", "--first", "荒原谜思", "--skip-pages", "41-41", *at([(45, "致谢")]), "--drop-at", r"40|^荒原谜思$", "--drop-at", r"45|^致谢$", "--drop", ONE]),
    "荒原": (_F160, ["--quote-block", "--pages", "49-361", "--skip-pages", _SKIP160, "--first", "序曲", *at(_C160), "--run-head", "荒原：一部文化史", "--drop-at", r"49|^序曲$",
                   *[x for p_, t_ in ((64, "荒原"), (99, "改良"), (156, "沼泽"), (208, "山脉"), (270, "森林"), (341, "荒野、荒原和花园")) for x in ("--drop-at", rf"{p_}|^{t_}$")],
                   "--drop-figs", r"^图\s*\d+\s*[.．]", "--drop", r"^[A-Za-z0-9\s.,'-]{1,8}$",
                   *_subat157([(p_, "", t_) for p_, t_ in _S160]), "--drop", ONE]),
})
RENWEN.append({"num": 160, "title": "荒原：一部文化史", "parts": ["荒原·前言", "荒原"], "author": "维多利亚·迪·帕尔玛（Vittoria Di Palma）"})
