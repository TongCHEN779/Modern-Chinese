import json as _json97
import re as _re97


def _scalex97(folder, target=1764):
    """97 号扫描图只有 1334 宽，kawabata_stage 的缩进阈值按约 1764 宽定的：生成一份只把版面 x 坐标按比例放大的副本（<文件夹>·x；y 不动，保证 300<y<2000 的判定不变）"""
    import shutil
    from pathlib import Path as _P
    src, dst = _P(ROOT + folder), _P(ROOT + folder + "·x")
    if not (src / "json").exists():
        return folder + "·x"
    (dst / "json").mkdir(parents=True, exist_ok=True)
    _ft = _re97.split(r"(\[p\d{4}\]\n?)", (src / "full.txt").read_text(encoding="utf8"))      # [前缀, 标记, 页文, 标记, 页文…]
    _pgi = {int(_re97.match(r"\[p(\d{4})\]", _ft[i]).group(1)): i + 1 for i in range(1, len(_ft), 2)}
    _nmerge = 0
    import statistics as _st
    import difflib
    J = {}
    for f in (src / "json").iterdir():
        J[int(f.stem[1:])] = _json97.load(open(f, encoding="utf8"))
    _wide = lambda j: [b for b, t in zip(j["boxes"], j["texts"]) if 300 < b[1] < 2000 and b[2] - b[0] > 530 and len(t.strip()) >= 6]
    _marg = {}      # 奇偶页各自的正文左右缘（取宽行的中位数）
    for par in (0, 1):
        xs = [(_st.median(b[0] for b in w), _st.median(b[2] for b in w)) for q, j in J.items() if q % 2 == par and 20 <= q <= 690 and len(w := _wide(j)) >= 12]
        _marg[par] = (_st.median(x[0] for x in xs), _st.median(x[1] for x in xs))
    for q, j in sorted(J.items()):
        g = dst / "json" / f"p{q:04d}.json"
        k = target / j["W"]
        boxes, texts, scores = list(j["boxes"]), list(j["texts"]), list(j["scores"])
        # 整页几乎都是缩进的诗行（宽行 <5）时 kawabata_stage 会把诗行的缩进当成正文左缘：在副本里补一个只在版面里存在的占位框（y≤300，不在正文区），给出该页（按奇偶）真实的左右缘
        if 20 <= q <= 693 and len(_wide(j)) < 5 and sum(1 for t in texts if len(t.strip()) >= 6) >= 6:
            L0, R0 = _marg[q % 2]
            boxes.append([L0, 280, R0, 320])
            texts.append("占位占位占位占位占位占位")
            scores.append(1.0)
        # 文字绕图排在图的右侧时是一条窄栏（x0 远离左缘、右缘齐版心）：stage 只认左侧窄栏，右侧窄栏的折行会各成一段。在副本里把这样的连续窄行并成一行（full.txt 与版面框同步改），段首缩进的另起一行
        if 20 <= q <= 693 and q in _pgi:
            L0, R0 = _marg[q % 2]
            order = sorted(range(len(boxes)), key=lambda i: boxes[i][1])
            lines_ = _ft[_pgi[q]].split("\n")
            def _isn(i):
                b = boxes[i]; t = texts[i].strip()
                return 300 < b[1] < 2000 and 2 <= len(t) <= 16 and b[0] > L0 + 330 and b[2] > R0 - 130 and b[0] < R0 - 60 and not t.isdigit()
            runs, cur = [], []
            for i in order:
                if boxes[i][0] >= R0 - 5 and len(texts[i].strip()) <= 4:
                    continue      # 版心右侧的零星边框（注号）：不打断窄栏
                if cur and boxes[i][2] < min(boxes[k][0] for k in cur) - 10:
                    continue      # 图左边的文字（与窄栏同高）：不打断窄栏
                if _isn(i):
                    cur.append(i)
                elif cur and 300 < boxes[i][1] < 2000 and 2 <= len(texts[i].strip()) <= 16 and abs(boxes[i][0] - min(boxes[k][0] for k in cur)) <= 30 and boxes[i][2] < R0 - 130 \
                        and boxes[i][0] > L0 + 330 and not texts[i].strip().isdigit():
                    cur.append(i)      # 段末的短行：右缘不齐，但与窄栏左缘对齐
                else:
                    if len(cur) >= 3:
                        runs.append(cur)
                    cur = []
            if len(cur) >= 3:
                runs.append(cur)
            drop_b, add_b = set(), []
            for r in runs:
                x_min = min(boxes[i][0] for i in r)
                groups = []
                for n_, i in enumerate(r):
                    if not groups or boxes[i][0] - x_min > 25 or boxes[r[n_ - 1]][2] < R0 - 130:
                        groups.append([i])      # 缩进行、或上一行是段末短行：新段
                    else:
                        groups[-1].append(i)
                # 第一个窄行若不缩进，是上一段的接续：并入同一组即可
                for g_ in groups:
                    ts = [texts[i].strip() for i in g_]
                    idxs, pos, mb = [], 0, []
                    for n2_, t_ in enumerate(ts):      # json 文字与 full.txt 个别行有出入（OCR 后处理）、窄栏之间还夹着图左边的文字行：按顺序往后找，精确相等或相似度 ≥0.6
                        kk = next((k for k in range(pos, min(pos + len(ts) + 8, len(lines_))) if lines_[k] != "\0" and lines_[k].strip() == t_), None)
                        if kk is None:
                            kk = next((k for k in range(pos, min(pos + len(ts) + 8, len(lines_))) if lines_[k] != "\0" and difflib.SequenceMatcher(None, lines_[k].strip(), t_).ratio() >= 0.6), None)
                        if kk is None:
                            continue      # 该框的文字在 full.txt 里没有（个别行被后处理改过或并掉）：跳过
                        idxs.append(kk)
                        mb.append(g_[n2_])
                        pos = kk + 1
                    ok = len(idxs) >= 2
                    if ok:
                        ts = [lines_[k].strip() for k in idxs]
                        lines_[idxs[0]] = "".join(ts)
                        for k in idxs[1:]:
                            lines_[k] = "\0"
                    if ok:
                        _nmerge += 1
                        drop_b |= set(mb)
                        add_b.append(([L0 + (60 if boxes[mb[0]][0] - x_min > 25 else 0), boxes[mb[0]][1], R0, boxes[mb[-1]][3]], "".join(ts)))
            if drop_b:
                keep = [i for i in range(len(boxes)) if i not in drop_b]
                boxes = [boxes[i] for i in keep] + [a for a, _ in add_b]
                texts = [texts[i] for i in keep] + [t for _, t in add_b]
                scores = [scores[i] for i in keep] + [1.0] * len(add_b)
                _ft[_pgi[q]] = "\n".join(l for l in lines_ if l != "\0")
        j = dict(j, boxes=[[b[0] * k, b[1], b[2] * k, b[3]] for b in boxes], texts=texts, scores=scores, W=target)
        _json97.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    (dst / "full.txt").write_text("".join(_ft), encoding="utf8")
    print(f"97 号：右侧窄栏并行 {_nmerge} 组", file=__import__("sys").stderr)
    return folder + "·x"


