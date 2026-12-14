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

MULTI = {
    "临床医学的诞生": ["临床医学的诞生·前言", "临床医学的诞生"],
    "过去与未来之间": ["过去与未来之间·前言", "过去与未来之间"],
}
BOOKS = {
    "renwenyushehui": [
        ("吉登斯（Anthony Giddens）", [("现代性的后果", "现代性的后果")]),
        ("福柯（Michel Foucault）", [("临床医学的诞生", "临床医学的诞生")]),
        ("哈贝马斯（Jürgen Habermas）", [("后形而上学思想", "后形而上学思想")]),
        ("阿伦特（Hannah Arendt）", [("过去与未来之间", "过去与未来之间")]),
    ],
}
VOLNAMES = set()

_finish0 = B.finish


def _finish(secs):
    out = []
    for c in _finish0(secs):
        c["title"] = re.sub(r"^(第[一二三四五六七八九十]+部分)(?=\S)", r"\1 ", c["title"])
        out.append(c)
    return out


if __name__ == "__main__":
    B.finish = _finish
    B.MULTI.update(MULTI)
    for slug, groups in BOOKS.items():
        B.build(slug, groups)
    print("注释", B.STATS)
