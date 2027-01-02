# 《人文与社会译丛》65、66、67 号各册（exec 在 mingzhu_jobs.py 的命名空间里）

import json as _json6567
import re as _re6567
import statistics as _st6567

_R66 = "/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/66、现代性社会学：二十世纪的历程/json/"


def _sub66(pages, hk=1.0):
    """66 号：无编号的三级小标题（顶格、字号略大、无句读的短行）按版面找出，生成 --sub-at 参数（只在本机读 json）"""
    out = []
    for p in pages:
        try:
            j = _json6567.load(open(_R66 + f"p{p:04d}.json", encoding="utf8"))
        except Exception:
            continue
        bs = [(t.strip(), b) for t, b in zip(j["texts"], j["boxes"])]
        body = [b[3] - b[1] for t, b in bs if len(t) >= 14 and 300 < b[1] < 2100]
        if len(body) < 5:
            continue
        med = _st6567.median(body)
        for t, b in bs:
            if 2 <= len(t) <= 24 and 300 < b[1] < 2150 and b[0] < 330 and (b[3] - b[1]) >= hk * med and not _re6567.search(r"[，。；！？“”（）()、.．\d①-⑳]", t):
                out += ["--sub-at", f"{p}|^{_re6567.escape(t)}$|{t.replace('熏要性', '重要性')}"]
    return out


def _ttl66(pages):
    """66 号：章题页上被拆成碎行的章题（版面上 700<y<1100、非“第N章”）整行丢弃"""
    out = []
    for p in pages:
        try:
            j = _json6567.load(open(_R66 + f"p{p:04d}.json", encoding="utf8"))
        except Exception:
            continue
        for t, b in zip(j["texts"], j["boxes"]):
            t = t.strip()
            if 700 < b[1] < 1100 and len(t) >= 2 and not _re6567.match(r"^第.{1,3}章$", t) and b[0] > 300:
                cs = [c for c in t if c not in "①，,"]
                out += ["--drop-at", f"{p}|^" + "[①-⑳\ue000\ue001\\d，,]*".join(_re6567.escape(c) for c in cs) + "[①-⑳\ue000\ue001\\d，,]*$"]
    return out



def _heads66a():
    res = []
    for p in range(30, 463):
        try:
            j = _json6567.load(open(_R66 + f"p{p:04d}.json", encoding="utf8"))
        except Exception:
            continue
        for t, b in zip(j["texts"], j["boxes"]):
            t = t.strip()
            if _re6567.match(r"^\d{1,2}\s*[.．]\s*[一-龥]", t) and 300 < b[1] < 2150 and b[0] < 400:
                res.append((p, t))
    return res


def _prep66():
    """66 号：OCR 把部分小标题并进了相邻的段落行（行首/行末/行中）：在 src 的拷贝 full.txt 里按版面把它们拆成独立行（只在本机处理，不输出正文）"""
    from pathlib import Path as _P
    src = _P(ROOT + "66、现代性社会学：二十世纪的历程")
    dst = _P(ROOT + "66、现代性社会学：二十世纪的历程·f")
    if not (src / "full.txt").exists():
        return dst.name
    (dst).mkdir(exist_ok=True)
    if not (dst / "json").exists():
        (dst / "json").symlink_to(src / "json")
    heads = {}
    sa = _sub66(range(30, 463))
    for i in range(0, len(sa), 2):
        pg, rx, ti = sa[i + 1].split("|", 2)
        heads.setdefault(int(pg), []).append(ti)
    for p, t in _heads66a():
        heads.setdefault(p, []).append(t)
    heads.setdefault(398, []).append("“新的社会运动”")
    txt = (src / "full.txt").read_text(encoding="utf8")
    parts = _re6567.split(r"(\[p\d{4}\]\n)", txt)
    out = []
    for k in range(len(parts)):
        seg = parts[k]
        m = k > 0 and _re6567.fullmatch(r"\[p(\d{4})\]\n", parts[k - 1])
        if m and int(m.group(1)) in heads:
            lines = seg.split("\n")
            for t in heads[int(m.group(1))]:
                if len(t) < 2:
                    continue
                new = []
                for l in lines:
                    parts_ = None
                    if l != t and len(l) > len(t) + 1:
                        e = _re6567.escape(t)
                        mm = (_re6567.search(r"(?<=[。！？”）])" + e + (r"(?=.)" if len(t) >= 5 else r"$"), l)) or (_re6567.search(e + r"$", l) if len(t) >= 5 else None) or (_re6567.match(e + r"(?=.)", l) if len(t) >= 5 else None)
                        if mm:
                            parts_ = [x for x in (l[:mm.start()], t, l[mm.end():]) if x.strip()]
                    new += parts_ or [l]
                lines = new
            seg = "\n".join(lines)
        out.append(seg)
    (dst / "full.txt").write_text("".join(out), encoding="utf8")
    return dst.name