_F97 = _scalex97("97、风景与记忆")
_C97 = [(17, "导言"), (37, "第一部分 木"), (39, "序 路漫漫兮"), (56, "第一章 立陶宛野牛的国度"), (99, "第二章 林中小径：穿越森林的小道"), (170, "第三章 绿林中的自由"),
        (229, "第四章 青翠的十字架"), (297, "第二部分 水"), (299, "第五章 意识之流"), (371, "第六章 血流"), (463, "第三部分 石"),
        (465, "第七章 狄诺克拉底与道士：至高，至福，至大"), (537, "第八章 帝国之巅，理智之渊"), (617, "第四部分 木、水、石"), (619, "第九章 重塑阿卡狄亚")]
_H97 = []
for _p97, _t97 in _C97:
    if "章" in _t97[:5] and not _t97.startswith("第四章"):      # 第四章的章题与其第四节题相同：run-head 会把页首的“第四节青翠的十字架”误当页眉删掉，第四章靠自动页眉
        _H97 += ["--run-head", _t97.replace(" ", "")]
_X97 = []      # 章题页上“章题+第一节题”都是 ≤8 字的短行，--at 会把第一节题当碎片吞掉：这三章不用 --at，改 --bef + 丢碎片 + --sub-at
for _p97, _c97, _t97, _s97 in [(170, "三", "绿林中的自由", "第一节绿林好汉"), (229, "四", "青翠的十字架", "第一节灰熊"), (299, "五", "意识之流", "第一节神话之流")]:
    _X97 += ["--bef", f"{_p97}|^第{_c97}章$|第{_c97}章 {_t97}", "--drop-at", f"{_p97}|^第{_c97}章$", "--drop-at", f"{_p97}|^{_t97}$",
             "--sub-at", f"{_p97}|^{_s97}$|{_s97[:3]} {_s97[3:]}"]
_C97X = [x for x in _C97 if x[0] not in (170, 229, 299)]
_D97 = []
for _p97 in [27, 48, 49, 50, 57, 89, 334, 517, 563, 677]:       # mingzhu_clean 把孤立的页内数字改成了汉字数字：丢掉
    _D97 += ["--drop-at", rf"{_p97}|^[一二三四五六七八九十]{{1,3}}$"]
for _p97 in [175, 310, 419, 445, 449, 534, 560, 593, 607]:      # 版面上的装饰“十十”
    _D97 += ["--drop-at", rf"{_p97}|^[十+]{{1,3}}$"]

JOBS.update({
    "风景与记忆": (_F97, ["--quote-block", "--pages", "17-693", "--first", "导言", *at(_C97X), *_X97, *_H97, *_D97,
                       "--fix", r"(?<=[。！？”’）…，；：、])\d{1,3}(?!\d|世|年|月|日|个|位|名|次|岁|点|米|公|英|里|分|秒|周|层|条|座|枚|只|张|人|倍|%|％|[-–—]\d)=>",      # 章末尾注的上标号被 OCR 成紧跟句读的小数字（尾注 696 页起未收）：去掉
                       "--fix", r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+=>",
                       "--fix", r"\s*第四章\s*青翠的十字架\s*=>", "--fix", r"序路漫漫兮=>", "--fix", r"动脉一干流=>动脉—干流", "--fix", r"\s*第六章\s*血流$=>", "--drop-at", "99|^林中小径：穿越森林的小道$",      # 页眉粘进跨页段落（第四章不设 --run-head，见上）
                       "--fix", r"(?<![《“「])\s*风景与记忆\s*(?![》”」])=>",      # 偶数页页眉“风景与记忆”被 OCR 粘进了跨页段落的行中/行尾（full.txt 里每页一两处）
                       "--fix", r"^(第[一二三四五六七八九十]{1,3}节)(?=\S)(?=.{1,30}$)=>\1 ",
                       "--heading", r"^第[一二三四五六七八九十]{1,3}节\s*.{1,30}$", "--fold", r"^第[一二三四五六七八九十]{1,3}节\s*.{1,30}$",
                       "--drop-figs", r"^[图表][一二三四五六七八九十\d]+[：:]", "--drop", ONE]),
})
RENWEN.append({"num": 97, "title": "风景与记忆", "parts": ["风景与记忆"], "author": "西蒙·沙玛（Simon Schama）"})
