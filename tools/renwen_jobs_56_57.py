# 《人文与社会译丛》56、57 号（exec 在 mingzhu_jobs.py 的命名空间里）
import json as _json5657
import re as _re5657


def _figup5657(folder, pages, cap=r"^图\s*\d+\.\d+\s"):
    """图的题注排在图的下面：按版面把题注上方、窄而短的图中文字碎片逐行 --drop-at（只在本机读 json，不输出正文）"""
    out = []
    for p in pages:
        j = _json5657.load(open(f"{ROOT}{folder}/json/p{p:04d}.json", encoding="utf8"))
        bs = sorted(((b, t.strip()) for b, t in zip(j["boxes"], j["texts"]) if t.strip()), key=lambda z: z[0][1])
        wide = sorted(b[2] - b[0] for b, t in bs if len(t) >= 20)
        W = wide[len(wide) // 2] if wide else 1100
        k = next((i for i, (b, t) in enumerate(bs) if _re5657.match(cap, t)), None)
        if k is None:
            continue
        seen = set()
        for b, t in reversed(bs[:k]):
            if len(t) >= 18 and (b[2] - b[0]) > 0.6 * W:
                break
            if b[1] < 200:
                continue
            seen.add(t)
        out += ["--drop-at", f"{p}|^" + "$|^".join((r"\d+|[一二三四五六七八九十〇零]{1,3}" if t.isdigit() else _re5657.escape(t)) for t in sorted(seen)) + "$"] if seen else []
    return out
_C56 = [(18, "第一部分 问题何在？"), (20, "一 他们为何怒吼？"), (65, "二 斗争的轮廓"), (108, "三 比较、机制与事件"),
        (130, "第二部分 尝试性的解决之道"), (132, "四 比较视角下的动员"), (177, "五 斗争行动"), (227, "六 斗争的转变"),
        (270, "第三部分 应用与结论"), (272, "七 革命的轨迹"), (297, "八 民族主义、民族解体与斗争"), (351, "九 斗争的民主化"), (408, "十 结论")]
_FIG56 = r"^[图表]\s*\d{1,2}\.\d{1,2}(?:\s+|斗争事件|促进)"
_F56 = "56、斗争的动力"
_D56 = _figup5657(_F56, [38, 74, 118, 194, 199, 355, 359, 363, 445])
for _p, _t in _C56:
    if not _t.startswith("第") and len(_t) > 8:
        _D56 += ["--drop-at", rf"{_p}|^[一二三四五六七八九十1I]?\s*{_t.split(' ', 1)[1]}$"]
_P56 = []
for _p, _t, _s in [(18, "第一部分", "问题何在？"), (130, "第二部分", "尝试性的解决之道"), (270, "第三部分", "应用与结论")]:
    _P56 += ["--bef", f"{_p}|^{_s}$|{_t}", "--drop-at", f"{_p}|^{_t}$"]
JOBS.update({
    "斗争的动力·前言": ("56、斗争的动力", ["--pages", "9-16", "--first", "前言与致谢", "--circled-notes", "--drop", ONE]),
    "斗争的动力": ("56、斗争的动力", ["--quote-block", "--pages", "18-465", "--first", "第一部分 问题何在？", *at(_C56), *_D56,
                                  "--mid-sub", "--mid-rel", "--drop-figs", _FIG56, "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 56, "title": "斗争的动力", "parts": ["斗争的动力·前言", "斗争的动力"], "author": "查尔斯·蒂利（Charles Tilly）、道格·麦克亚当（Doug McAdam）、西德尼·塔罗（Sidney Tarrow）"})


# ---- 57、善的脆弱性 ----
_F57 = "57、善的脆弱性：古希腊悲剧和哲学中的运气与伦理"
_C57 = [(68, "第一章 运气与伦理"), (96, "0第一部分 悲剧：脆弱性和雄心"), (98, "第二章 埃斯库罗斯与实践冲突"),
        (133, "第三章 索福克勒斯的《安提戈涅》：冲突、视觉与简单化"), (176, "第一部分 结论"),
        (178, "0第二部分 柏拉图：善没有脆弱性吗？"), (180, "第二部分 导论"), (183, "第四章 《普罗泰戈拉篇》：一种实践推理的科学"),
        (229, "插曲一 柏拉图的反悲剧戏剧"), (248, "第五章 《理想国》：真实价值与完美立场"),
        (286, "第六章 阿尔西比亚德斯的讲演：对《会饮篇》的一个解读"), (337, "第七章 “这故事不是真的”：《斐德罗篇》中的癫狂、理性和改变论调"),
        (384, "0第三部分 亚里士多德：好的人类生活的脆弱性"), (386, "第三部分 导论"), (390, "第八章 拯救亚里士多德的现象"),
        (425, "第九章 理性动物与行动的说明"), (464, "第十章 非科学的慎思"), (504, "第十一章 好的人类生活的脆弱性：活动与灾难"),
        (541, "第十二章 好的人类生活的脆弱性：关系性的善"), (586, "第三部分附录 人与神"), (594, "插曲二 运气与悲剧情感"),
        (620, "收场白 悲剧"), (621, "第十三章 背叛协定：对欧里庇得斯的《赫卡柏》的一个解释")]


def _tbl5657(folder, page, y0, y1):
    """页内一段表格（按版面 y 范围）的碎片逐行 --drop-at"""
    j = _json5657.load(open(f"{ROOT}{folder}/json/p{page:04d}.json", encoding="utf8"))
    ts = sorted({t.strip() for b, t in zip(j["boxes"], j["texts"]) if t.strip() and y0 <= b[1] <= y1})
    return ["--drop-at", f"{page}|^" + "$|^".join((r"\d+|[一二三四五六七八九十〇零]{1,3}" if t.isdigit() else _re5657.escape(t)) for t in ts) + "$"] if ts else []


def _bigdrop5657(folder, pages, hmin=58, ymax=1000):
    """章（部）题页：字号明显大于正文的标题框（常被拆成几行或 OCR 成碎片）逐行 --drop-at"""
    out = []
    for p in pages:
        j = _json5657.load(open(f"{ROOT}{folder}/json/p{p:04d}.json", encoding="utf8"))
        ts = sorted({t.strip() for b, t in zip(j["boxes"], j["texts"]) if t.strip() and b[3] - b[1] >= hmin and b[1] < ymax and not t.strip().isdigit()})
        if ts:
            out += ["--drop-at", f"{p}|^" + "$|^".join(_re5657.escape(t) for t in ts) + "$"]
    return out


JOBS.update({
    "善的脆弱性·前言": (_F57, ["--pages", "10-54", "--first", "修订版序言", *at([(10, "修订版序言"), (50, "第一版序言"), (51, "致谢")]), "--circled-notes", "--drop", ONE]),
    "善的脆弱性": (_F57, ["--quote-block", "--pages", "68-659", "--first", "第一章 运气与伦理", *at(_C57), *_bigdrop5657(_F57, [p for p, _ in _C57]),
                        "--sub-at", "355|^[2二]$|二", *_tbl5657(_F57, 197, 500, 1160), "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 57, "title": "善的脆弱性：古希腊悲剧和哲学中的运气与伦理", "parts": ["善的脆弱性·前言", "善的脆弱性"], "author": "玛莎·纳斯鲍姆（Martha C. Nussbaum）"})