_C66 = [(28, "第一部分 社会分化"), (35, "第一章 埃米尔·迪尔凯姆，社会分化的问题和前景"), (61, "第二章 塔尔科特·帕森斯，或完全整合的尝试"), (95, "第三章 皮埃尔·布迪厄，从习性到滞后"), (123, "第四章 尼克拉斯·卢曼，通过分化的偶然性"),
        (156, "第二部分 理性化"), (162, "第五章 马克斯·韦伯，理性化的含糊性"), (193, "第六章 诺伯特·埃利亚斯，作为自我克制的理性化"), (216, "第七章 赫伯特·马尔库塞，单面的理性化"), (240, "第八章 米歇尔·福柯，作为服从的理性化"), (267, "第九章 于尔根·哈贝马斯，理性化和民主"),
        (302, "第三部分 现代状况"), (308, "第十章 乔治·齐美尔，作为冒险的现代性"), (333, "第十一章 芝加哥学派，现代城市中人的状况"), (358, "第十二章 欧文·戈夫曼，现代状况或持续的怀疑"), (389, "第十三章 阿兰·图雷纳，现代状况的主体"), (414, "第十四章 安东尼·吉登斯，作为时间和空间距离的现代状况"),
        (439, "结论"), (446, "附录 现代性的副主题")]
_CP66 = [p for p, t in _C66 if "章" in t[:5]]
JOBS.update({
    "民族主义思想与殖民地世界·前言": ("65、民族主义思想与殖民地世界：一种衍生的话语", ["--quote-block", "--pages", "10-11", "--first", "前言", "--circled-notes", "--drop", r"^前言$", "--drop", ONE]),
    "民族主义思想与殖民地世界": ("65、民族主义思想与殖民地世界：一种衍生的话语", ["--quote-block", "--pages", "14-252", "--first", "第一章 政治思想史上的民族主义",
        *at([(58, "第二章 主题与问题"), (80, "第三章 分离期：班吉姆钱德拉思想中的文化与权力"), (123, "第四章 策略期：甘地与对市民社会的批评"), (194, "第五章 完成期：尼赫鲁与消极革命"), (247, "第六章 理性的狡黠")]),
        "--drop-at", r"14|^第一章$", "--drop-at", r"14|^政治思想史上的民族主义$", "--drop-at", r"80|^班吉姆钱德拉思想中的文化与权力$", "--drop-at", r"123|^策略期：甘地与对市民社会的批评$", "--drop-at", r"194|^完成期：尼赫鲁与消极革命$",
        "--run-head", "民族主义思想与殖民地世界", "--heading", r"^[一二三四五六七八九十]{1,2}$", "--fold", r"^[一二三四五六七八九十]{1,2}$", "--circled-notes", "--drop", r"^\*+$", "--drop", ONE]),
})
RENWEN.append({"num": 65, "title": "民族主义思想与殖民地世界：一种衍生的话语", "parts": ["民族主义思想与殖民地世界·前言", "民族主义思想与殖民地世界"], "author": "帕尔塔·查特吉（Partha Chatterjee）"})
#JOBS["民族主义思想与殖民地世界·tmp"] = ("65、民族主义思想与殖民地世界：一种衍生的话语", ["--quote-block", "--pages", "130-130", "--first", "测", "--circled-notes", "--drop", ONE])

