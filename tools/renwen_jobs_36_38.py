# 《人文与社会译丛》36、37、38 号（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json3638
import re as _re3638
_CL3638 = "/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛/"
_SUBN3638 = r"^[一二三四五六七八九十]{1,3}$"


def _bef3638(folder, page, how="first", thr=150, n=0, title="一"):
    """OCR 丢了居中的小节序号：按版面找位置——how="first" 取该页首个正文框；how="gap" 取该页第 n 个（自上而下，间距>thr）的空隙之后的框；生成 --bef 参数（只在本机读 json，不输出正文）"""
    j = _json3638.load(open(f"{_CL3638}{folder}/json/p{page:04d}.json", encoding="utf8"))
    bs = sorted([(b, t) for b, t in zip(j["boxes"], j["texts"]) if b[0] > 100 and b[1] > 100 and b[3] < j["H"] - 200], key=lambda z: z[0][1])
    if how == "first":
        t = bs[0][1].strip()
    elif how == "idx":
        t = bs[n][1].strip()
    else:
        gs = [i for i in range(1, len(bs)) if bs[i][0][1] - bs[i - 1][0][3] > thr]
        t = bs[gs[n]][1].strip()
    return ["--bef", f"{page}|^{_re3638.escape(t[:8])}|{title}"]


_F36 = "36、个体的社会"


