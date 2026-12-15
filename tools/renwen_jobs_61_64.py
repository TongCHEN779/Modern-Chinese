# 《人文与社会译丛》61—64 号各册（exec 在 mingzhu_jobs.py 的命名空间里）
JOBS.update({
    "论革命": ("61、论革命", ["--quote-block", "--pages", "8-271", "--first", "导言 战争与革命",
        *at([(17, "一 革命的意义"), (54, "二 社会问题"), (106, "三 追求幸福"), (131, "四 立国（一）：构建自由"), (172, "五 立国（二）：新秩序的时代"), (208, "六 革命的传统及其失落的珍宝")]),
        "--run-head", "一革命的意义", "--run-head", "二社会问题", "--run-head", "三追求幸福", "--run-head", "立国(一):构建自由", "--run-head", "四立国(一):构建自由", "--run-head", "立国(二):新秩序的时代", "--run-head", "五立国(二):新秩序的时代", "--run-head", "革命的传统及其失落的珍宝", "--run-head", "六革命的传统及其失落的珍宝",
        "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 61, "title": "论革命", "parts": ["论革命"], "author": "汉娜·阿伦特（Hannah Arendt）"})

_SUB62 = []
for _p6264, _t6264 in [(78, "自我中心"), (84, "平等"), (86, "种族"), (92, "性"), (103, "分离"), (112, "离婚"), (115, "爱"), (125, "性爱"), (251, "思想与文明社会的关系"), (262, "哲学体验"), (277, "启蒙运动的转型"),
                       (286, "斯威夫特的质疑"), (290, "卢梭的激进化与德国大学"), (327, "通识教育"), (337, "大学的分裂"), (346, "学科")]:
    _SUB62 += ["--sub-at", f"{_p6264}|^\\d*{_t6264}$|{_t6264}"]

JOBS.update({
    "美国精神的封闭": ("62、美国精神的封闭", ["--quote-block", "--pages", "8-371", "--skip-pages", "39-40", "--first", "序",
        *at([(16, "前言"), (21, "导言：我们的美德"), (41, "第一部分 大学生"), (43, "白板"), (58, "典籍"), (65, "音乐"), (78, "关系"), (133, "第二部分 虚无主义，美国的风格"), (135, "德国思想的联系"), (152, "两次革命和两种自然状态"),
             (169, "自我"), (176, "创造力"), (181, "文化"), (190, "价值"), (212, "左翼的尼采化或尼采的左翼化"), (222, "我们的无知"), (237, "第三部分 大学"), (239, "从苏格拉底的申辩到海德格尔的就职演说"), (305, "六十年代"), (327, "学生与大学")]),
        "--bef", "369|^结语$|结语", "--drop-at", r"369|^结语$", "--drop-at", r"41|^.{1,8}$", "--drop-at", r"133|^.{1,8}$", "--drop-at", r"237|^.{1,8}$", "--drop-at", r"193|^二$",
        *_SUB62, "--drop", r"^序$", "--run-head", "美国精神的封闭", "--run-head", "卷一大学生", "--run-head", "卷二虚无主义，美国的风格", "--run-head", "卷三大学",
        "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 62, "title": "美国精神的封闭", "parts": ["美国精神的封闭"], "author": "艾伦·布卢姆（Allan Bloom）"})

JOBS.update({
    "浪漫主义的根源": ("63、浪漫主义的根源", ["--quote-block", "--pages", "9-153", "--first", "编者序",
        *at([(17, "一 寻找一个定义"), (36, "二 对启蒙运动的首次攻击"), (59, "三 浪漫主义的真正父辈"), (80, "四 拘谨的浪漫主义者"), (104, "五 奔放的浪漫主义"), (127, "六 持久的影响")]),
        "--run-head", "浪漫主义的根源", "--run-head", "编者序", "--run-head", "寻找一个定义", "--run-head", "一寻找一个定义", "--run-head", "二对启蒙运动的首次攻击", "--run-head", "三浪漫主义的真正父辈", "--run-head", "四拘谨的浪漫主义者", "--run-head", "五奔放的浪漫主义", "--run-head", "六持久的影响",
        "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 63, "title": "浪漫主义的根源", "parts": ["浪漫主义的根源"], "author": "以赛亚·伯林（Isaiah Berlin）"})


def _scaled6264(folder, target=1764):
    """64 号扫描图只有 1187 像素宽，缩进阈值失效：生成一份只把版面 x 坐标按比例放大的副本（<文件夹>·x；y 不动，保持 --quote-block 的 300<y<2000 判据适用）"""
    import json as _j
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
        j = _j.load(open(f, encoding="utf8"))
        k = target / j["W"]
        j["boxes"] = [[b[0] * k, b[1], b[2] * k, b[3]] for b in j["boxes"]]
        j["W"] = target
        _j.dump(j, open(g, "w", encoding="utf8"), ensure_ascii=False)
    return folder + "·x"


_F64 = _scaled6264("64、扭曲的人性之材")
JOBS.update({
    "扭曲的人性之材·编者前言": (_F64, ["--quote-block", "--pages", "9-12", "--first", "编者前言", "--circled-notes", "--drop", r"^编者前言$", "--drop", ONE]),
    "扭曲的人性之材": (_F64, ["--quote-block", "--pages", "13-272", "--first", "一 理想的追求",
        *at([(32, "二 乌托邦观念在西方的衰落"), (59, "三 维柯与文化史"), (80, "四 18世纪欧洲思想中所谓的相对主义"), (102, "五 迈斯特与法西斯主义的起源"), (186, "六 欧洲的统一及其变迁"), (217, "七 浪漫意志的神化：反抗理想世界的神话"), (249, "八 压弯的树枝：论民族主义的兴起")]),
        "--drop-at", r"32|^乌托邦观念在西方的衰落$", "--drop-at", r"80|^18世纪欧洲思想中所谓的相对主义$", "--drop-at", r"102|^迈斯特与法西斯主义的起源$", "--drop-at", r"186|^欧洲的统一及其变迁$",
        "--drop-at", r"217|^(?:浪漫意志的神化[：:]?|反抗理想世界的神话)$", "--drop-at", r"249|^压弯的树枝.{0,20}$",
        "--run-head", "扭曲的人性之材", "--run-head", "二乌托邦观念在西方的衰落", "--run-head", "三维柯与文化史", "--run-head", "四18世纪欧洲思想中所谓的相对主义", "--run-head", "五迈斯特与法西斯主义的起源", "--run-head", "六欧洲的统一及其变迁",
        "--run-head", "七浪漫意志的神化", "--run-head", "八压弯的树枝", "--run-head", "一理想的追求",
        "--sub-at", r"171|^十一$|十一", "--sub-at", r"178|^十二$|十二", "--drop-at", r"171|^X$",
        "--circled-notes", "--drop", ONE]),
})
RENWEN.append({"num": 64, "title": "扭曲的人性之材", "parts": ["扭曲的人性之材·编者前言", "扭曲的人性之材"], "author": "以赛亚·伯林（Isaiah Berlin）"})
