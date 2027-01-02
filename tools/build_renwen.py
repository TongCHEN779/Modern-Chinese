#!/usr/bin/env python3
"""《人文与社会译丛》（译林出版社，刘东 主编）：由 OCR 暂存文件生成 src/renwenyushehui。
暂存文件由 tools/mingzhu_jobs.py（kawabata_stage.py）生成，处理流程同 build_mingzhu.py。幂等。

  python3 tools/build_renwen.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_mingzhu as B

# 按丛书文件夹编号排序，不分作者组；页标题带文件夹序号，作者写在页表第四列
_BOOKS = [
    {"num": 6, "title": "现代性的后果", "parts": ["现代性的后果"], "author": "吉登斯（Anthony Giddens）"},
    {"num": 12, "title": "后形而上学思想", "parts": ["后形而上学思想"], "author": "哈贝马斯（Jürgen Habermas）"},
    {"num": 14, "title": "临床医学的诞生", "parts": ["临床医学的诞生·前言", "临床医学的诞生"], "author": "福柯（Michel Foucault）"},
    {"num": 87, "title": "过去与未来之间", "parts": ["过去与未来之间·前言", "过去与未来之间"], "author": "阿伦特（Hannah Arendt）"},
]
import mingzhu_jobs as _J      # 其余各册由 renwen_jobs_*.py 登记
_BOOKS += _J.RENWEN
_BOOKS.sort(key=lambda b: b["num"])
MULTI = {b["parts"][-1]: b["parts"] for b in _BOOKS if len(b["parts"]) > 1}
BOOKS = {"renwenyushehui": [("", [(b["parts"][-1], f"{b['num']}、{b['title']}") for b in _BOOKS])]}
AUTHORS = {f"{b['num']}、{b['title']}": b["author"] for b in _BOOKS}
VOLNAMES = set()

_finish0 = B.finish


def _finish(secs):
    out = []
    for c in _finish0(secs):
        c["title"] = re.sub(r"^(第[一二三四五六七八九十]+部分)(?=\S)", r"\1 ", c["title"])
        L = c["lines"]
        if re.fullmatch(r"第[一二三四五六七八九十]+部分", c["title"]) and L and L[0].startswith("小题：") and not (len(L) > 1 and L[1].startswith("小题：")):
            c["title"] += " " + L[0][3:]      # 部名在版面上是居中的大一号字，被认成了小题
            c["lines"] = L[1:]
            if c.get("anchors"):
                c["anchors"] = {n: (max(p - 1, 0), pre) for n, (p, pre) in c["anchors"].items()}
        L = c["lines"]
        _first = next((l for l in L if l.startswith("小题：")), None)
        if _first == "小题：二" and not L[0].startswith("小题："):      # 一章（篇）首的“一”在版面上缺失
            c["lines"] = ["小题：一"] + L
            if c.get("anchors"):
                c["anchors"] = {n: (p + 1, pre) for n, (p, pre) in c["anchors"].items()}
        out.append(c)
    return out


if __name__ == "__main__":
    B.finish = _finish
    B.MULTI.update(MULTI)
    for slug, groups in BOOKS.items():
        B.build(slug, groups)
    import json
    pj = Path(__file__).resolve().parent.parent / "sources" / "renwenyushehui" / "pages.json"
    rows = json.loads(pj.read_text(encoding="utf8"))
    pj.write_text(json.dumps([r[:3] + [AUTHORS[r[1]]] for r in rows], ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print("注释", B.STATS)