def _scaled3638(folder, target=1764):
    """37 号扫描图只有 1111 像素宽，而 kawabata_stage.py 里的缩进、页边阈值按约 1764 宽定：生成一份按比例放大版面坐标的副本（<文件夹>·x），任务改读副本"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·x")
    if not (src / "json").exists():
        return folder + "·x"
    (dst / "json").mkdir(parents=True, exist_ok=True)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < (src / "full.txt").stat().st_mtime:
        shutil.copyfile(src / "full.txt", dst / "full.txt")
    for f in (src / "json").iterdir():
        g = dst / "json" / f.name
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime:
            continue
        j = _json3638.load(open(f, encoding="utf8"))
        k = target / j["W"]
        j["boxes"] = [[v * k for v in b] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * k)
        _json3638.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"


_C38 = [(16, "第一章 马基雅维里学说的双重性质"), (73, "第二章 马基雅维里的意图：《君主论》"), (122, "第三章 马基雅维里的意图：《李维史论》"), (273, "第四章 马基雅维里的学说")]


def _subat3638(*pairs):
    """--sub-at 参数：(页, 小题)，整行匹配（容忍行尾脚注号）"""
    out = []
    for pg, t in pairs:
        out += ["--sub-at", f"{pg}|{_re3638.escape(t)}[①-⑳\\ue000\\ue001\\d]*|{t}"]
    return out


_F37 = _scaled3638("37、传统的发明")
_C37 = [(8, "第一章 导论：发明传统"), (25, "第二章 传统的发明：苏格兰的高地传统"), (61, "第三章 从衰亡到景致：浪漫主义时期对威尔士历史的追寻"),
        (136, "第四章 仪式之背景、表演与意义：英国君主制与“传统的发明”，1820—1977年"), (223, "第五章 维多利亚时期印度的权威表象之确立"),
        (277, "第六章 殖民统治时期非洲传统的发明"), (345, "第七章 大规模生产传统：1870—1914年的欧洲")]
JOBS.update({
    "个体的社会·前言": ("36、个体的社会", ["--quote-block", "--pages", "8-11", "--first", "前言", "--drop-at", r"8|^(前|言.{0,4})$",
                                    "--circled-notes", "--drop", ONE]),
    "个体的社会": ("36、个体的社会", ["--quote-block", "--pages", "13-286", "--first", "第一编 个体的社会（1939）",
                              *at([(13, "第一编 个体的社会（1939）"), (89, "第二编 自我意识和人类形象诸问题（40—50年代）"), (91, "人类作为个体和社会的出自愿望和恐惧的自身形象"),
                                   (118, "沉思的石像"), (151, "社会进程中人的个体化"), (187, "第三编 我们—自我平衡中的演变（1987）"), (285, "编辑后记")]),
                              "--drop-at", r"13|^(第一编|个体的社会|[(（]1939[)）])$",
                              "--drop-at", r"89|^(自我意识和人类形象诸问题|[(（]40.*)$",
                              "--drop-at", r"91|^(人类作为个体和社会的出自|愿望和恐惧的自身形象[①②③]?)$",
                              "--drop-at", r"117|^第二编$",
                              "--drop-at", r"151|^第二编 自我意识和人类形象诸问题$",
                              "--drop-at", r"187|^(我们.自我平衡中的演变|[(（]1987[)）])$",
                              *_bef3638(_F36, 15), *_bef3638(_F36, 35, "gap", 200, 0, "二"),
                              *_bef3638(_F36, 91, "gap", 300, 0), *_bef3638(_F36, 99, "gap", 200, 0, "二"),
                              *_bef3638(_F36, 118, "gap", 250, 0), *_bef3638(_F36, 124, "gap", 200, 0, "二"),
                              *_bef3638(_F36, 151, "gap", 250, 0), *_bef3638(_F36, 153, "gap", 200, 0, "二"),
                              *_bef3638(_F36, 189), *_bef3638(_F36, 198, "gap", 200, 0, "二"),
                              "--heading", _SUBN3638, "--fold", _SUBN3638, "--circled-notes", "--drop", ONE]),
    "传统的发明": (_F37, ["--quote-block", "--pages", "8-402", "--skip-pages", "218-221,367-367,388-388,390-390", "--first", _C37[0][1], *at(_C37[1:]),
                     "--drop-at", r"8|^(第一章导论：发明传统|埃里克·霍布斯鲍姆)$",
                     "--drop-at", r"25|^(\d*\s*第二章.*|休·特雷弗.罗珀)$",
                     "--drop-at", r"61|^(第三章.*|对威尔士历史的追寻|普赖斯·摩根)$",
                     "--drop-at", r"136|^(第四章.*|英国君主制与“传统的发明”，|1820.*|大卫·卡纳迪恩)$",
                     "--drop-at", r"223|^(第五章.*|印度的权威表象之确立|博纳德·S.科恩)$",
                     "--drop-at", r"277|^(\d*\s*第六章.*|特伦斯·兰杰)$",
                     "--drop-at", r"345|^(第七章.*|1870.*年的欧洲|埃里克·霍布斯鲍姆)$",
                     *_bef3638("37、传统的发明", 136, "idx", n=5, title="一"),
                     *_subat3638((61, "快活的威尔士和它的逝去"), (81, "威尔士诗歌大会"), (88, "古代和现代的德鲁伊特"), (94, "凯尔特人的重新发现"), (110, "威尔士夫人"),
                                 (112, "新的威尔士英烈祠"), (118, "地方精神风景和神话"), (122, "文化的徽章"), (133, "结论：难以捕捉的猎物"),
                                 (223, "建构一种仪式风格过程中的文化矛盾"), (247, "帝国集会筹划者的意图"), (253, "殖民社会学与帝国集会"), (263, "圆形会场与位次"), (266, "帝国集会"), (274, "结论"),
                                 (277, "导论"), (279, "欧洲发明的传统和非洲帝国"), (289, "将非洲人纳入统治传统之中"), (300, "殖民地非洲的君主制新传统"),
                                 (311, "非洲人使用欧洲新传统的尝试"), (331, "非洲人对发明的习俗的使用"), (334, "年长者使用“传统”来反对年轻人"),
                                 (338, "男子运用“传统”来反对妇女"), (341, "运用“传统”反对臣民和外来移民"), (342, "结论")),
                     "--heading", _SUBN3638, "--fold", _SUBN3638,
                     *[x for _, t in _C37 for x in ("--run-head", t.replace(" ", ""))],
                     *[x for _, t in _C37 for x in ("--run-head", t)],
                     "--circled-notes", "--drop", ONE]),
    "关于马基雅维里的思考·前言": ("38、关于马基雅维里的思考", ["--quote-block", "--pages", "6-6", "--first", "前言", "--drop-at", r"6|^(前|言.{0,4})$", "--circled-notes", "--drop", ONE]),
    "关于马基雅维里的思考": ("38、关于马基雅维里的思考", ["--quote-block", "--pages", "8-486", "--first", "引言", *at(_C38),
                       "--drop-at", r"8|^言.{0,4}$", "--drop-at", r"16|^第一章.*$", "--drop-at", r"73|^(\d*\s*第二章.*)$",
                       "--drop-at", r"122|^第三章.*$", "--drop-at", r"273|^第四章.*$",
                       *[x for _, t in _C38 for x in ("--run-head", t.replace(" ", ""))],
                       *[x for _, t in _C38 for x in ("--run-head", t)],
                       "--header-min", "60", "--drop", r"^第[一二三四]章$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 36, "title": "个体的社会", "parts": ["个体的社会·前言", "个体的社会"], "author": "诺贝特·埃利亚斯（Norbert Elias）"})
RENWEN.append({"num": 37, "title": "传统的发明", "parts": ["传统的发明"], "author": "埃里克·霍布斯鲍姆（Eric Hobsbawm）、特伦斯·兰杰（Terence Ranger）"})
RENWEN.append({"num": 38, "title": "关于马基雅维里的思考", "parts": ["关于马基雅维里的思考·前言", "关于马基雅维里的思考"], "author": "利奥·施特劳斯（Leo Strauss）"})
