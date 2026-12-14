#!/usr/bin/env python3
"""本地整理脚本：把 OCR 的 full.txt（含 [pNNNN] 页标记）某个页范围，整理成暂存文件
（# 节 / 原： 行），供 build_kawabata.py 使用。只在你自己的电脑上运行；文本不经过 Claude。

用法：
  python3 tools/kawabata_stage.py --src "<含 full.txt 的文件夹>" --pages 17-107 --name 雪国 \
      [--heading REGEX] [--header-min 3] [--drop REGEX ...] [--no-merge]

输出（默认 /Users/tchen/Documents/Python/OCR/kawabata/stage/）：
  <name>.txt         # 章节 + 原：段落
  <name>.notes.txt   疑似页脚注释行（页码\t行），需人工核对后另行转成 注原：
  <name>.report.txt  统计与异常行位置（只含行号/页码/字数，可单独发给 Claude 审阅）
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:
    import opencc
    _t2s = opencc.OpenCC("t2s").convert
except Exception:  # 没装 opencc 就不转换
    _t2s = lambda x: x

OUT = Path("/Users/tchen/Documents/Python/OCR/kawabata/stage")
END = tuple("。！？”’）」』…—；：.!?\"")
DEFAULT_HEADING = r"^(第?[一二三四五六七八九十百零〇]+[章节回]?|[０-９0-9]{1,3}|[一二三四五六七八九十]+[、．.])$"
NOTE_RE = re.compile(r"^[^，。！？“”：]{1,14}：[^“”]{2,}。?$")


def read_pages(src, lo, hi):
    pages, cur = {}, None
    for line in (Path(src) / "full.txt").read_text(encoding="utf8").split("\n"):
        m = re.match(r"^\[p(\d+)\]\s*(.*)$", line)
        if m:
            cur = int(m.group(1))
            pages[cur] = []
            if m.group(2).strip():
                pages[cur].append(m.group(2).strip())  # 页眉写在标记同一行的情形，交给页眉检测
        elif cur is not None and line.strip():
            pages[cur].append(line.strip())
    for p in range(lo, hi + 1):      # full.txt 里整页丢了的（低置信被滤掉）：退回读 json 里的文字
        if not pages.get(p):
            try:
                jj = json.load(open(Path(src) / "json" / f"p{p:04d}.json"))
            except Exception:
                continue
            v = [t.strip() for t in jj.get("texts", []) if t.strip() and not re.fullmatch(r"[\d\s\-—·.]*", t.strip())]
            if v:
                pages[p] = v
    return {p: v for p, v in pages.items() if lo <= p <= hi}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--pages", required=True, help="如 17-107")
    ap.add_argument("--name", required=True)
    ap.add_argument("--heading", default=DEFAULT_HEADING)
    ap.add_argument("--header-min", type=int, default=3, help="页首/页尾短行重复至少几次视为页眉页脚")
    ap.add_argument("--drop", action="append", default=[], help="整行匹配则丢弃的正则，可多次")
    ap.add_argument("--no-merge", action="store_true", help="不合并跨页断开的段落")
    ap.add_argument("--sub", default=None, help="整行匹配则写成 小题：…（节内的一、二、三）的正则")
    ap.add_argument("--first", default="序", help="第一个标题之前内容的节名")
    ap.add_argument("--renumber", action="store_true", help="纯汉字数字的标题/小题按出现顺序重编（修 OCR 把一认成八等），每个标题内小题从一起")
    ap.add_argument("--circled-notes", action="store_true", help="页脚注释以①②…起头：抽出注释、去掉正文标记，并导出注释锚点")
    ap.add_argument("--at", default=None, help="按页指定章标题（标题字被竖排识别成碎片时用）：'31:蝉翼,50:云焰'；该页开头的碎片短行（≤3 行、≤8 字）丢弃，紧随的 1/l/I 视为小题“一”")
    ap.add_argument("--bef", action="append", default=[], help="在某页第一个匹配行之前插入标题：'页|正则|标题'（OCR 丢了标题行时用）")
    ap.add_argument("--fix", action="append", default=[], help="逐行替换 'pattern=>replacement'（只用于已确认的 OCR 错字）")
    ap.add_argument("--drop-bad-subs", action="store_true", help="小题序号不是一、二、三…连续的节，去掉该节全部小题（OCR 丢了序号时，宁缺勿错）")
    ap.add_argument("--auto-titles", type=int, default=0, help="按版面把高度≥N 的 3~16 字大字框当作标题（掌小说等篇名大字号的书）；1~2 字的竖排标题用 --at")
    ap.add_argument("--tfix", action="append", default=[], help="标题 OCR 错字订正 '旧=>新'（整段标题匹配）")
    ap.add_argument("--drop-sec", action="append", default=[], help="整节丢弃（按标题）")
    ap.add_argument("--skip-pages", default="", help="页范围内要跳过的页段，如 55-90,207-265")
    ap.add_argument("--ignore-title", action="append", default=[], help="版面标题候选里要忽略的文字")
    ap.add_argument("--mid-sub", action="store_true", help="按版面把居中、字号略大于正文的短行（≤18 字、无句读）当作小题（随笔里的小节标题）")
    ap.add_argument("--run-head", action="append", default=[], help="页眉原文（可多次）：页首行以它开头（容忍 OCR 错字）就删掉，页眉与首行粘在一起时只删页眉部分；--tfix 里“第…”开头的篇名也当作页眉")
    ap.add_argument("--quote-block", action="store_true", help="引文块：首行缩进很深（>150）、其后各行统一缩进约一个字号（60~130）时，整块算引文（块的末行写不满版心）")
    ap.add_argument("--quote-indent", type=int, default=0, help="版面里左缘比正文左缘缩进超过这么多像素（且不居中、不靠右）的行是引文，暂存成 引： 行")
    ap.add_argument("--endnotes", action="store_true", help="篇末尾注：每篇（按 --at 划分）末尾以 (1)/[1]/〔1〕 起首、依次编号的注释行，正文里相应的 (n)/[n] 标记挂成注释")
    ap.add_argument("--no-term-notes", action="store_true", help="不把页末“词语：解释。”形的短行当作脚注（对话体、书信体的书里这类行是正文）")
    ap.add_argument("--drop-at", action="append", default=[], help="页码|正则：只在该页丢掉整行匹配的行，如 250|^十$")
    ap.add_argument("--strict-term-notes", action="store_true", help="只把带“译者注/译注”或括注外文名的“词语：解释”页末行当作脚注（附到所在节的注释里，位置由词语匹配定）")
    ap.add_argument("--fold", default=None, help="标题匹配此正则的节并入前一节，作为“小题”（随笔里的 一、二、（一） 或分段小标题）")
    ap.add_argument("--drop-figs", default=None, help="图表题的正则：该行及其后的图中文字碎片（窄行，直到出现写满版心的正文行）整体丢弃——扫描件里图表只剩零散文字")
    ap.add_argument("--mid-rel", action="store_true", help="--mid-sub 的左缘门槛按版心比例算（不同分辨率的扫描件通用）")
    ap.add_argument("--sub-at", action="append", default=[], help="页|正则|小题：该页整行匹配的行写成小题（孤立的阿拉伯数字小节号等）")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    lo, hi = map(int, a.pages.split("-"))
    pages = read_pages(a.src, lo, hi)
    for seg in filter(None, a.skip_pages.split(",")):
        x, y = map(int, seg.split("-"))
        for q in range(x, y + 1):
            pages.pop(q, None)
    if not pages:
        sys.exit("页范围内没有内容")
    # ---- 页面级清理（OCR 通病）----
    junk = re.compile(r"General\s*Infor|^(SS号|书名|作者|页数|出版日期|封面名)\s*[=＝]")
    stop = False
    import difflib
    heads_ = [re.sub(r"\s", "", x) for x in a.run_head] + [re.sub(r"\s", "", f.split("=>", 1)[1]) for f in a.tfix if f.split("=>", 1)[1].startswith("第")]

    def strip_head(l):
        idx = [i for i, ch in enumerate(l) if not ch.isspace()]
        ln = "".join(l[i] for i in idx)
        best = (0, 0)
        for H in heads_:
            for n in range(max(2, len(H) - 3), min(len(ln), len(H) + 3) + 1):
                r = difflib.SequenceMatcher(None, ln[:n], H).ratio()
                if r > best[0]:
                    best = (r, n)
        if best[0] >= 0.72 and best[1] >= 3:
            return l[idx[best[1] - 1] + 1:].lstrip()
        return l

    for p in sorted(pages):
        if stop:
            pages.pop(p); continue
        v = []
        for l in pages[p]:
            if junk.search(l):
                stop = True; break      # 电子书元数据残页：此后全部丢弃
            v.append(l)
        if v and heads_:
            for _ in range(2):
                if v:
                    v[0] = strip_head(v[0])
                    if not v[0].strip():
                        v.pop(0)
        if v:
            # 页首粘着的页码（如“44伊豆……”“2的岩石上”）；纪年、数量词开头的不动
            for k_ in range(min(3, len(v))):
                if re.match(r"^\d{1,3}(?=[\u4e00-\u9fff“‘（(▶►·•])", v[k_]) and not (a.sub and re.fullmatch(a.sub, v[k_])) and not re.match(r"^\d{1,3}(年|月|日|个|岁|点|分|号|时|世纪|公|米|厘|卷|篇|章|节|页|条|封|张|次|回|位|名|人|%|昭和|大正|明治)", v[k_]):
                    v[k_] = re.sub(r"^\d{1,3}", "", v[k_])
                    break
            if a.name != "家书":      # 页中行首粘着的 1～2 位数字（丢了字形的脚注标记等）；短行（可能是编号标题）和量词开头的不动
                UN = r"(年[前来后间的多代初底末中]|月|日|个|岁|点|分|号|时|世纪|公|米|厘|卷|篇|章|节|页|条|封|张|次|回|位|名|人|%|昭和|大正|明治)"
                v = [re.sub(r"^\d{1,2}", "", l) if len(l) > 2 and re.match(r"^\d{1,2}[\u4e00-\u9fff“‘（]", l) and not (a.sub and re.fullmatch(a.sub, l)) and not re.match(r"^\d{1,2}" + UN, l) else l for l in v]
            if a.circled_notes and v and not re.match(r"^[①-⑳]", v[-1]):      # OCR 把页末脚注并进了正文末行：“…论及了《美好的旅①②均见于……。”
                mm = re.search(r"([①-⑳]{1,3})(?=[\u4e00-\u9fff《“])([^①-⑳]{3,140})$", v[-1])
                if mm and mm.start() >= 8 and v[-1][mm.start() - 1] not in "。！？”’」』…，、；：":
                    v[-1:] = [v[-1][:mm.start()], v[-1][mm.start():]]
            v[-1] = re.sub(r"(?<=[。！？”’」』…])\s*\d{1,3}$", "", v[-1])      # 页尾粘着的页码
            v = [l for l in v if not re.fullmatch(r"[A-Za-z0-9]{1,3}", l) or l.isdigit()]
            v = [l for l in v if not re.fullmatch(r"[A-Za-z]|[▶►▷]\s*[^。！？，“”]{0,14}", l)]      # 单个字母（竖排标题碎片）、“▶篇名”页眉
            v = [re.sub(r"^[a-z]{1,2}(?=[\u4e00-\u9fff“‘（])", "", l) for l in v]  # 首字下沉等造成的小写字母杂符
        pages[p] = [l for l in v if l.strip()]
    pages = {k: v for k, v in pages.items() if v}
    CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    PH = re.compile("\ue000(\\d+)\ue001")
    fn_text, fn_msg, nid = {}, [], 0
    if a.circled_notes:
        for p in sorted(pages):
            v = pages[p]
            if any(len(l) == 1 and l in CIRC for l in v):  # OCR 把“注首行”排到孤立的序号之前：按版面 y 坐标判断并调回
                try:
                    jj = json.load(open(Path(a.src) / "json" / f"p{p:04d}.json"))
                    box = {}
                    for t_, b_ in zip(jj["texts"], jj["boxes"]):
                        box.setdefault(t_.strip()[:8], b_)
                except Exception:
                    box = {}
                for i in range(1, len(v)):
                    if len(v[i]) == 1 and v[i] in CIRC and v[i - 1][:8] in box and v[i][:8] in box:
                        if abs(box[v[i - 1][:8]][1] - box[v[i][:8]][1]) <= 40 and len(v[i - 1]) > 1 and v[i - 1][0] not in CIRC:
                            v[i - 1], v[i] = v[i], v[i - 1]
            try:      # OCR 偶尔把页脚注的首个版面框并进上一行（并且丢了序号）：按版面里以序号开头的底部框，只在“本页最后一行的末尾恰好是该框文字”时劈出来
                import difflib
                jj_ = json.load(open(Path(a.src) / "json" / f"p{p:04d}.json"))
                bot_ = max(b_[3] for b_ in jj_["boxes"])
                for t_, b_ in zip(jj_["texts"], jj_["boxes"]):
                    t_ = t_.strip()
                    if len(t_) > 6 and t_[0] in CIRC and b_[1] > 0.6 * bot_ and v:
                        tail = t_[1:]
                        for ix in range(len(v) - 1, -1, -1):
                            l = v[ix]
                            pos = len(l) - len(tail)
                            if l[:1] not in CIRC and pos > 6 and l[pos - 1] not in "。！？”’」』…，、；：" and difflib.SequenceMatcher(None, l[pos:], tail).ratio() >= 0.85 \
                                    and not any(x[:1] in CIRC and difflib.SequenceMatcher(None, x[1:], tail).ratio() >= 0.7 for x in v):
                                v[ix:ix + 1] = [l[:pos], t_[0] + l[pos:]]
                                break
            except Exception:
                pass
            k = next((i for i, l in enumerate(v) if l and l[0] in CIRC), None)
            block = []
            if k:
                block, v = v[k:], v[:k]
            nts = []
            for l in block:
                if l[0] in CIRC:
                    nts.append(l[1:].strip())
                elif nts and not re.fullmatch(r"[\d\s]*", l):
                    nts[-1] += l
            ids = []
            def rep_(m):
                nonlocal nid
                nid += 1
                ids.append(nid)
                return f"\ue000{nid}\ue001"
            v = [re.sub(f"[{CIRC}]", rep_, l) for l in v]
            pages[p] = v
            for i, t in zip(ids, nts):
                fn_text[i] = t
            if len(ids) != len(nts):
                fn_msg.append(f"p{p} 标记{len(ids)}≠注{len(nts)}")
    if a.endnotes:      # 篇末尾注：每篇末尾的 (1)… 行是注释，正文里的 (n) 是标记；编号每篇重新从 1 起
        NP = re.compile(r"^[\(（\[〔]\s*(\d{1,3})\s*[\)）\]〕]\s*(.*)$")
        MK = re.compile(r"[\(（\[〔]\s*(\d{1,3})\s*[\)）\]〕]")
        starts = sorted(int(kv.split(":", 1)[0]) for kv in a.at.split(",")) if a.at else []
        ps_ = sorted(pages)
        bounds = [x for x in starts if x in pages] or [ps_[0]]
        if bounds[0] != ps_[0]:
            bounds.insert(0, ps_[0])
        en_msg = []
        for bi, b0 in enumerate(bounds):
            b1 = bounds[bi + 1] if bi + 1 < len(bounds) else ps_[-1] + 1
            sec_ps = [q for q in ps_ if b0 <= q < b1]
            flat = [(q, i, l) for q in sec_ps for i, l in enumerate(pages[q])]
            st_ = None
            for k, (q, i, l) in enumerate(flat):
                m = NP.match(l)
                if m and int(m.group(1)) == 1 and any(NP.match(x[2]) and NP.match(x[2]).group(1) == "2" for x in flat[k + 1:k + 40]):
                    st_ = k      # 取最后一个“(1) … 后面接着(2)”的位置
            if st_ is None:
                continue
            notes_, last = {}, None
            for q, i, l in flat[st_:]:
                m = NP.match(l)
                if m and (last is None or int(m.group(1)) == last + 1):
                    last = int(m.group(1)); notes_[last] = m.group(2).strip()
                elif last is not None:
                    notes_[last] += l
            gone = {(q, i) for q, i, _ in flat[st_:]}
            for q in sec_ps:
                pages[q] = [l for i, l in enumerate(pages[q]) if (q, i) not in gone]
            ids_ = {}
            def rep_en(m, ids_=ids_, notes_=notes_):
                global_n = int(m.group(1))
                if global_n not in notes_ or global_n in ids_:
                    return m.group(0)
                nonlocal nid
                nid += 1
                ids_[global_n] = nid
                fn_text[nid] = notes_[global_n]
                return f"\ue000{nid}\ue001"
            for q in sec_ps:
                pages[q] = [MK.sub(rep_en, l) for l in pages[q]]
            if len(ids_) != len(notes_):
                en_msg.append(f"p{b0} 标记{len(ids_)}≠注{len(notes_)}")
        if en_msg:
            fn_msg.extend(en_msg)
    qkeys = set()
    _qcarry = False
    _figcarry = False
    wrapkeys, capkeys, _rid = {}, set(), [0]      # 绕图排的窄栏行（须连成一段）、图旁说明文字
    _k8 = lambda t_: re.sub(r"[①-⑳\s\ue000\ue001\d]", "", _t2s(t_))[:8]
    if a.quote_indent:
        pb = {}
        for p in pages:
            try:
                jj = json.load(open(Path(a.src) / "json" / f"p{p:04d}.json"))
            except Exception:
                continue
            pb[p] = [(t_.strip(), b_) for t_, b_ in zip(jj["texts"], jj["boxes"]) if t_.strip()]
        for v in pb.values():
            if len([1 for t_, _ in v if len(t_) >= 6]) < 6:
                continue
            _cand = [b_[0] for t_, b_ in v if (len(t_) >= 6 or b_[0] < 300) and not t_.isdigit() and not (b_[3] - b_[1] > 150 and b_[3] - b_[1] > 2.5 * (b_[2] - b_[0]))]
            if not _cand:
                continue
            L_ = min(_cand)      # 页码、竖排的丛书名边栏不算正文左缘
            _Ls = sorted(b_[0] for t_, b_ in v if len(t_) >= 6 and (b_[2] - b_[0]) > 0.4 * (b_[3] - b_[1]) and not t_.isdigit() and (b_[2] - b_[0]) > 100)
            if _Ls and L_ < _Ls[0] - 60:      # 页边的零星短框（脚注号、边栏）拉低了左缘：以长行的左缘为准
                L_ = _Ls[0]      # 各页自己的正文左缘（奇偶页版心位置不同）
            R_ = max(b_[2] for t_, b_ in v if len(t_) >= 6)
            if a.quote_block:      # 页眉（上缘）、页码（下缘）会拉偏左右缘：只用正文里的宽行定版心
                _w = [b_ for t_, b_ in v if 300 < b_[1] < 2000 and b_[2] - b_[0] > 700 and len(t_) >= 6]
                if len(_w) >= 5:
                    _hs = sorted(b_[3] - b_[1] for b_ in _w)
                    _mh = _hs[len(_hs) // 2]
                    _nw = [b_ for b_ in _w if abs((b_[3] - b_[1]) - _mh) <= 0.18 * _mh] or _w      # 标题（大字）不算
                    _ls = sorted(b_[0] for b_ in _nw)
                    L_ = next((_x for _x in _ls if sum(1 for _y in _ls if _x - 12 <= _y <= _x + 24) >= 4), _ls[0])      # 最靠左且至少 4 行的一簇：正文左缘（零星偏左的框不算）
                    R_ = sorted(b_[2] for b_ in _nw)[len(_nw) // 2]
            med_ = sorted(b_[3] - b_[1] for _, b_ in v)[len(v) // 2]
            v = sorted(v, key=lambda x: x[1][1])
            flag = [a.quote_indent < b_[0] - L_ < 400 and (abs((b_[0] + b_[2]) / 2 - (L_ + R_) / 2) > 0.08 * (R_ - L_) or b_[2] - b_[0] > 0.6 * (R_ - L_)) and b_[3] - b_[1] >= 0.9 * med_ and len(t_) >= 6 for t_, b_ in v]
            if sum(flag) >= 0.7 * len(v) and any(b_[3] - b_[1] >= 1.15 * med_ for _, b_ in v):      # 整页都缩进且有大字标题：章首页（正文整块内收），不是引文
                continue
            if a.quote_block:      # 首行深缩进的引文块：后续行缩进浅（约一个字号），靠“上一行写满版心”接续；可跨页
                body_ = [k_ for k_ in range(len(v)) if 300 < v[k_][1][1] < 2000 and len(v[k_][0]) >= 3]
                ind_ = lambda k_: v[k_][1][0] - L_
                flag = [150 < ind_(k_) < 400 and len(v[k_][0]) >= 6 and (v[k_][1][3] - v[k_][1][1]) >= 0.8 * med_ and (v[k_][1][2] - v[k_][1][0] > 0.6 * (R_ - L_) or abs((v[k_][1][0] + v[k_][1][2]) / 2 - (L_ + R_) / 2) > 0.08 * (R_ - L_)) and k_ in body_ for k_ in range(len(v))]      # 只认深缩进的首行；浅缩进的行是段首，除非紧接在引文块里（下面 _ext 接续）
                full_ = lambda k_: v[k_][1][2] >= R_ - 70
                def _ext(j0, prev_full):
                    p_ = j0 - 1
                    pf_ = prev_full
                    q_ = j0
                    while q_ in body_ and 50 < ind_(q_) <= 135 and pf_:
                        nxt_ = q_ + 1
                        if q_ - 2 >= 0 and q_ - 1 in body_ and q_ - 2 in body_ and v[q_ - 1][1][2] < v[q_ - 2][1][2] - 25 and nxt_ in body_ and ind_(nxt_) <= 50:
                            break      # 上一行是段末短行，本行缩进、下一行顶格：本行是新一段的首行（窄栏里没有“写满版心”可比）
                        if not (not full_(q_) or q_ == body_[-1] or (nxt_ in body_ and 50 < ind_(nxt_) <= 135)):
                            break      # 缩进行后面接顶格行：是正文段首行
                        flag[q_] = True
                        pf_ = True      # 块里的短行（诗行、块末行）后面仍可接缩进行；缩进行后面接顶格行才收尾
                        q_ += 1
                for k_ in body_:
                    if flag[k_] and ind_(k_) > 150:
                        _ext(k_ + 1, full_(k_))
                if _qcarry and body_:
                    _ext(body_[0], True)
                _qcarry = bool(body_ and flag[body_[-1]] and full_(body_[-1]))
            if a.quote_block:      # 文字绕着右侧的图排：连续 ≥3 行右缘对齐且远小于版心右缘 = 窄栏，是正文的折行，不是引文也不是分段
                _nr = [k_ for k_ in range(len(v)) if 300 < v[k_][1][1] < 2000 and len(v[k_][0]) >= 2 and v[k_][1][0] - L_ < 160 and v[k_][1][2] < R_ - 250]
                _run = []
                for k_ in _nr + [None]:
                    if k_ is not None and _run and abs(v[k_][1][2] - v[_run[-1]][1][2]) <= 25 and flag[k_] == flag[_run[-1]] and all(not (v[m_][1][0] - L_ >= 400) and flag[m_] == flag[k_] for m_ in range(_run[-1] + 1, k_)):
                        _run.append(k_); continue
                    _term = k_ is not None and len(_run) >= 3 and flag[k_] == flag[_run[-1]] and v[k_][1][2] < v[_run[-1]][1][2] - 25 and all(not (v[m_][1][0] - L_ >= 400) and flag[m_] == flag[k_] for m_ in range(_run[-1] + 1, k_))
                    if _term:      # 窄栏的末行写不满：本段到此为止
                        _run.append(k_)
                    if len(_run) >= 3:
                        _rid[0] += 1
                        for m_ in _run:
                            wrapkeys[_k8(v[m_][0])] = (_rid[0], flag[m_])
                        for m_ in range(_run[0], _run[-1] + 1):
                            if v[m_][1][0] - L_ >= 400:
                                capkeys.add(_k8(v[m_][0]))
                    _run = [] if _term else ([k_] if k_ is not None else [])
            groups, cur_g = [], []
            for k_, (t_, b_) in enumerate(v):
                if flag[k_]:
                    cur_g.append((t_, b_))
                elif cur_g:
                    groups.append(cur_g); cur_g = []
            if cur_g:
                groups.append(cur_g)
            for g_ in groups:
                while not a.quote_block and len(g_) >= 2 and g_[-1][1][2] >= R_ - 30 and g_[-1][1][0] - L_ < 130:      # 末行写满了版心：是紧随其后的正文段首行缩进
                    g_ = g_[:-1]
                if len(g_) >= 2 or g_[0][1][0] - L_ > 150:      # 缩进一行的多半是正文段首行；缩进很深的才算
                    for t_, _ in g_:
                        qkeys.add(re.sub(r"[①-⑳\s\ue000\ue001\d]", "", _t2s(t_))[:8])
    mids = {}
    heading, drops = re.compile(a.heading), [re.compile(d) for d in a.drop]
    sub = re.compile(a.sub) if a.sub else None

    # 页眉页脚：每页首/末行里，短(≤24字)且（去数字后）重复出现多次的
    cnt = Counter()
    for v in pages.values():
        for l in {v[0], v[-1]} if v else ():
            if len(l) <= 24 and not re.fullmatch(r"[一二三四五六七八九十]{1,3}", l):      # 章内小节序号不是页眉
                cnt[re.sub(r"\d+", "#", l)] += 1
    headers = {k for k, c in cnt.items() if c >= a.header_min and not heading.match(k)}

    bef = {}
    for b_ in a.bef:
        pg, rx, ti = b_.split("|", 2)
        bef[int(pg)] = (re.compile(rx), ti)
    fixes = [tuple(f.split("=>", 1)) for f in a.fix]
    for p in pages:
        for x, y in fixes:
            pages[p] = [re.sub(x, y, l) for l in pages[p]]
    at = {}
    if a.at:
        for kv in a.at.split(","):
            k_, v_ = kv.split(":", 1)
            at[int(k_)] = v_
    report, notes, paras = [], [], []  # paras: (页, 文本, 是否标题)
    n_auto = 0
    for p in sorted(pages):
        ls = pages[p]
        ins, dropidx = {}, set()   # ins: 行号 → [(标题, 是否补“小题一”)]
        if a.drop_figs:
            try:
                jf = json.load(open(Path(a.src) / "json" / f"p{p:04d}.json"))
                fb = sorted(((t_.strip(), b_) for t_, b_ in zip(jf["texts"], jf["boxes"]) if t_.strip()), key=lambda x: x[1][1])
            except Exception:
                fb = []
            _fn = lambda t_: re.sub(r"[\s\d]", "", _t2s(t_))
            _wide = [b_[2] - b_[0] for t_, b_ in fb if len(t_) >= 20]
            _W = sorted(_wide)[len(_wide) // 2] if _wide else 700
            _fd, _in = set(), _figcarry      # 图表跨页时，下一页开头仍在图表里，直到出现写满版心的正文行
            for t_, b_ in fb:
                if re.match(a.drop_figs, t_):
                    _in = True
                elif _in and (b_[2] - b_[0] > 0.6 * _W and len(t_) >= 18):
                    _in = False
                if _in:
                    _fd.add(_fn(t_))
            _figcarry = _in and bool(fb)
            for i_, l_ in enumerate(ls):
                if _fn(l_) in _fd:
                    dropidx.add(i_)
        if p in at or a.auto_titles or a.mid_sub:
            try:
                jj = json.load(open(Path(a.src) / "json" / f"p{p:04d}.json"))
                bx = [(_t2s(t_.strip()), b_) for t_, b_ in zip(jj["texts"], jj["boxes"])]
            except Exception:
                bx = []
            midset = set()
            if a.mid_sub and bx:
                med = sorted(b_[3] - b_[1] for _, b_ in bx)[len(bx) // 2]
                L_, R_ = min(b_[0] for _, b_ in bx), max(b_[2] for _, b_ in bx)
                _w_ = R_ - L_
                _cen = lambda b_: abs((b_[0] + b_[2]) / 2 - (L_ + R_) / 2)
                def _midok(t_, b_):
                    h_ = b_[3] - b_[1]
                    if a.mid_rel:      # 大一点的字居中；或与正文同号但严格居中且明显内缩
                        pos = (h_ >= 1.03 * med and _cen(b_) < 0.1 * _w_ and b_[0] > L_ + 0.1 * _w_) or (h_ >= 0.95 * med and _cen(b_) < 0.05 * _w_ and b_[0] > L_ + 0.2 * _w_ - 40)
                    else:
                        pos = h_ >= 1.07 * med and _cen(b_) < 0.1 * _w_ and b_[0] > 440
                    return pos and h_ < (a.auto_titles or 999)
                midset = {re.sub(r"[①-⑳〔〕\d\s\ue000\ue001]", "", t_) for t_, b_ in bx if 2 <= len(t_) <= 18 and _midok(t_, b_)
                          and not re.search(r"[，。！？”“：；、…—]", t_) and not re.fullmatch(r"[\d\s\-—·.年月日]*", t_)}
            mids[p] = midset
            ymap = {}
            for t_, b_ in bx:
                ymap.setdefault(t_[:6], b_[1])
            titles = []  # (标题, 标题框下沿 y, 要丢掉的碎片行, 补小题一)
            if p in at:
                big = [(t_, b_) for t_, b_ in bx if b_[3] - b_[1] >= 68 and len(t_) <= 2 and not t_.isdigit() and "说：" not in t_]
                exact = [b_ for t_, b_ in bx if t_ == at[p] and b_[3] - b_[1] >= 60]
                if big:
                    titles.append((at[p], max(b_[3] for _, b_ in big), {t_ for t_, _ in big}, False))
                elif exact:
                    _lone = len(ls) > 1 and ls[0] == at[p] and re.fullmatch(r"[1lI|一]", ls[1])      # 标题下面紧跟的孤立“1/一”是第一小节的序号
                    titles.append((at[p], exact[0][3], {at[p]} | ({ls[1]} if _lone else set()), bool(_lone)))
                else:  # 没有版面信息：标题在页首，丢掉开头的碎片短行
                    skip = 0
                    while skip < 3 and skip < len(ls) and not re.fullmatch(r"[1lI|一]", ls[skip]) and not re.match(r"^[一二三四五六七八九十]、", ls[skip]) and (len(ls[skip]) <= 8 or ls[skip].startswith(at[p].replace(' ', '')[:5]) or at[p].replace(' ', '').startswith(ls[skip][:5])) and not re.search(r"[，。！？”“]", ls[skip]):
                        skip += 1
                    if skip and re.fullmatch(r"[1lI|一]", ls[skip - 1]):
                        skip -= 1
                    one = skip < len(ls) and bool(re.fullmatch(r"[1lI|一]", ls[skip]))
                    dropidx |= set(range(skip + (1 if one else 0)))
                    ins.setdefault(0, []).append((at[p], one))
            if a.auto_titles:
                for t_, b_ in bx:
                    if b_[3] - b_[1] >= a.auto_titles and 3 <= len(t_) <= 16 and not re.search(r"[，。！？”“：·]", t_) and not t_.isdigit() and t_ not in a.ignore_title and not (p in at and t_ == at[p]):
                        titles.append((t_, b_[3], {t_}, False)); n_auto += 1
                sh = sorted([(t_, b_) for t_, b_ in bx if b_[3] - b_[1] >= a.auto_titles and len(t_) <= 2 and not t_.isdigit() and "说：" not in t_ and not re.search(r"[，。！？”“：]", t_)],
                            key=lambda x: (round(x[1][1] / 70), x[1][0]))
                grp = []
                for t_, b_ in sh:
                    if grp and abs(grp[-1][1][1] - b_[1]) < 45 and b_[0] - grp[-1][1][2] < 3 * (b_[3] - b_[1]):
                        grp[-1][0].append(t_); grp[-1][1] = b_
                    else:
                        grp.append([[t_], b_])
                for ts, b_ in grp:
                    tt = "".join(ts)
                    if len(tt) >= 2 and not (p in at) and tt not in a.ignore_title:
                        titles.append((tt, b_[3], set(ts) | {tt}, False)); n_auto += 1
            for t_, ty, frag, one in sorted(titles, key=lambda x: x[1]):
                hk = None
                for k_, l in enumerate(ls):
                    if k_ in dropidx:
                        continue
                    if l in frag and (len(l) <= 2 or l == t_):
                        dropidx.add(k_)
                    elif hk is None and ymap.get(l[:6], -1) > ty - 5:
                        hk = k_
                ins.setdefault(len(ls) if hk is None else hk, []).append((t_, one))
        for i, l in enumerate(ls):
            for t_, one in ins.get(i, []):
                paras.append((p, t_, True))
                if one:
                    paras.append((p, "一", 2))
            if p in bef and bef[p][0].search(l):      # 标题行本身被当杂符丢掉时也要插（章序号 OCR 成“I”“TE”）
                paras.append((p, bef[p][1], True))
                del bef[p]
            if i in dropidx:
                continue
            if (i in (0, len(pages[p]) - 1)) and re.sub(r"\d+", "#", l) in headers:
                continue
            _sa = next((x.split("|", 2) for x in a.sub_at if int(x.split("|", 1)[0]) == p and re.fullmatch(x.split("|", 2)[1], l)), None)
            if _sa:
                paras.append((p, _sa[2], 2))
                continue
            if re.fullmatch(r"[\d\s\-—·.]*", l) or any(d.match(l) for d in drops):
                continue
            if any(int(x.split("|", 1)[0]) == p and re.fullmatch(x.split("|", 1)[1], l) for x in a.drop_at):
                continue
            if heading.match(l):
                paras.append((p, l, True))
            elif sub and sub.fullmatch(l):
                paras.append((p, re.sub(r"^(\d{1,2}(?:\.\d{1,2})?)\s*(?=\S)", r"\1 ", l), 2))
            elif re.sub(r"[①-⑳〔〕\d\s\ue000\ue001]", "", l) in mids.get(p, ()) and len(l) <= 20 or re.sub(r"[①-⑳〔〕\d\s\ue000\ue001]", "", l) in {re.sub(r"[①-⑳〔〕\d\s\ue000\ue001]", "", x) for x in a.ignore_title}:      # 被排除出标题的大字短行（节内小标题）也写成小题
                paras.append((p, re.sub("\ue000\\d+\ue001", "", l), 2))
            elif not a.no_term_notes and i >= len(pages[p]) - 3 and NOTE_RE.match(l) and len(l) < 80 and (not a.strict_term_notes or re.search(r"译者注|译注|[（(][A-Za-z][A-Za-z .,'\-]*[)）]", l)):
                notes.append(f"{p}\t{l}")
            else:
                paras.append((p, l, False))
        for t_, one in ins.get(len(ls), []):
            paras.append((p, t_, True))
    if wrapkeys:      # 窄栏折行：并入下一行，夹在中间的图注挪到整段之后
        _o, _i = [], 0
        while _i < len(paras):
            _p, _l, _f = paras[_i]
            if _f is False and _k8(_l) in wrapkeys:
                _buf, _caps, _j = _l, [], _i + 1
                _r0 = wrapkeys[_k8(_l)]
                while _j < len(paras) and paras[_j][2] is False and paras[_j][0] == _p:
                    _kj = _k8(paras[_j][1])
                    if _kj in capkeys:
                        _caps.append(paras[_j]); _j += 1; continue
                    if _kj in wrapkeys and wrapkeys[_kj][0] != _r0[0]:
                        break      # 另一组窄栏（如引文块之后接正文）
                    if _kj not in wrapkeys and _r0[1]:
                        break      # 引文块到此为止，不并进后面的正文
                    _buf += paras[_j][1]; _j += 1
                    if _kj not in wrapkeys:
                        break
                if _r0[1] and _o and _o[-1][2] is False and _o[-1][0] in (_p, _p - 1) and not _o[-1][1].endswith(END) and (_k8(_o[-1][1]) in qkeys or (len(_o) > 1 and _o[-1][0] == _p and _o[-2][0] == _p - 1 and _k8(_o[-2][1]) in qkeys)):
                    _o[-1] = (_p, _o[-1][1] + _buf, False)      # 引文块的前半（上页末行，或粘着页眉的首行）与窄栏里的后半连成一段
                else:
                    _o.append((_p, _buf, False))
                _o.extend(_caps); _i = _j
            else:
                _o.append(paras[_i]); _i += 1
        paras = _o
    if a.auto_titles:
        print(f"版面标题 {n_auto} 个")

    # ---- 段落级清理：页眉（“书名·章名·页码”“页码▶篇名”）、标题粘连、碎片行 ----
    titles = {t_ for _, t_, h_ in paras if h_ is True} | {a.first, a.name} | set(at.values())
    hdr = Counter()
    for _, t_, h_ in paras:
        if not h_ and len(t_) <= 30 and re.search(r"\d", t_) and re.search(r"[·•▶►▷]", t_):
            hdr[re.sub(r"\d+", "#", t_)] += 1
    for k_, c_ in hdr.items():
        if c_ >= 3 or (c_ >= 2 and len(re.findall(r"[·•]", k_)) >= 2):
            titles |= {x for x in re.split(r"[·•▶►▷#\s—\-]+", k_) if len(x) >= 2}
    titles |= {x for t_ in titles for x in re.split(r"——+", t_)}      # 带副标题的篇名，页眉常只印正题
    titles = {t_ for t_ in titles if t_ and len(t_) >= 2}

    def fuzz(t_):  # 允许标题里错一个字（伊豆→伊三）
        alts = [re.escape(t_)]
        if len(t_) >= 4:
            alts += [re.escape(t_[:i_]) + "[\u4e00-\u9fff]" + re.escape(t_[i_ + 1:]) for i_ in range(len(t_))]
        return "|".join(alts)

    if titles:
        T_ = "(?:" + "|".join(sorted((fuzz(t_) for t_ in titles), key=len, reverse=True)) + ")"
        HA = re.compile(r"[•·]?\s*\d{1,3}\s*[·•▶►▷]\s*" + T_ + r"(?:\s*[·•]\s*" + T_ + r")*(?:\s*[·•]\s*\d{1,3}\s*[·•]?)?")
        HB = re.compile(r"(?:" + T_ + r"\s*[·•]\s*)*" + T_ + r"\s*[·•]\s*\d{1,3}\s*[·•]?")
    else:
        HA = HB = None
    arrow = Counter(m_.group(1) for _, t_, h_ in paras if not h_ for m_ in re.finditer(r"[▶►▷]\s*([\u4e00-\u9fff]{4,5})", t_))
    if arrow:      # 夹在正文里的“页码▶书名”页眉（伊豆的舞女之类，OCR 偶有错字）
        AR = re.compile(r"\d{0,3}\s*[▶►▷]\s*(?:" + fuzz(arrow.most_common(1)[0][0]) + ")")
        paras = [(p_, AR.sub("", t_) if not h_ else t_, h_) for p_, t_, h_ in paras]
    NUMLINE = re.compile(r"^[一二三四五六七八九十]+$")
    short_cnt = Counter(t_ for _, t_, h_ in paras if not h_ and len(t_) <= 4 and not NUMLINE.match(t_) and not re.search(r"[，。！？“”：、…—\d]", t_))
    run_hdr = {t_ for t_, c_ in short_cnt.items() if c_ >= 5}
    cleaned, last_title, first_after = [], a.first, True
    for p_, t_, h_ in paras:
        if h_ is True:
            last_title, first_after = t_, True
            cleaned.append((p_, t_, h_)); continue
        if h_ == 2:
            cleaned.append((p_, t_, h_)); continue
        if HA:
            t_ = HB.sub("", HA.sub("", t_))
        if first_after and last_title and t_.startswith(last_title) and len(t_) > len(last_title) + 2:
            t_ = t_[len(last_title):]      # 标题与首段粘在一行（“千只鹤菊治踏入……”）
        nz = lambda x: re.sub(r"[《》（）()：·\s]", "", x)
        if first_after and last_title and t_ and nz(t_) == nz(last_title):
            continue      # 正文首行又把标题印了一遍（扉页式题名）
        if re.fullmatch(r"[\u4e00-\u9fff]", t_) and not NUMLINE.match(t_) and not (sub and sub.fullmatch(t_)):
            continue      # 竖排标题/装饰留下的单字碎片行
        if t_ in run_hdr:
            continue      # 反复出现的页眉（“家书”之类）
        if re.fullmatch(r"[^。！？]{0,16}[·•]\s*\d{1,3}\s*[·•]?", t_) or re.fullmatch(r"[•·]?\s*\d{1,3}\s*[·•▶►▷]\s*[^。！？，“”]{1,14}", t_):
            continue      # 整行页眉
        mm = re.search(r"([。！？”’」』…])[^。！？”’」』…，、：；]{1,14}[·•]\s*\d{1,3}\s*[·•]?$", t_)
        if mm:
            t_ = t_[:mm.end(1)]      # 句末粘着的页眉
        t_ = re.sub(r"^[a-z]{1,2}(?=[\u4e00-\u9fff“‘（])", "", t_).strip()
        if not t_ or re.fullmatch(r"[\s·•▶►▷\d\-—]*", t_):
            continue
        first_after = False
        cleaned.append((p_, t_, h_))
    paras = cleaned

    # 跨页合并：上一段是页末、不以句末标点结尾，且下一段是下页首行
    merged, n_merge = [], 0
    for p, t, h in paras:
        if (not a.no_merge and merged and not h and not merged[-1][2] and not NUMLINE.match(t)
                and merged[-1][3] == p - 1 and not merged[-1][1].endswith(END)):
            merged[-1][1] += t
            merged[-1][3] = p
            n_merge += 1
        else:
            merged.append([p, t, h, p])

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lines, secs, cur = [], [], None
    NUM = re.compile(r"^[一二三四五六七八九十百]+$")
    def cn(n):
        d = "零一二三四五六七八九"
        if n < 10: return d[n]
        if n < 20: return "十" + (d[n % 10] if n % 10 else "")
        if n < 100: return d[n // 10] + "十" + (d[n % 10] if n % 10 else "")
        return str(n)
    ren = []
    if a.renumber:
        hn, sn, fixed = 0, 0, []
        for m in merged:
            if m[2] == 1 and NUM.match(m[1]):
                hn += 1; new = cn(hn)
                if new != m[1]: fixed.append(f"p{m[0]} 标题 {m[1]}→{new}")
                m[1] = new
            elif m[2] is True and not NUM.match(m[1]):
                sn = 0
        ren = fixed
    secs, cur, anchors, subwarn = [], None, [], []
    for p, t, h, _ in merged:
        if h == 2:
            if cur is None:
                cur = {"title": a.first, "p": p, "items": [], "n": 0, "c": 0, "notes": [], "np": 0}
                secs.append(cur)
            cur["items"].append(("小题", t))
        elif h:
            cur = {"title": t, "p": p, "items": [], "n": 0, "c": 0, "notes": [], "np": 0}
            secs.append(cur)
        else:
            if cur is None:
                cur = {"title": a.first, "p": p, "items": [], "n": 0, "c": 0, "notes": [], "np": 0}
                secs.append(cur)
            txt, pos = "", []
            for part in re.split("(\ue000\\d+\ue001)", t):
                m = PH.fullmatch(part)
                if m:
                    pos.append((int(m.group(1)), txt[-12:]))
                else:
                    txt += part
            for i, pre in pos:
                if i in fn_text:
                    cur["notes"].append((len(cur["notes"]) + 1, fn_text[i], cur["np"], pre))
            cur["items"].append(("原", txt))
            cur["np"] += 1
            cur["n"] += 1
            cur["c"] += len(txt)
    if a.strict_term_notes:
        for nt in notes:
            np_, _, tx_ = nt.partition("\t")
            tgt = [c for c in secs if c["p"] <= int(np_)]
            if tgt:
                c = tgt[-1]
                c["notes"].append((len(c["notes"]) + 1, tx_, None, ""))
    if a.fold:
        fr, out_secs = re.compile(a.fold), []
        for c in secs:
            if fr.match(c["title"]) and out_secs:
                q_ = out_secs[-1]
                q_["items"].append(("小题", c["title"]))
                q_["items"] += c["items"]
                for n_, x_, qq, pre in c["notes"]:
                    q_["notes"].append((len(q_["notes"]) + 1, x_, qq + q_["np"], pre))
                q_["np"] += c["np"]; q_["n"] += c["n"]; q_["c"] += c["c"]
            else:
                out_secs.append(c)
        secs = out_secs
    tf = dict(x.split("=>", 1) for x in a.tfix)
    for c in secs:
        c["title"] = tf.get(c["title"], c["title"])
    secs = [c for c in secs if c["title"] not in a.drop_sec]
    for c in secs:
        sq = [x for k, x in c["items"] if k == "小题" and x != "注释"]
        if sq and sq[0] == "二" and sq == [cn(i) for i in range(2, len(sq) + 2)]:
            c["items"].insert(0, ("小题", "一"))  # 第一个序号常被 OCR 吞掉（与标题或首段粘连）
            sq.insert(0, "一")
            subwarn.append(f"{c['title']}：补回小题一")
        if sq:
            exp = [cn(i) for i in range(1, len(sq) + 1)]
            if sq != exp:
                subwarn.append(f"{c['title']}：小题 {'/'.join(sq)}" + ("（已去掉）" if a.drop_bad_subs else ""))
                if a.drop_bad_subs:
                    c["items"] = [(k, x) for k, x in c["items"] if k != "小题" or x == "注释"]
    lines = []
    for c in secs:
        lines.append(f"# {c['title']}")
        lines += [("引" if (qkeys and k == "原" and re.sub(r"[①-⑳\s\ue000\ue001\d]", "", x)[:8] in qkeys and len(x) >= 6) else k) + f"：{x}" for k, x in c["items"]]
        if c["notes"]:
            lines.append("小题：注释")
            lines += [f"原：〔{n}〕{x}" for n, x, _, _ in c["notes"]]
            anchors += [{"sec": c["title"], "n": n, "para": q, "pre": pre} for n, _, q, pre in c["notes"]]
    secs = [[c["title"], c["p"], c["n"], c["c"]] for c in secs]
    (out / f"{a.name}.txt").write_text("\n".join(lines) + "\n", encoding="utf8")
    if a.quote_indent:
        (out / f"{a.name}.quote").write_text("引：行按版面缩进标出\n", encoding="utf8")
    elif (out / f"{a.name}.quote").exists():
        (out / f"{a.name}.quote").unlink()
    if anchors:
        ad = out.parent / "anchors"
        ad.mkdir(exist_ok=True)
        (ad / f"{a.name}.txt.json").write_text(json.dumps(anchors, ensure_ascii=False, indent=0), encoding="utf8")
    (out / f"{a.name}.notes.txt").write_text("\n".join(notes) + ("\n" if notes else ""), encoding="utf8")

    rep = [f"页 {lo}-{hi}，实有 {len(pages)} 页；页眉页脚模式 {sorted(headers)}",
           f"节数 {len(secs)}，合并跨页段 {n_merge}，疑似页脚注释 {len(notes)} 条"]
    miss = sorted(set(range(lo, hi + 1)) - set(pages))
    if miss:
        rep.append(f"缺页：{miss}")
    for t, p, n, c in secs:
        flag = "  ←过短" if c < 300 else ("  ←过长" if c > 30000 else "")
        rep.append(f"节 {t}（起 p{p}）：{n} 段，{c} 字{flag}")
    nums = [t for t, *_ in secs if t.isdigit()]
    if nums and [int(x) for x in nums] != list(range(int(nums[0]), int(nums[0]) + len(nums))):
        rep.append("警告：阿拉伯数字章号不连续")
    odd = Counter()
    for p, t, h, _ in merged:
        if not h:
            if len(t) < 6:
                odd[f"p{p} 极短段"] += 1
            if re.search(r"[A-Za-z]{4,}|[\\|~^]|\.{3,}", t):
                odd[f"p{p} 疑似OCR杂符"] += 1
            if t.count("“") != t.count("”"):
                odd[f"p{p} 引号不成对"] += 1
    rep += [f"{k}：{v}" for k, v in sorted(odd.items())]
    if a.circled_notes:
        rep.append(f"页脚注 {len(fn_text)} 条，锚点 {len(anchors)}；标记与注数不符：{fn_msg}")
    if subwarn: rep.append("小题不连续：" + "；".join(subwarn))
    if ren: rep.append("重编：" + "；".join(ren))
    (out / f"{a.name}.report.txt").write_text("\n".join(rep) + "\n", encoding="utf8")
    print("\n".join(rep[:12]), f"\n……完整报告：{out / (a.name + '.report.txt')}")


if __name__ == "__main__":
    main()
