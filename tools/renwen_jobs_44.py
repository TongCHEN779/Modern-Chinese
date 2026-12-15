# 人文与社会译丛 44：雅各布斯《美国大城市的死与生》（exec 在 mingzhu_jobs 的命名空间里）
_C44 = [(36, "第一部分 城市的特性"), (38, "一 人行道的用途：安全"), (67, "二 人行道的用途：交往"), (89, "三 人行道的用途：孩子的同化"),
        (105, "四 街区公园的用途"), (131, "五 城市街区的用途"),
        (164, "第二部分 城市多样化的条件"), (166, "六 产生多样性的因素"), (176, "七 主要用途混合之必要性"), (206, "八 小街段之必要"),
        (216, "九 老建筑之必要"), (230, "十 密度之需要"), (253, "十一 有关多样性的一些神话"),
        (272, "第三部分 衰退和更新的势力"), (274, "十二 多样性的自我毁灭"), (292, "十三 交界真空带的危害"), (307, "十四 非贫民区化和贫民区化"),
        (333, "十五 渐次性资金和急剧性资金"),
        (364, "第四部分 不同的策略"), (366, "十六 对住宅的资助"), (385, "十七 被蚕食的城市与对汽车的限制"), (425, "十八 视觉秩序：局限性和可能性"),
        (449, "十九 拯救和利用廉租住宅区"), (463, "二十 地区管理和规划"), (489, "二十一 城市的问题所在"), (513, "致谢")]
_RH44 = []
for _t44 in ["导言"] + [t for _, t in _C44 if not t.startswith("第") and t != "致谢"]:
    _RH44 += ["--run-head", _t44]


def renwen44_scale(k=1.4):
    """第 44 册：扫描图只有 1111 像素宽，--quote-block 的 150px 缩进阈值失效：把 src/44…/json 换成横向放大 k 倍的副本（只改 x 坐标）。
    重跑 mingzhu_clean 会把 json 又换回符号链接，再跑本册任务前要先调用：
        python3 -c "import sys; sys.path.insert(0,'tools'); import mingzhu_jobs as M; M.renwen44_scale()"
    """
    import json as _j, os as _o, shutil as _sh
    name = next(d for d in _o.listdir(ROOT) if d.startswith("44、"))
    src = Path(ROOT) / name / "json"
    real = Path("/Users/tchen/Documents/Python/OCR/cluster/人文与社会译丛") / name / "json"
    if src.is_symlink():
        _o.unlink(src)
    elif src.exists():
        _sh.rmtree(src)
    src.mkdir()
    for f in real.glob("p*.json"):
        j = _j.load(open(f, encoding="utf8"))
        j["boxes"] = [[b[0] * k, b[1], b[2] * k, b[3]] for b in j["boxes"]]
        j["W"] = j["W"] * k
        _j.dump(j, open(src / f.name, "w", encoding="utf8"), ensure_ascii=False)


JOBS.update({
    "美国大城市的死与生": ("44、美国大城市的死与生", ["--quote-block", "--pages", "10-514", "--first", "导言", *at(_C44), *_RH44,
                      "--mid-sub", "--mid-rel", "--circled-notes", "--drop", ONE, "--drop", r"^导言$", "--drop", r"^图[一二三四五六七八九十]$", "--drop-at", "175|^一$"]),
})
RENWEN.append({"num": 44, "title": "美国大城市的死与生", "parts": ["美国大城市的死与生"], "author": "简·雅各布斯（Jane Jacobs）"})
