#!/usr/bin/env python3
"""芥川龙之介：以《芥川龙之介全集》（山东文艺出版社 2005，高慧勤、魏大海主编）五卷为底本的整理参数，调用 kawabata_stage.py
生成暂存文件（输出到 OCR/akutagawa/stage）。只在本机运行，文本不经过 Claude。  用法：python3 tools/akutagawa_jobs.py [暂存名 ...]
篇首页由版面判定（篇首页正文起点靠下 + 大字标题，见 akutagawa_open.py）；OCR 丢字的标题在 FIX 里按页码人工指定。
译者前言、目录、分部页（小品/随笔/诗歌/游记/评论/评书/评剧/杂录）不收。
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from akutagawa_open import R, openers

OUT = "/Users/tchen/Documents/Python/OCR/akutagawa/stage"
STAGE = Path(__file__).resolve().parent / "kawabata_stage.py"
NOHEAD = "^$x"
SUB = r"^([一二三四五六七八九十]{1,3}|上|中|下|序幕|小序|终)$"
DROPS = ["--drop", r"^[（(]以上由.{1,12}译[）)]\)?i?$", "--drop", r"^\(?\d{4}年.{0,6}\)?$"]

FIX = {
    1: {67: "鼻子", 119: "猴子", 142: "烟管", 158: "运", 83: "虱子", 263: "浪迹天涯的犹太人", 539: "蜜柑", 684: "舞会", 693: "秋", 567: "路上",
        772: "老年素戋鸣尊", 817: "影", 721: "女性"},
    2: {142: "俊宽", 167: "将军", 206: "小火车", 229: "仙人", 235: "庭院", 261: "鱼市的河岸", 275: "阿吟", 335: "志野", 342: "保吉的手记",
        355: "小白", 365: "孩儿的病", 373: "鞠躬", 379: "小儿乖乖", 468: "少年", 513: "大导寺信辅的半生", 534: "马腿", 758: "冬与信"},
    3: {43: "窗口", 45: "服装", 107: "老虎的故事", 114: "梦吃", 116: "O君的新秋", 103: "腊梅", 125: "我", 353: "鉴赏", 396: "当一九二三年九月一日大地震发生之际",
        409: "大地震备忘录", 412: "解嘲", 436: "关于收藏", 452: "再三注意帖", 464: "结婚难与恋爱难", 494: "东西问答", 518: "俳句", 557: "来自我的瑞士"},
    4: {20: "摈弃不良倾向", 102: "随想", 207: "近松君的正规小说", 682: "栩栩如生的文章", 696: "爱读书籍印象", 582: "佐藤春夫（又及）"},
}
SKIP = {1: set(), 2: {766}, 3: {12, 214, 516, 622}, 4: {14, 211, 460, 500, 550, 612}, 5: set()}
EXTRA = {3: {624: "中国游记：自序", 625: "上海游记", 674: "江南游记", 745: "长江游记", 756: "北京日记抄", 767: "杂信一束",
            800: "田端日记", 806: "我鬼窟日录", 813: "长崎日录", 817: "澄江堂日录", 819: "轻井泽日记", 821: "晚春卖文日记"}}


def tidy(t):
    t = t.split("/")[0]
    t = re.sub(r"[①-⑳]", "", t).strip()
    return {"0君的新秋": "O君的新秋"}.get(t, t)


def at_list(v, a, b):
    d = {}
    for p, t in openers(v, a, b):
        if p in SKIP[v]:
            continue
        d[p] = FIX[v].get(p) or tidy(t)
    for p, t in EXTRA.get(v, {}).items():
        if a <= p <= b:
            d[p] = t
    for p, t in FIX[v].items():
        if a <= p <= b:
            d[p] = t
    bad = [(p, t) for p, t in d.items() if not t]
    if bad:
        raise SystemExit(f"缺标题：{bad}")
    return ",".join(f"{p}:{t}" for p, t in sorted(d.items()))


def job(v, a, b, first=None, extra=()):
    folder = f"芥川龙之介全集（第{v}卷）"
    args = ["--pages", f"{a}-{b}", "--heading", NOHEAD, "--circled-notes", "--sub", SUB, "--drop-bad-subs", "--mid-sub", *DROPS, *extra]
    if v != 5 and a not in (0,):
        args += ["--at", at_list(v, a, b)]
    if first:
        args += ["--first", first]
    return folder, args


JOBS = {
    "小说（上）": job(1, 33, 873),
    "小说（下）": job(2, 12, 855),
    "小品": job(3, 14, 213),
    "随笔": job(3, 216, 515),
    "诗歌": job(3, 518, 621),
    "游记": job(3, 624, 797),
    "日记": job(3, 800, 823),
    "评论": job(4, 16, 459),
    "评书": job(4, 462, 499),
    "评剧": job(4, 502, 549, first="评《结婚之前》"),
    "人物记": job(4, 552, 611),
    "序跋": job(4, 617, 679),
    "杂录": job(4, 680, 727),
    "书简": ("芥川龙之介全集（第5卷）", ["--pages", "10-687", "--first", "书简", "--circled-notes", *DROPS, "--sub", r"^\d{1,4} ?[^，。]{4,60}$", "--heading",
                                  r"^(明治|大正|昭和).{1,3}年[（(]\d{4}[）)]?$|^明治四十五年 ?大正元年（1912）$|^大正十五年 ?昭和元年（1926）$",
                                  "--tfix", "大正十年（1922）=>大正十一年（1922）", "--tfix", "明治四十三年（1910)=>明治四十三年（1910）",
                                  "--tfix", "明治四十五年 大正元年（1912）=>明治四十五年·大正元年（1912）", "--tfix", "大正十五年 昭和元年（1926）=>大正十五年·昭和元年（1926）"]),
    "遗书": ("芥川龙之介全集（第5卷）", ["--pages", "690-699", "--heading", NOHEAD, "--circled-notes", "--drop-bad-subs", *DROPS,
                                  "--at", "690:给一个老友的信,695:致小穴隆一,697:给我的儿子们"]),
    "年谱": ("芥川龙之介全集（第5卷）", ["--pages", "702-714", "--heading", NOHEAD, "--first", "年谱", "--circled-notes", "--drop-bad-subs",
                                   "--sub", r"^(18|19)\d\d年(\S{0,6})$", "--drop", r"^年谱.*$", "--drop", r"^根据.*年谱编译$"]),
}


def main():
    names = sys.argv[1:] or list(JOBS)
    for n in names:
        folder, extra = JOBS[n]
        print("==", n, flush=True)
        subprocess.run([sys.executable, str(STAGE), "--src", R + folder, "--name", n, "--out", OUT, *extra, "--strict-term-notes"], check=True)


if __name__ == "__main__":
    main()
