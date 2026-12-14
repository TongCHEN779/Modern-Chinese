#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/murakami/stage/<作品>.txt，格式见 tools/）生成
《村上春树（Haruki Murakami）》（src/murakamizuopinji）。幂等。

  python3 tools/build_murakami.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/murakami/stage")

AUTHORS = {"猫头鹰在黄昏起飞：村上春树长访谈": "［日］川上未映子 问，村上春树 答", "村上春树小说艺术研究": "尚一鸥 著",
           "爵士乐群英谱": "村上春树 文，和田诚 画", "如果我们的语言是威士忌": "村上春树 文，村上阳子 摄影"}

BOOKS = {
    "murakamizuopinji": [
        ("长篇小说", [("且听风吟", None), ("1973年的弹子球", None), ("寻羊冒险记", None), ("世界尽头与冷酷仙境", None),
                     ("挪威的森林", None), ("舞舞舞", "舞！舞！舞！"), ("国境以南太阳以西", None), ("奇鸟行状录", None),
                     ("斯普特尼克恋人", None), ("海边的卡夫卡", None), ("天黑以后", None),
                     ("1Q84_BOOK1", "1Q84　BOOK1（4月—6月）"), ("1Q84_BOOK2", "1Q84　BOOK2（7月—9月）"),
                     ("1Q84_BOOK3", "1Q84　BOOK3（10月—12月）"), ("多崎作", "没有色彩的多崎作和他的巡礼之年"),
                     ("刺杀骑士团长_1", "刺杀骑士团长　第一部：显形理念篇"), ("刺杀骑士团长_2", "刺杀骑士团长　第二部：流转隐喻篇")]),
        ("短篇小说", [("短篇集_再袭面包店", "再袭面包店"), ("短篇集_列克星敦的幽灵", "列克星敦的幽灵"),
                     ("短篇集_旋转木马鏖战记", "旋转木马鏖战记"), ("短篇集_遇到百分之百的女孩", "遇到百分之百的女孩"),
                     ("短篇集_萤", "萤"), ("短篇集_电视人", "电视人"), ("短篇集_去中国的小船", "去中国的小船"),
                     ("短篇集_神的孩子全跳舞", "神的孩子全跳舞"), ("短篇集_东京奇谭集", "东京奇谭集"),
                     ("短篇集_没有女人的男人们", "没有女人的男人们"), ("羊男的圣诞节", None)]),
        ("随笔", [("随笔_终究悲哀的外国语", "终究悲哀的外国语"), ("随笔_爱吃沙拉的狮子", "爱吃沙拉的狮子"),
                 ("随笔_旋涡猫的找法", "村上朝日堂日记：旋涡猫的找法"), ("随笔_爵士乐群英谱", "爵士乐群英谱"),
                 ("随笔_如果我们的语言是威士忌", "如果我们的语言是威士忌"), ("随笔_当我谈跑步时", "当我谈跑步时，我谈些什么"),
                 ("随笔_我的职业是小说家", "我的职业是小说家")]),
        ("游记", [("游记_远方的鼓声", "远方的鼓声"), ("游记_边境近境", "边境·近境"), ("游记_雨天炎天", "雨天炎天：希腊、土耳其边境纪行")]),
        ("访谈与研究", [("地下", None), ("访谈_猫头鹰在黄昏起飞", "猫头鹰在黄昏起飞：村上春树长访谈"),
                       ("研究_村上春树小说艺术研究", "村上春树小说艺术研究")]),
    ],
}


def load_anchors(name):
    """anchors/<暂存文件名>.txt.json：{"sec","n","para","pre"} 列表 → {(节名, 第几次出现): {n: (para, pre)}}。同名节按 n 重新从 1 起分组。"""
    out = {}
    f = next((x for x in (STAGE.parent / "anchors" / f"{name}.txt.json", STAGE.parent / "anchors" / f"{name}.json") if x.exists()), None)
    if f is None:
        return out
    runs, last = {}, {}
    for a in json.loads(f.read_text(encoding="utf8")):
        t = a["sec"]
        if t not in runs or a["n"] <= last[t]:
            runs[t] = runs.get(t, -1) + 1
        last[t] = a["n"]
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], a["pre"])
    return out


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k))}
            secs.append(cur)
        elif line.strip() and cur is not None:
            cur["lines"].append(line)
    return secs


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def build(slug, groups):
    pages = []
    for group, names in groups:
        for name, ptitle in names:
            if (STAGE / f"{name}.txt").exists():
                pages.append((ptitle or name, group, read_stage(name)))
            else:
                print("缺暂存文件", name)
    out = ROOT / "src" / slug
    if out.exists():
        shutil.rmtree(out)
    chapters, page_list = [], []
    for i, (title, group, secs) in enumerate(pages, 1):
        ps = f"p{i:02d}"
        (out / ps).mkdir(parents=True)
        text = "\n\n".join("# " + s["title"] + "\n" + "\n".join(convert_section(s["lines"], s.get("anchors"))) for s in secs) + "\n"
        (out / ps / "01.txt").write_text(text, encoding="utf8")
        chapters.append({"slug": ps, "title": title, "head": "", "url": "", "revision": "", "heads": [],
                         "sections": [{"title": s["title"], "level": 3, "path": [], "author": "",
                                       "paragraphs": paragraphs(s["lines"])} for s in secs]})
        page_list.append([ps, title, group] + ([AUTHORS[title]] if title in AUTHORS else []))
    src = ROOT / "sources" / slug
    src.mkdir(parents=True, exist_ok=True)
    (src / "chapters.json").write_text(json.dumps(chapters, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    (src / "pages.json").write_text(json.dumps(page_list, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    n_sec = sum(len(c["sections"]) for c in chapters)
    n_chr = sum(len(p) for c in chapters for s in c["sections"] for p in s["paragraphs"])
    print(slug, f"{len(chapters)} 页 {n_sec} 篇 {n_chr} 字")


def main():
    for slug, groups in BOOKS.items():
        build(slug, groups)
    print("注释", STATS)


if __name__ == "__main__":
    main()
