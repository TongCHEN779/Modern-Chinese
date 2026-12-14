#!/usr/bin/env python3
"""太宰治：各作品的整理参数，调用 kawabata_stage.py 生成暂存文件（输出到 OCR/dazai/stage）。只在本机运行，文本不经过 Claude。
用法：python3 tools/dazai_jobs.py [暂存名 ...]（缺省全部）
同一作品只取一个译本：2017 四川文艺出版社的三本（小丑之花、小说灯笼、津轻）优先，其余各取最全的一册；
重复的作品在别册里用 --skip-pages 跳过。导读、年谱、附录评论、译者序跋不收。
"""
import subprocess
import sys
from pathlib import Path

R = "/Users/tchen/Documents/Python/OCR/cluster/太宰治（Osamu Dazai）/"
OUT = "/Users/tchen/Documents/Python/OCR/dazai/stage"
STAGE = Path(__file__).resolve().parent / "kawabata_stage.py"
NOHEAD = "^$x"
NUM = r"^[一二三四五六七八九十]{1,3}$"
DROP_SPAM = ["--drop", r"^.*xiaolipan\.com.*$"]


def at(lst):
    return ["--at", ",".join(f"{p}:{t}" for p, t in lst)]


JOBS = {
    "人间失格": ("人间失格", ["--pages", "8-148", "--heading", NOHEAD, "--first", "序", "--circled-notes", *at([(12, "第一手札"), (28, "第二手札"), (78, "第三手札"), (144, "后记")])]),
    "樱桃": ("人间失格", ["--pages", "152-161", "--heading", NOHEAD, "--first", "樱桃", "--circled-notes", *at([(152, "樱桃")])]),
    "奔跑吧": ("奔跑吧！梅勒斯", ["--pages", "8-297", "--skip-pages", "180-217", "--heading", NOHEAD, "--first", "往事", "--circled-notes", "--sub", r"^(第[一二三四五六七八九十]+章|[一二三四五六七八九十]{1,2})$",
                           *at([(8, "往事"), (66, "越级申诉"), (94, "叮叮当当"), (120, "奔跑吧！梅勒斯"), (142, "东京八景"), (220, "富岳百景"), (252, "如是我闻")])]),
    "女生徒": ("女生徒", ["--pages", "8-267", "--skip-pages", "122-137,228-243,258-267", "--heading", NOHEAD, "--first", "皮肤与心", "--circled-notes", "--sub", NUM,
                       *at([(8, "皮肤与心"), (36, "叶樱与魔笛"), (48, "灯笼"), (60, "蟋蟀"), (82, "等待"), (88, "阿三"), (110, "货币"), (138, "女生徒"), (192, "千代女"), (214, "招待夫人"), (244, "谁都不知道")])]),
    "小丑之花": ("小丑之花", ["--pages", "7-170", "--heading", NOHEAD, "--first", "小丑之花", "--endnotes", *at([(7, "小丑之花"), (49, "逆行"), (65, "他已非昔日之他"), (97, "狂言之神"), (113, "虚构之春")])]),
    "小说灯笼": ("小说灯笼", ["--pages", "14-179", "--heading", NOHEAD, "--first", "小说灯笼", "--endnotes", "--drop", r"^小说灯笼[\(（]\d[\)）]$", "--sub", r"^其[一二三四五六七八九十]$",
                         *at([(51, "黄道吉日"), (68, "东京来信"), (72, "香鱼小姐"), (79, "十二月八日"), (88, "羞耻"), (96, "雪夜的故事"), (102, "作家手札"), (108, "小相簿"),
                              (115, "厚脸皮"), (127, "谁"), (138, "戒酒之心"), (142, "漫谈服装"), (154, "猫头鹰通信"), (161, "新郎"), (169, "永别")])]),
    "御伽草纸": ("御伽草纸", ["--pages", "11-117", "--heading", NOHEAD, "--first", "楔子", "--endnotes", "--quote-indent", "55", *DROP_SPAM,
                          *at([(11, "楔子"), (13, "肉瘤公公"), (27, "浦岛太郎"), (55, "喀嗤喀嗤山"), (74, "舌切雀"), (94, "清贫谭"), (105, "竹青·新曲聊斋志异")])]),
    "斜阳": ("斜阳", ["--pages", "21-154", "--heading", NOHEAD, "--first", "斜阳", "--circled-notes", "--sub", NUM, *at([(21, "斜阳"), (129, "维庸之妻")])]),
    "惜别": ("惜别", ["--pages", "35-161", "--heading", NOHEAD, "--first", "惜别", "--circled-notes", *at([(160, "后记")])]),
    "津轻": ("津轻", ["--pages", "14-159", "--heading", NOHEAD, "--first", "序章", "--endnotes", *at([(14, "序章"), (33, "巡礼"), (41, "蟹田"), (62, "外滨"), (97, "津轻平原"), (128, "西海岸")])]),
    "正义与微笑": ("潘多拉的盒子", ["--pages", "11-152", "--heading", NOHEAD, "--first", "正义与微笑", "--circled-notes", "--sub", r"^(.{1,3}月.{1,3}日星期.|[一二三四五六七八九十]{1,2})$"]),
    "潘多拉的盒子": ("潘多拉的盒子", ["--pages", "155-275", "--heading", NOHEAD, "--first", "致读者", "--circled-notes", "--sub", NUM,
                                 *at([(155, "致读者"), (156, "大幕拉开"), (164, "健康道场"), (174, "金钟儿"), (179, "生存与死亡"), (187, "小正"), (198, "关于卫生"), (204, "大波斯菊"),
                                      (212, "妹妹"), (220, "考验"), (234, "压缩饼干"), (243, "口红"), (252, "花宵先生"), (265, "竹小姐")])]),
    "阴火": ("阴火", ["--pages", "8-287", "--skip-pages", "122-149,178-235", "--heading", NOHEAD, "--first", "列车", "--circled-notes", "--sub", NUM,
                    *at([(8, "列车"), (18, "鱼服记"), (34, "叶"), (60, "猴岛"), (76, "地球图"), (92, "猿面冠者"), (150, "阴火"), (236, "传奇小说"), (274, "盲草子")])]),
}


def main():
    names = sys.argv[1:] or list(JOBS)
    for n in names:
        folder, extra = JOBS[n]
        print("==", n, flush=True)
        subprocess.run([sys.executable, str(STAGE), "--src", R + folder, "--name", n, "--out", OUT, *extra, "--strict-term-notes", "--no-term-notes"], check=True)


if __name__ == "__main__":
    main()
