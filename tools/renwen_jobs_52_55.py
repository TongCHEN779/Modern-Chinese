# 《人文与社会译丛》52、53、54、55 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json52


def _prep52(folder, pages):
    """52 号个别页的块引文缩进很深（>400px，超出 --quote-block 的 150~400 窗口）：复制一份 json，把这些页里深缩进的首行左缘改成 L+250、其后接续行改成 L+100（只改 x0，文字不动）"""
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
        if g.exists() and g.stat().st_mtime >= f.stat().st_mtime and f.name[1:5].isdigit() and int(f.name[1:5]) not in pages:
            continue
        j = _json52.load(open(f, encoding="utf8"))
        if f.name[1:5].isdigit() and int(f.name[1:5]) in pages:
            bs = [(i, b, t) for i, (b, t) in enumerate(zip(j["boxes"], j["texts"])) if 300 < b[1] < 2250]
            wide = [(b, t) for _, b, t in bs if len(t) >= 14]
            L = sorted(b[0] for b, _ in wide)[len(wide) // 4]
            R = sorted(b[2] for b, _ in wide)[-len(wide) // 4 - 1]
            bs.sort(key=lambda z: z[1][1])
            cont = False
            for i, b, t in bs:
                ind = b[0] - L
                if len(t) >= 6 and ind > 400:
                    w = b[2] - b[0]
                    j["boxes"][i] = [L + 250, b[1], b[2], b[3]]
                    cont = b[2] >= R - 70
                elif cont and len(t) >= 3 and ind > 130:
                    w = b[2] - b[0]
                    j["boxes"][i] = [L + 100, b[1], b[2], b[3]]
                    cont = b[2] >= R - 70
                else:
                    cont = False
        _json52.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"


_F52 = "52、象征交换与死亡"
_FX52 = _prep52(_F52, {248, 283, 304})
import re
_SA52 = []
for _p, _t in [(27, '价值的结构革命'), (33, '生产的终结'), (37, '劳动'), (49, '工资'), (51, '货币'), (55, '罢工'), (57, '工会的剖析'), (59, '无产阶级的堕落'), (61, '为罢工而罢工'), (62, '生产的系谱学'), (64, '1968年5月：生产的幻觉'), (66, '作为仿真模式的政治经济学'), (81, '劳动与死亡'), (91, '仿象的三个等级'), (92, '仿大理石天使'), (97, '自动木偶与机器人'), (100, '工业仿象'), (104, '代码的形而上学'), (112, '触觉与数字'), (127, '仿真的超级现实主义'), (135, '冷酷的杀手或符号的起义'), (149, '常见的轻浮'), (153, '时尚的“结构”'), (157, '符号的浮动'), (159, '时尚的“冲动”'), (164, '改变的性别'), (169, '不可颠覆性'), (173, '标记的身体'), (180, '次级裸体'), (185, '“脱衣舞”'), (192, '受到诱导的自恋'), (196, '乱伦的操纵'), (199, '身体的模式'), (201, '“菲勒斯汇兑本位制”'), (205, '身体的煽动性'), (211, '庄子的屠夫'), (217, '死人的引渡'), (220, '死后的生存或等价的死亡'), (221, '墓外贫民窟'), (224, '死亡的权力'), (227, '原始秩序中的死亡交换'), (230, '象征、真实、想像'), (232, '不可避免的交换'), (234, '潜意识与原始秩序'), (242, '化身与人格分裂'), (254, '死亡冲动'), (264, '巴塔耶作品中的死亡'), (271, '准时死亡与生理死亡'), (273, '事故与灾难'), (276, '“自然”死亡'), (278, '老年与第三年龄'), (279, '自然死亡与牺牲'), (283, '死刑'), (299, '安全的讹诈'), (304, '殡仪馆与墓室'), (307, '疏远的死亡'), (308, '疾病的交换'), (310, '性化的死亡与致死的性'), (317, '易位书写'), (322, '作为价值毁灭的诗歌'), (333, '易位主题的终结'), (340, '九十亿个上帝之名'), (345, '语言学的想像'), (360, '笑话或弗洛伊德的经济学幻想'), (375, '反唯物主义语言理论'), (380, '超越潜意识')]:
    _SA52 += ["--sub-at", f"{_p}|^" + re.sub(r"[“”\"]", ".", re.escape(_t)).replace("\\.", ".") + f"$|{_t}"]
JOBS.update({
    "象征交换与死亡·前言": (_F52, ["--quote-block", "--pages", "10-16", "--first", "前言", "--circled-notes", "--drop", ONE]),
    "象征交换与死亡": (_FX52, ["--quote-block", "--pages", "25-381", "--first", "一 生产的终结",
        *at([(25, "一 生产的终结"), (89, "二 仿象的等级"), (147, "三 时尚或代码的仙境"), (171, "四 身体或符号的尸体"), (215, "五 政治经济学与死亡"), (315, "六 上帝之名的毁灭")]),
        *_SA52, "--drop-at", r"148|^-一-$", "--drop-at", r"171|^身体或符号的尸体$", "--drop-at", r"173|^身体或符号的尸体$", "--drop-at", r"227|^政治经济学与死广$", "--drop-at", r"83|^生的终结$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 52, "title": "象征交换与死亡", "parts": ["象征交换与死亡·前言", "象征交换与死亡"], "author": "让·波德里亚（Jean Baudrillard）"})

# ---- 53、自由及其背叛：人类自由的六个敌人
_F53 = "53、自由及其背叛：人类自由的六个敌人"
JOBS.update({
    "自由及其背叛·前言": (_F53, ["--quote-block", "--pages", "7-16", "--first", "重印说明", *at([(8, "编者前言")]), "--fix", "2001年5月目录=>2001年5月", "--circled-notes", "--drop", ONE]),
    "自由及其背叛": (_F53, ["--quote-block", "--pages", "18-162", "--first", "导论",
        *at([(18, "导论"), (27, "爱尔维修"), (42, "卢梭"), (64, "费希特"), (88, "黑格尔"), (117, "圣西门"), (140, "迈斯特")]),
        "--drop-at", r"66|^(?:费希特|一)$", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 53, "title": "自由及其背叛：人类自由的六个敌人", "parts": ["自由及其背叛·前言", "自由及其背叛"], "author": "以赛亚·伯林（Isaiah Berlin）"})

# ---- 54、启蒙的三个批评者（扫描图只有 1061 像素宽：生成按比例放大版面坐标的副本再读）
import json as _json54


def _scaled54(folder, target=1764):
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
        j = _json54.load(open(f, encoding="utf8"))
        k = target / j["W"]
        j["boxes"] = [[v * k for v in b] for b in j["boxes"]]
        j["W"], j["H"] = target, round(j["H"] * k)
        _json54.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"


_F54 = "54、启蒙的三个批评者"
_FX54 = _scaled54(_F54)
_SUBN54 = r"^[一二三四五六七八九十]{1,3}$"
JOBS.update({
    "启蒙的三个批评者·前言": (_FX54, ["--quote-block", "--pages", "7-10", "--first", "编者前言", "--circled-notes", "--drop", ONE]),
    "启蒙的三个批评者": (_FX54, ["--quote-block", "--pages", "17-405", "--first", "维柯与赫尔德",
        *at([(17, "维柯与赫尔德"), (19, "维柯与赫尔德：作者前言"), (21, "引言"), (37, "维柯的哲学思想"), (146, "维柯的知识理论及其源头"), (195, "赫尔德和启蒙运动"),
             (277, "北方的巫师"), (279, "北方的巫师：编者前言"), (283, "北方的巫师：德语版前言"), (288, "北方的巫师：作者前言"),
             (291, "第一章 引言"), (295, "第二章 生平"), (310, "第三章 核心"), (314, "第四章 启蒙运动"), (318, "第五章 知识"), (354, "第六章 语言"), (372, "第七章 创造性的天才"), (384, "第八章 政治"), (389, "第九章 结论"), (403, "附录 第六章附记")]),
        "--drop-at", r"164|^源头$", "--drop-at", r"369|^第六章语言$", "--fix", "^(1994年2月)\\d{3}$=>\\1",
        "--heading", _SUBN54, "--fold", _SUBN54, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 54, "title": "启蒙的三个批评者", "parts": ["启蒙的三个批评者·前言", "启蒙的三个批评者"], "author": "以赛亚·伯林（Isaiah Berlin）"})

# ---- 55、运动中的力量：社会运动与斗争政治
import re as _re55
import statistics as _st55

_F55 = "55、运动中的力量：社会运动与斗争政治"
_FIG55 = (59, 115, 125, 140, 199, 219, 264)      # 整页表/图：只剩单元格碎片、题注


_SPLIT55 = []


def _pages55():
    t = open(ROOT + _F55 + "/full.txt", encoding="utf8").read()
    return {int(m.group(1)): [l.strip() for l in m.group(2).split("\n") if l.strip()] for m in _re55.finditer(r"\[p(\d+)\]\n(.*?)(?=\n\[p|\Z)", t, _re55.S)}


def _subs55(lo=17, hi=298):
    """按版面找小标题：与正文左缘对齐、不带标点、3~24 字的短框，且上方空一行以上（只在本机读 json，不输出正文）；返回 --sub-at 参数"""
    d = ROOT + _F55
    pgs = _pages55()
    out = []
    pun = _re55.compile(r"[。；！？”“]")
    for p in range(lo, hi + 1):
        if p in _FIG55:
            continue
        try:
            j = _json54.load(open(f"{d}/json/p{p:04d}.json", encoding="utf8"))
        except Exception:
            continue
        bs = sorted([(b, t.strip()) for b, t in zip(j["boxes"], j["texts"]) if t.strip() and 250 < b[1] < 2330 and b[0] > 150], key=lambda z: z[0][1])
        wide = [b for b, t in bs if len(t) >= 22] or [b for b, t in bs if len(t) >= 14]
        if len(wide) < 3:
            continue
        L = sorted(b[0] for b in wide)[len(wide) // 5]
        R = sorted(b[2] for b in wide)[len(wide) * 4 // 5]
        ys = [bs[i + 1][0][1] - bs[i][0][1] for i in range(len(bs) - 1) if len(bs[i][1]) >= 22 and len(bs[i + 1][1]) >= 22]
        pitch = _st55.median(ys) if ys else 74
        for i, (b, t) in enumerate(bs):
            c0 = _re55.sub(r"[①-⑳\s]", "", t)
            if not (3 <= len(t) <= 24 or c0 == "结论") or pun.search(t) or _re55.fullmatch(r"[\d\s.]+", t):
                continue
            if b[0] > L + 30 or b[2] > R - 250:
                continue
            gp = (b[1] - bs[i - 1][0][1]) if i > 0 else 999
            gn = (bs[i + 1][0][1] - b[1]) if i + 1 < len(bs) else 999
            if _re55.search(r"[，：]", t) and gn > 1.4 * pitch:
                continue
            if gp >= 1.3 * pitch or (i == 0 and gn >= 1.2 * pitch):
                c = _re55.sub(r"[①-⑳\s]", "", t)
                rx = f"^.{{0,8}}{_re55.escape(c)}[①-⑳\ue000\ue001\\d]*$"
                if any(_re55.fullmatch(rx, l) for l in pgs.get(p, [])):
                    out += ["--sub-at", f"{p}|{rx}|{c}"]
                else:      # OCR 把小标题与前后的正文粘成一行：记下来，由 _prep55 在 full.txt 的副本里把它切成单独一行
                    pp = p
                    for q in (p, p - 1, p + 1):
                        if any(c in l and len(l) > len(c) + 2 for l in pgs.get(q, [])):
                            _SPLIT55.append((q, c))
                            pp = q
                            break
                    out += ["--sub-at", f"{pp}|{rx}|{c}"]
    return out


_SUBS55 = _subs55() + ["--sub-at", "207|^.{0,8}之间和斗争周期内$|斗争周期之间和斗争周期内"]      # 页首的小题以“斗争周期”起头，被 --run-head 吃掉了前半
def _prep55(folder):
    """full.txt 的副本：把与前后正文粘成一行的小标题切成单独一行（json 仍用原目录的符号链接）"""
    import os
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·x")
    if not (src / "json").exists():
        return folder + "·x"
    dst.mkdir(exist_ok=True)
    if not (dst / "json").exists():
        os.symlink(os.path.realpath(src / "json"), dst / "json")
    pgs, out = _pages55(), []
    sp = {}
    for p, c in _SPLIT55:
        sp.setdefault(p, []).append(c)
    for p in sorted(pgs):
        out.append(f"[p{p:04d}]")
        for l in pgs[p]:
            ls_ = [l]
            for c in sp.get(p, []):
                nl = []
                for x in ls_:
                    m = x.find(c)
                    if m >= 0 and len(x) > len(c) + 2 and x != c:
                        nl += [y for y in (x[:m].strip(), c, x[m + len(c):].strip()) if y]
                    else:
                        nl.append(x)
                ls_ = nl
            out += ls_
    (dst / "full.txt").write_text("\n".join(out) + "\n", encoding="utf8")
    return folder + "·x"


_FX55 = _prep55(_F55)
_FG55 = []
for _p55 in _FIG55:
    _FG55 += ["--drop-at", rf"{_p55}|^(?:[图表]\s*\d.*|(?!.*[。！？”]$).{{1,14}})$"]
_RH55 = []
for _t55 in ["斗争政治和社会运动", "模式化集体行动", "出版和结社", "国家创建和社会运动", "政治机遇和限制", "斗争行动", "构造斗争", "动员结构和斗争政治", "斗争周期", "争取改革", "跨国斗争", "结论：社会运动的未来"]:
    _RH55 += ["--run-head", _t55]
JOBS.update({
    "运动中的力量·前言": (_FX55, ["--quote-block", "--pages", "7-13", "--first", "前言", *at([(7, "前言"), (10, "致谢")]), "--circled-notes", "--drop", ONE]),
    "运动中的力量": (_FX55, ["--quote-block", "--pages", "17-298", "--first", "导论",
        *at([(17, "导论"), (29, "一 斗争政治和社会运动"), (53, "第一部分 现代社会运动的诞生"), (55, "二 模式化集体行动"), (75, "三 出版和结社"), (90, "四 国家创建和社会运动"),
             (109, "第二部分 从斗争到社会运动"), (111, "五 政治机遇和限制"), (138, "六 斗争行动"), (158, "七 构造斗争"), (181, "八 动员结构和斗争政治"),
             (203, "第三部分 运动的动力"), (205, "九 斗争周期"), (232, "十 争取改革"), (253, "十一 跨国斗争"), (279, "结论：社会运动的未来")]),
        "--drop-at", r"53|^现代社会运动的诞生$", "--drop-at", r"109|^从斗争到社会运动$", "--drop-at", r"203|^运动的动力$", "--drop-at", r"90|^276277\)$", "--drop-at", r"110|^一$", "--drop-at", r"158|^一$", "--drop-at", r"173|^四$",
        *_FG55, "--drop-figs", r"^[图表]\s*\d+[.．]\d+", *_RH55, *_SUBS55,
        "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 55, "title": "运动中的力量：社会运动与斗争政治", "parts": ["运动中的力量·前言", "运动中的力量"], "author": "西德尼·塔罗（Sidney Tarrow）"})
