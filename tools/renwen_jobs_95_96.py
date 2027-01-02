# 《人文与社会译丛》95、96 号（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json9596
import re as _re9596


def _squash9596(folder, kink):
    """页很高（H≈2400~2600），正文下缘超过 2000：kawabata_stage 的 --quote-block 只看 300<y<2000 的行，页底的引文首行会漏掉。
    生成一份只压缩 y 坐标的版面副本（<文件夹>·x）：页眉 <300，正文 330..kink 压到 310..~1975，页码/脚注（>kink）推到 >2000；x 与框高不变"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·x")
    if not (src / "json").exists():
        return folder + "·x"
    (dst / "json").mkdir(parents=True, exist_ok=True)
    if not (dst / "full.txt").exists() or (dst / "full.txt").stat().st_mtime < (src / "full.txt").stat().st_mtime:
        shutil.copyfile(src / "full.txt", dst / "full.txt")
    k = (1975 - 310) / (kink - 330)
    f_ = lambda y: y * 310 / 330 if y < 330 else (310 + (y - 330) * k if y <= kink else 1975 + (y - kink) * 3)
    def _lcl(j):      # kawabata_stage 里 --quote-block 的正文左缘算法（版心宽行里最靠左、至少 4 行的一簇）；返回 (左缘, 右缘, 行高中位数)
        _w = [b for t, b in zip(j["texts"], j["boxes"]) if 300 < b[1] < 2000 and b[2] - b[0] > 700 and len(t.strip()) >= 6]
        if len(_w) < 5:
            return None
        hs = sorted(b[3] - b[1] for b in _w)
        mh = hs[len(hs) // 2]
        nw = [b for b in _w if abs((b[3] - b[1]) - mh) <= 0.18 * mh] or _w
        ls = sorted(b[0] for b in nw)
        return next((x for x in ls if sum(1 for y in ls if x - 12 <= y <= x + 24) >= 4), ls[0]), sorted(b[2] for b in nw)[len(nw) // 2], mh
    js = {}
    for f in (src / "json").iterdir():
        j = _json9596.load(open(f, encoding="utf8"))
        keep = [i for i, (t, b) in enumerate(zip(j["texts"], j["boxes"])) if not (_re9596.fullmatch(r"\s*\d{1,4}\s*", t) and 300 < f_(b[1]) < 2000)]      # 正文中间夹着的孤立页码/行号数字框会截断引文块的缩进续行：副本里去掉（full.txt 不变）
        j["boxes"] = [[b[0], f_(b[1]), b[2], f_(b[1]) + (b[3] - b[1])] for b in (j["boxes"][i] for i in keep)]
        j["texts"] = [j["texts"][i] for i in keep]
        js[f.name] = j
    par = {0: [], 1: []}
    for n, j in js.items():
        r = _lcl(j)
        if r:
            par[int(n[1:5]) % 2].append(r[0])
    Mp = {k: sorted(v)[len(v) // 2] for k, v in par.items() if v}
    for n, j in js.items():
        g = dst / "json" / n
        r = _lcl(j)
        M = Mp.get(int(n[1:5]) % 2)
        if r and M is not None and r[0] > M + 40:      # 整页几乎全是缩进的引文：正文左缘簇不足 4 行，左缘被误判成缩进处。补 5 个不含正文的虚框（只在副本的版面里，full.txt 不变）把左缘拉回
            body = sorted(b[1] for t, b in zip(j["texts"], j["boxes"]) if 300 < b[1] < 2000 and len(t.strip()) >= 3)
            first = [b for b in sorted(j["boxes"], key=lambda b: b[1]) if b[1] > 300 and b[2] - b[0] > 300]
            cont = bool(first) and 50 < first[0][0] - M <= 135
            y0 = 1993 if cont else 301
            for q in range(5):
                j["boxes"].append([M, y0 + q * 1.2, r[1], y0 + q * 1.2 + r[2]])
                j["texts"].append("000000")
        _json9596.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"


_F95 = _squash9596("95、哲学与治术：1572-1651", 2125)
_F96 = _squash9596("96、认同伦理学", 2110)
_C95 = [(47, "第二章 怀疑主义、斯多亚主义与“国家理性”"), (85, "第三章 新人文主义的传播"), (143, "第四章 其他的类型"),
        (306, "第七章 霍布斯"), (376, "结论")]
_H95 = []
for _t9596 in ["第一章文艺复兴的背景", "第二章怀疑主义、斯多亚主义与“国家理性”", "第三章新人文主义的传播", "第四章其他的类型", "第五章雨果·格劳修斯", "第五章雨果·格劳秀斯", "第六章英国革命", "第七章霍布斯", "结论", "哲学与治术：1572—1651"]:
    _H95 += ["--run-head", _t9596]

_C96 = [(347, "致谢")]
_X95 = ["--drop-at", r"15|^第一章$", "--drop-at", r"15|^文艺复兴的背景$",
        "--bef", "177|^共和主义$|第五章 雨果·格劳秀斯", "--drop-at", r"177|^第五章$", "--drop-at", r"177|^雨果·格劳秀斯$",
        "--bef", "228|^导言$|第六章 英国革命", "--drop-at", r"228|^第六章$", "--drop-at", r"228|^英国革命$"]
_X96 = ["--drop-at", r"21|^第一章$", "--drop-at", r"21|^个性伦理学$"]
for _p, _t, _s in [(66, "第二章 自主性及其批评者", "自主性要求什么"), (99, "第三章 认同的要求", "学习如何咒骂"), (160, "第四章 文化的麻烦", "制造差异"),
                   (210, "第五章 塑造灵魂", "灵魂与国家"), (278, "第六章 有根基的世界主义", "一个世界网络")]:
    _X96 += ["--bef", f"{_p}|^{_s}$|{_t}", "--drop-at", rf"{_p}|^第[一二三四五六七八九十]章$", "--drop-at", rf"{_p}|^{_t.split(' ', 1)[1]}$"]
_X96 += ["--sub-at", r"120|^自主论、多元主义和中立性$|自主论、多元主义和中立性", "--sub-at", r"124|^第一修正案的例子.调和论者的方案$|第一修正案的例子：调和论者的方案",
         "--sub-at", r"167|^文化是一种善吗？$|文化是一种善吗？", "--sub-at", r"328|^竞争性的善，竞争性的上帝$|竞争性的善，竞争性的上帝", "--drop-at", r"296|^三$"]
_H96 = []
for _t9596 in ["第一章个性伦理学", "第二章自主性及其批评者", "第三章认同的要求", "第四章文化的麻烦", "第五章塑造灵魂", "第六章有根基的世界主义", "认同伦理学", "前言"]:
    _H96 += ["--run-head", _t9596]

JOBS.update({
    "哲学与治术·前言": (_F95, ["--quote-block", "--pages", "7-13", "--first", "前言", "--mid-sub", "--mid-rel", "--circled-notes", "--drop", r"^前言$", "--drop", ONE]),
    "哲学与治术": (_F95, ["--quote-block", "--pages", "15-378", "--first", "第一章 文艺复兴的背景", *at(_C95), *_X95, "--mid-sub", "--mid-rel", *_H95, "--circled-notes", "--drop", ONE]),
    "认同伦理学·前言": (_F96, ["--quote-block", "--pages", "10-20", "--first", "前言", "--mid-sub", "--mid-rel", "--circled-notes", "--drop", r"^前言$", "--drop", ONE]),
    "认同伦理学": (_F96, ["--quote-block", "--pages", "21-349", "--first", "第一章 个性伦理学", *at(_C96), *_X96, "--mid-sub", "--mid-rel", *_H96, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 95, "title": "哲学与治术：1572-1651", "parts": ["哲学与治术·前言", "哲学与治术"], "author": "理查德·塔克（Richard Tuck）"})
RENWEN.append({"num": 96, "title": "认同伦理学", "parts": ["认同伦理学·前言", "认同伦理学"], "author": "夸梅·安东尼·阿皮亚（Kwame Anthony Appiah）"})