JOBS.update({
    "现代性社会学": (_prep66(), ["--quote-block", "--pages", "14-462", "--first", "导论 什么是现代性社会学？", *at(_C66),
        "--drop-at", r"14|^什么是现代性社会学？$", "--drop-at", r"30|^社会分化$", "--drop-at", r"158|^理性化$", "--drop-at", r"304|^现代状况$", "--drop-at", r"446|^现代性的副主题$", "--drop-at", r"74|^二$", "--drop-at", r"334|^二$", "--drop-at", r"352|^二$", "--fix", r"^3\. 境的定义$=>3. 处境的定义", "--run-head", "结论", "--run-head", "附录", *[x for q in range(440, 446) for x in ("--drop-at", f"{q}|^结论$")], *[x for q in range(447, 463) for x in ("--drop-at", f"{q}|^附录$")], "--heading", r"^[一二三四五六七八九十]$", "--fold", r"^[一二三四五六七八九十]$",
        *_ttl66(_CP66), "--run-head", "现代性社会学", "--fix", r"^(\d{1,2})\s*[.．]\s*(?=[一-龥])=>\1 ", "--sub", r"^\d{1,2}\s+[一-龥][^。；！“”]{1,40}$", *_sub66(range(30, 462)), "--sub-at", r"398|^“新的社会运动”$|“新的社会运动”", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 66, "title": "现代性社会学：二十世纪的历程", "parts": ["现代性社会学"], "author": "达尼洛·马尔图切利（Danilo Martuccelli）"})

_R67 = "/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/67、社会政治理论的重构/json/"


def _sub67(pages):
    """67 号：节题（居中大字，前有汉字序号）按版面找出；两行的题合并为一个小题，生成 --sub-at / --drop-at 参数（只在本机读 json）"""
    out = []
    for p in pages:
        try:
            j = _json6567.load(open(_R67 + f"p{p:04d}.json", encoding="utf8"))
        except Exception:
            continue
        bs = [(t.strip(), b) for t, b in zip(j["texts"], j["boxes"])]
        body = [b[3] - b[1] for t, b in bs if len(t) >= 14 and 300 < b[1] < 2100]
        if len(body) < 5:
            continue
        med = _st6567.median(body)
        c = sorted([(b[1], t) for t, b in bs if 560 < b[1] < 1100 and (b[3] - b[1]) > 1.38 * med and len(t) <= 40 and len(t) >= 2
                    and not _re6567.search(r"[，。；]", t) and abs((b[0] + b[2]) / 2 - 910) < 250 and not _re6567.fullmatch(r"[一二三四五六七八九十]", t)])
        grp = []
        for y, t in c:
            if grp and y - grp[-1][0] < 150:
                grp[-1][1].append(t)
            else:
                grp.append((y, [t]))
        for y, ts in grp:
            out += ["--sub-at", f"{p}|^{_re6567.escape(ts[0])}$|{''.join(ts)}"]
            for t in ts[1:]:
                out += ["--drop-at", f"{p}|^{_re6567.escape(t)}$"]
    return out


JOBS.update({
    "社会政治理论的重构·序": ("67、社会政治理论的重构", ["--quote-block", "--pages", "7-10", "--first", "中文版序", "--circled-notes", "--drop", r"^中文版序$", "--drop", ONE]),
    "社会政治理论的重构·致谢": ("67、社会政治理论的重构", ["--quote-block", "--pages", "11-12", "--first", "致谢", "--circled-notes", "--drop", r"^致\\s*谢$", "--drop", ONE]),
    "社会政治理论的重构·导言": ("67、社会政治理论的重构", ["--quote-block", "--pages", "13-26", "--first", "导言", "--mid-sub", "--mid-rel", "--circled-notes", "--drop", r"^导\\s*言$", "--drop", ONE]),
    "社会政治理论的重构": ("67、社会政治理论的重构", ["--quote-block", "--pages", "28-332", "--first", "第一章 经验理论",
        *at([(96, "第二章 语言、分析及理论"), (178, "第三章 现象学路径"), (250, "第四章 社会批判理论")]),
        "--run-head", "社会政治理论的重构", "--run-head", "经验理论", "--run-head", "语言、分析及理论", "--run-head", "现象学路径", "--run-head", "社会批判理论",
        "--drop-at", r"28|^第一章$", "--drop-at", r"28|^经验理论$", *_sub67(range(30, 333)), "--bef", "102|^伯林对经验理论的批判$|伯林对经验理论的批判", "--fold", r"^伯林对经验理论的批判$",
        "--circled-notes", "--drop", r"^[一二三四五六七八九十]$", "--drop", ONE]),
})
RENWEN.append({"num": 67, "title": "社会政治理论的重构", "parts": ["社会政治理论的重构·序", "社会政治理论的重构·致谢", "社会政治理论的重构·导言", "社会政治理论的重构"], "author": "理查德·J·伯恩斯坦（Richard J. Bernstein）"})
