#!/usr/bin/env python3
"""由 OCR 暂存文件（/Users/tchen/Documents/Python/OCR/mingzhu/stage/<作品>.txt）生成
《名著名译插图本》（src/mingzhumingyi，人民文学出版社）。幂等。

  python3 tools/build_mingzhu.py
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_convert import STATS, convert_section
from textfix import fix_lone_chars, strip_title_heads, strip_pagemark, demote_short_quotes, join_full, join_open, merge_wrapped, verse_groups

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path("/Users/tchen/Documents/Python/OCR/mingzhu/stage")

# 暂存文件名 → 页标题。暂存文件由 tools/mingzhu_jobs.py（kawabata_stage.py）从 OCR 生成；各册译者见 sources/mingzhumingyi/README.md。
SPLIT = "*"
# 一页由几个暂存文件接成（前言/后记在前后）
MULTI = {
    "复活": ["复活", "复活·关于"],
    "罪与罚": ["罪与罚·前言", "罪与罚"],
    "奥勃洛莫夫": ["奥勃洛莫夫·前言", "奥勃洛莫夫"],
    "被欺凌与被侮辱的": ["被欺凌与被侮辱的·前言", "被欺凌与被侮辱的"],
    "钢铁是怎样炼成的": ["钢铁是怎样炼成的", "钢铁是怎样炼成的·译后记"],
    "伊凡·杰尼索维奇的一天": ["伊凡·杰尼索维奇的一天·序", "伊凡·杰尼索维奇的一天"],
    "包法利夫人": ["包法利夫人·前言", "包法利夫人"],
    "情感教育": ["情感教育·前言", "情感教育"],
    "漂亮朋友": ["漂亮朋友·译本序", "漂亮朋友"],
    "莫班小姐": ["莫班小姐·译本序", "莫班小姐"],
    "娜娜": ["娜娜·前言", "娜娜"],
    "莫泊桑短篇小说选": ["莫泊桑短篇小说选·前言", "莫泊桑短篇小说选"],
    "契诃夫短篇小说选": ["契诃夫短篇小说选·前言", "契诃夫短篇小说选"],
    "欧·亨利短篇小说选": ["欧·亨利短篇小说选·前言", "欧·亨利短篇小说选"],
    "劳伦斯中短篇小说选": ["劳伦斯中短篇小说选·前言", "劳伦斯中短篇小说选"],
    "爱伦·坡短篇小说集": ["爱伦·坡短篇小说集·前言", "爱伦·坡短篇小说集", "爱伦·坡短篇小说集·年谱"],
    "梅里美中短篇小说集": ["梅里美中短篇小说集·前言", "梅里美中短篇小说集"],
    "欧文短篇小说选": ["欧文短篇小说选·前言", "欧文短篇小说选"],
    "杰克·伦敦小说选": ["杰克·伦敦小说选·前言", "杰克·伦敦小说选"],
    "马克·吐温中短篇小说选": ["马克·吐温中短篇小说选·前言", "马克·吐温中短篇小说选"],
    "茨威格中短篇小说选": ["茨威格中短篇小说选·前言", "茨威格中短篇小说选"],
    "纪德小说选": ["纪德小说选·前言", "纪德小说选"],
    "特罗洛普中短篇小说精选": ["特罗洛普中短篇小说精选·前言", "特罗洛普中短篇小说精选"],
    "萨基短篇小说选": ["萨基短篇小说选·前言", "萨基短篇小说选"],
    "奥康纳短篇小说选": ["奥康纳短篇小说选·前言", "奥康纳短篇小说选"],
    "格林童话全集": ["格林童话全集·前言", "格林童话全集"],
    "伊索寓言": ["伊索寓言·前言", "伊索寓言"],
    "克雷洛夫寓言全集": ["克雷洛夫寓言全集·前言", "克雷洛夫寓言全集"],
    "荷马史诗·伊利亚特": ["荷马史诗·伊利亚特·前言", "荷马史诗·伊利亚特"],
    "荷马史诗·奥德赛": ["荷马史诗·奥德赛·前言", "荷马史诗·奥德赛"],
    "希腊神话和传说": ["希腊神话和传说", "希腊神话和传说·译后记"],
    "古希腊戏剧选": ["古希腊戏剧选·前言", "古希腊戏剧选"],
    "十日谈": ["十日谈·前言", "十日谈·原序", "十日谈"],
    "坎特伯雷故事": ["坎特伯雷故事"],
    "浮士德": ["浮士德·说明", "浮士德·前言", "浮士德"],
    "一千零一夜": ["一千零一夜·前言", "一千零一夜"],
    "亚瑟王之死": ["亚瑟王之死·前言", "亚瑟王之死（上）", "亚瑟王之死（下）"],
    "莎士比亚悲剧五种": ["莎士比亚悲剧五种·前言", "莎士比亚悲剧五种"],
    "巨人传": ["巨人传·代序", "巨人传"],
    "培根随笔集": ["培根随笔集·译序", "培根随笔集"],
    "蒙田随笔": ["蒙田随笔·译者序", "蒙田随笔"],
    "名人传": ["名人传·译本序", "名人传·卷首语", "名人传"],
    "伊豆舞女": ["川端康成·前言", "伊豆舞女"],
    "源氏物语": ["源氏物语·前言", "源氏物语"],
    "破戒": ["破戒·前言", "破戒", "破戒·后记"],
    "冰岛渔夫": ["冰岛渔夫·译本序", "冰岛渔夫"],
    "叶甫盖尼·奥涅金": ["叶甫盖尼·奥涅金·前言", "叶甫盖尼·奥涅金", "叶甫盖尼·奥涅金·后记"],
    "普希金诗选": ["普希金诗选·前言", "普希金诗选"],
    "泰戈尔诗选": ["泰戈尔诗选·前言", "泰戈尔诗选·译者前记", "泰戈尔诗选·故事诗", "泰戈尔诗选·吉檀迦利", "泰戈尔诗选·新月集译序", "泰戈尔诗选·新月集", "泰戈尔诗选·园丁集"],
    "莱蒙托夫诗选": ["莱蒙托夫·前言", "莱蒙托夫诗选"],
    "儿子与情人": ["儿子与情人·前言", "儿子与情人"],
    "十二把椅子": ["十二把椅子·译者序", "十二把椅子"],
    "沉船": ["沉船·前言", "沉船"],
    "诱拐": ["诱拐·前言", "诱拐"],
    "青年近卫军": ["青年近卫军·前言", "青年近卫军"],
    "飘": ["飘·译本序", "飘"],
    "苦难历程": ["苦难历程·前言", "苦难历程"],
    "血字的研究": ["福尔摩斯四大奇案·前言", "血字的研究"],
    "草原和群山的故事": ["草原和群山的故事·前言", "草原和群山的故事"],
    "一生": ["一生·译本序", "一生"],
    "这里的黎明静悄悄": ["这里的黎明静悄悄·前言", "这里的黎明静悄悄"],
    "八十天环游地球": ["八十天环游地球·前言", "八十天环游地球"],
    "玛尔戈王后": ["玛尔戈王后·前言", "玛尔戈王后"],
    "都兰趣话": ["都兰趣话·译者序", "都兰趣话"],
    "城与年": ["城与年·序言", "城与年"],
    "怎么办": ["怎么办·前言", "怎么办"],
    "好兵帅克历险记": ["好兵帅克历险记·前言", "好兵帅克历险记·作者序", "好兵帅克历险记"],
    "贝姨": ["贝姨·译本序", "贝姨"],
    "童年": ["童年·前言", "童年"],
    "往事与随想": ["往事与随想·译者前言", "往事与随想·序言", "往事与随想·上", "往事与随想·中", "往事与随想·下"],
    "忏悔录": ["忏悔录·译本序", "忏悔录", "忏悔录·附录"],
    "瓦尔登湖": ["瓦尔登湖·前言", "瓦尔登湖"],
    "文字生涯": ["文字生涯·译本序", "文字生涯"],
    "老妇还乡": ["老妇还乡·译本序", "老妇还乡"],
    "彼得堡故事": ["彼得堡故事·前言", "彼得堡故事"],
    "狄康卡近乡夜话": ["狄康卡近乡夜话·译者序", "狄康卡近乡夜话"],
    "红与黑": ["红与黑·译本序", "红与黑"],
    "巴黎圣母院": ["巴黎圣母院·序跋", "巴黎圣母院"],
    "欧也妮·葛朗台": ["欧也妮·葛朗台·前言", "欧也妮·葛朗台"],
    "死魂灵": ["死魂灵·前言", "死魂灵"],
    "大师和玛格丽特": ["大师和玛格丽特·前言", "大师和玛格丽特"],
    "战争与和平": ["战争与和平·前言", "战争与和平"],
    "安娜·卡列尼娜": ["安娜·卡列尼娜·译本序", "安娜·卡列尼娜（上）", "安娜·卡列尼娜（下）"],
    "静静的顿河": ["静静的顿河（1）", "静静的顿河（2）", "静静的顿河（3）", "静静的顿河（4）"],
    "了不起的盖茨比": ["了不起的盖茨比·前言", "了不起的盖茨比"],
    "夜色温柔": ["夜色温柔·前言", "夜色温柔"],
    "汤姆·索亚历险记": ["汤姆·索亚历险记·前言", "汤姆·索亚历险记"],
    "哈克贝利·费恩历险记": ["哈克贝利·费恩历险记·前言", "哈克贝利·费恩历险记"],
    "白鲸": ["白鲸·前言", "白鲸·词源与摘录", "白鲸"],
    "汤姆叔叔的小屋": ["汤姆叔叔的小屋·前言", "汤姆叔叔的小屋"],
    "嘉莉妹妹": ["嘉莉妹妹·序", "嘉莉妹妹"],
    "马丁·伊登": ["马丁·伊登·前言", "马丁·伊登"],
    "红色的英勇标志": ["红色的英勇标志·前言", "红色的英勇标志"],
    "小妇人": ["小妇人·前言", "小妇人"],
    "傲慢与偏见": ["傲慢与偏见·前言", "傲慢与偏见"],
    "爱玛": ["爱玛·前言", "爱玛"],
    "艾凡赫": ["艾凡赫·前言", "艾凡赫"],
    "吉姆爷": ["吉姆爷·前言", "吉姆爷"],
    "米德尔马契": ["米德尔马契·前言", "米德尔马契", "米德尔马契（下）"],
    "巴赛特的最后纪事": ["巴赛特的最后纪事·前言", "巴赛特的最后纪事（上）", "巴赛特的最后纪事（下）"],
    "德伯家的苔丝": ["德伯家的苔丝·序跋", "德伯家的苔丝"],
    "卡斯特桥市长": ["卡斯特桥市长·前言", "卡斯特桥市长"],
    "金银岛": ["金银岛·前言", "金银岛"],
    "鲁滨孙飘流记": ["鲁滨孙飘流记·译本序", "鲁滨孙飘流记"],
    "基度山伯爵": ["基度山伯爵·前言", "基度山伯爵"],
}
# 头一个“部/章”的标题被版面里的章序号吃掉，成了名为“一”的节：改回部名，补小题“一”
FIRSTNAME = {"安娜·卡列尼娜（上）": "第一部", "安娜·卡列尼娜（下）": "第五部", "罪与罚": "第一部", "罗亭": "罗亭", "钢铁是怎样炼成的": "第一部", "包法利夫人": "第一部", "情感教育": "第一部", "漂亮朋友": "第一部", "茶花女": "茶花女", "莫班小姐": "作者序", "爱玛": "第一部", "金银岛": "第一部", "德伯家的苔丝": "第一期", "卡斯特桥市长": "卡斯特桥市长", "夜色温柔": "第一卷", "汤姆·索亚历险记": "序"}
INITVOL = {"往事与随想·上": "第一卷 ", "往事与随想·中": "第四卷 ", "往事与随想·下": "第六卷 ", "忏悔录": "第一部 ", "十二把椅子": "第一部 ", "好兵帅克历险记": "第一卷 ", "青年近卫军": "第一部 ", "静静的顿河（1）": "第一部 ", "死魂灵": "第一卷 ", "大师和玛格丽特": "第一部 ", "爱玛": "第一部 ", "金银岛": "第一部 ", "巨人传": "第一部 "}
VOLNAMES = {"往事与随想·上", "往事与随想·中", "往事与随想·下", "忏悔录", "儿子与情人", "十二把椅子", "青年近卫军", "飘", "苦难历程", "血字的研究", "恐怖谷", "好兵帅克历险记", "巨人传", "死魂灵", "大师和玛格丽特", "静静的顿河（1）", "静静的顿河（2）", "静静的顿河（3）", "静静的顿河（4）", "夜色温柔", "红与黑", "爱玛", "金银岛", "米德尔马契", "米德尔马契（下）"}      # 红与黑：卷名节后面的章题加卷名前缀
BOOKS = {
    "mingzhumingyi": [
        ("列夫·托尔斯泰（Leo Tolstoy）", [("战争与和平", "战争与和平"), ("安娜·卡列尼娜", "安娜·卡列尼娜"), ("复活", "复活")]),
        ("陀思妥耶夫斯基（Fyodor Dostoevsky）", [("罪与罚", "罪与罚"), ("被欺凌与被侮辱的", "被欺凌与被侮辱的")]),
        ("冈察洛夫（Ivan Goncharov）", [("奥勃洛莫夫", "奥勃洛莫夫")]),
        ("屠格涅夫（Ivan Turgenev）", [("前夜", "前夜"), ("父与子", "父与子"), ("罗亭", "罗亭"), ("贵族之家", "贵族之家")]),
        ("高尔基（Maxim Gorky）", [("母亲", "母亲"), ("童年", "童年"), ("在人间", "在人间"), ("我的大学", "我的大学")]),
        ("奥斯特洛夫斯基（Nikolai Ostrovsky）", [("钢铁是怎样炼成的", "钢铁是怎样炼成的")]),
        ("索尔仁尼琴（Aleksandr Solzhenitsyn）", [("伊凡·杰尼索维奇的一天", "伊凡·杰尼索维奇的一天")]),
        ("果戈理（Nikolai Gogol）", [("死魂灵", "死魂灵"), ("彼得堡故事", "彼得堡故事"), ("狄康卡近乡夜话", "狄康卡近乡夜话")]),
        ("布尔加科夫（Mikhail Bulgakov）", [("大师和玛格丽特", "大师和玛格丽特")]),
        ("肖洛霍夫（Mikhail Sholokhov）", [("静静的顿河", "静静的顿河")]),
        ("雨果（Victor Hugo）", [("巴黎圣母院", "巴黎圣母院")]),
        ("巴尔扎克（Honoré de Balzac）", [("欧也妮·葛朗台", "欧也妮·葛朗台"), ("贝姨", "贝姨"), ("都兰趣话", "都兰趣话")]),
        ("契诃夫（Anton Chekhov）", [("契诃夫短篇小说选", "契诃夫短篇小说选")]),
        ("欧·亨利（O. Henry）", [("欧·亨利短篇小说选", "欧·亨利短篇小说选")]),
        ("D. H. 劳伦斯（D. H. Lawrence）", [("儿子与情人", "儿子与情人"), ("劳伦斯中短篇小说选", "劳伦斯中短篇小说选")]),
        ("爱伦·坡（Edgar Allan Poe）", [("爱伦·坡短篇小说集", "爱伦·坡短篇小说集")]),
        ("梅里美（Prosper Mérimée）", [("梅里美中短篇小说集", "梅里美中短篇小说集")]),
        ("华盛顿·欧文（Washington Irving）", [("欧文短篇小说选", "欧文短篇小说选")]),
        ("茨威格（Stefan Zweig）", [("茨威格中短篇小说选", "茨威格中短篇小说选")]),
        ("纪德（André Gide）", [("纪德小说选", "纪德小说选")]),
        ("萨基（Saki）", [("萨基短篇小说选", "萨基短篇小说选")]),
        ("弗兰克·奥康纳（Frank O'Connor）", [("奥康纳短篇小说选", "奥康纳短篇小说选")]),
        ("格林兄弟（Jacob and Wilhelm Grimm）", [("格林童话全集", "格林童话全集")]),
        ("伊索（Aesop）", [("伊索寓言", "伊索寓言")]),
        ("克雷洛夫（Ivan Krylov）", [("克雷洛夫寓言全集", "克雷洛夫寓言全集")]),
        ("荷马（Homer）", [("荷马史诗·伊利亚特", "荷马史诗·伊利亚特"), ("荷马史诗·奥德赛", "荷马史诗·奥德赛")]),
        ("古希腊剧作家（Greek playwrights）", [("古希腊戏剧选", "古希腊戏剧选")]),
        ("施瓦布（Gustav Schwab）", [("希腊神话和传说", "希腊神话和传说")]),
        ("薄伽丘（Giovanni Boccaccio）", [("十日谈", "十日谈")]),
        ("乔叟（Geoffrey Chaucer）", [("坎特伯雷故事", "坎特伯雷故事")]),
        ("歌德（Johann Wolfgang von Goethe）", [("浮士德", "浮士德")]),
        ("佚名（Anonymous）", [("一千零一夜", "一千零一夜")]),
        ("马洛礼（Thomas Malory）", [("亚瑟王之死", "亚瑟王之死")]),
        ("莎士比亚（William Shakespeare）", [("莎士比亚悲剧五种", "莎士比亚悲剧五种")]),
        ("拉伯雷（François Rabelais）", [("巨人传", "巨人传")]),
        ("培根（Francis Bacon）", [("培根随笔集", "培根随笔集")]),
        ("蒙田（Michel de Montaigne）", [("蒙田随笔", "蒙田随笔")]),
        ("罗曼·罗兰（Romain Rolland）", [("名人传", "名人传")]),
        ("川端康成（Kawabata Yasunari）", [("伊豆舞女", "伊豆舞女"), ("雪国", "雪国"), ("千鹤", "千鹤"), ("古都", "古都")]),
        ("普希金（Alexander Pushkin）", [("叶甫盖尼·奥涅金", "叶甫盖尼·奥涅金"), ("普希金诗选", "普希金诗选")]),
        ("泰戈尔（Rabindranath Tagore）", [("沉船", "沉船"), ("泰戈尔诗选", "泰戈尔诗选")]),
        ("莱蒙托夫（Mikhail Lermontov）", [("当代英雄", "当代英雄"), ("莱蒙托夫诗选", "莱蒙托夫诗选")]),
        ("儒勒·凡尔纳（Jules Verne）", [("八十天环游地球", "八十天环游地球")]),
        ("伊利夫与彼得罗夫（Ilya Ilf and Yevgeny Petrov）", [("十二把椅子", "十二把椅子")]),
        ("费定（Konstantin Fedin）", [("城与年", "城与年")]),
        ("哈谢克（Jaroslav Hašek）", [("好兵帅克历险记", "好兵帅克历险记")]),
        ("车尔尼雪夫斯基（Nikolay Chernyshevsky）", [("怎么办", "怎么办")]),
        ("柯南·道尔（Arthur Conan Doyle）", [("血字的研究", "血字的研究"), ("恐怖谷", "恐怖谷"), ("四签名", "四签名"), ("巴斯克维尔的猎犬", "巴斯克维尔的猎犬")]),
        ("阿·托尔斯泰（Aleksey Tolstoy）", [("苦难历程", "苦难历程")]),
        ("瓦西里耶夫（Boris Vasilyev）", [("这里的黎明静悄悄", "这里的黎明静悄悄")]),
        ("法捷耶夫（Alexander Fadeyev）", [("青年近卫军", "青年近卫军")]),
        ("米切尔（Margaret Mitchell）", [("飘", "飘")]),
        ("艾特玛托夫（Chingiz Aitmatov）", [("草原和群山的故事", "草原和群山的故事")]),
        ("赫尔岑（Alexander Herzen）", [("往事与随想", "往事与随想")]),
        ("卢梭（Jean-Jacques Rousseau）", [("忏悔录", "忏悔录")]),
        ("梭罗（Henry David Thoreau）", [("瓦尔登湖", "瓦尔登湖")]),
        ("萨特（Jean-Paul Sartre）", [("文字生涯", "文字生涯")]),
        ("迪伦马特（Friedrich Dürrenmatt）", [("老妇还乡", "老妇还乡")]),
        ("紫式部（Murasaki Shikibu）", [("源氏物语", "源氏物语")]),
        ("岛崎藤村（Shimazaki Toson）", [("破戒", "破戒")]),
        ("皮埃尔·洛蒂（Pierre Loti）", [("冰岛渔夫", "冰岛渔夫"), ("菊子夫人", "菊子夫人")]),
        ("司汤达（Stendhal）", [("红与黑", "红与黑")]),
        ("福楼拜（Gustave Flaubert）", [("包法利夫人", "包法利夫人"), ("情感教育", "情感教育")]),
        ("莫泊桑（Guy de Maupassant）", [("一生", "一生"), ("漂亮朋友", "漂亮朋友"), ("莫泊桑短篇小说选", "莫泊桑短篇小说选")]),
        ("大仲马（Alexandre Dumas）", [("基度山伯爵", "基度山伯爵"), ("玛尔戈王后", "玛尔戈王后")]),
        ("小仲马（Alexandre Dumas fils）", [("茶花女", "茶花女")]),
        ("戈蒂耶（Théophile Gautier）", [("莫班小姐", "莫班小姐")]),
        ("左拉（Émile Zola）", [("娜娜", "娜娜")]),
        ("菲茨杰拉德（F. Scott Fitzgerald）", [("了不起的盖茨比", "了不起的盖茨比"), ("夜色温柔", "夜色温柔")]),
        ("马克·吐温（Mark Twain）", [("汤姆·索亚历险记", "汤姆·索亚历险记"), ("哈克贝利·费恩历险记", "哈克贝利·费恩历险记"), ("马克·吐温中短篇小说选", "马克·吐温中短篇小说选")]),
        ("梅尔维尔（Herman Melville）", [("白鲸", "白鲸")]),
        ("斯托夫人（Harriet Beecher Stowe）", [("汤姆叔叔的小屋", "汤姆叔叔的小屋")]),
        ("德莱塞（Theodore Dreiser）", [("嘉莉妹妹", "嘉莉妹妹")]),
        ("杰克·伦敦（Jack London）", [("马丁·伊登", "马丁·伊登"), ("杰克·伦敦小说选", "杰克·伦敦小说选")]),
        ("斯蒂芬·克莱恩（Stephen Crane）", [("红色的英勇标志", "红色的英勇标志")]),
        ("路易莎·梅·奥尔科特（Louisa May Alcott）", [("小妇人", "小妇人")]),
        ("简·奥斯丁（Jane Austen）", [("傲慢与偏见", "傲慢与偏见"), ("爱玛", "爱玛")]),
        ("司各特（Walter Scott）", [("艾凡赫", "艾凡赫")]),
        ("笛福（Daniel Defoe）", [("鲁滨孙飘流记", "鲁滨孙飘流记")]),
        ("乔治·爱略特（George Eliot）", [("米德尔马契", "米德尔马契")]),
        ("哈代（Thomas Hardy）", [("德伯家的苔丝", "德伯家的苔丝"), ("卡斯特桥市长", "卡斯特桥市长")]),
        ("特罗洛普（Anthony Trollope）", [("巴赛特的最后纪事", "巴赛特的最后纪事"), ("特罗洛普中短篇小说精选", "特罗洛普中短篇小说精选")]),
        ("斯蒂文森（Robert Louis Stevenson）", [("金银岛", "金银岛"), ("化身博士", "化身博士"), ("诱拐", "诱拐")]),
        ("康拉德（Joseph Conrad）", [("吉姆爷", "吉姆爷")]),
    ],
}
AUTHORS = {}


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
        out.setdefault((t, runs[t]), {})[a["n"]] = (a["para"], strip_heads("", strip_pagemark(a["pre"])) if a["pre"] else a["pre"])
    return out


def strip_heads(name, line):
    return line.replace("PDG", "") if "PDG" in line else line


def read_stage(name):
    secs, cur = [], None
    anchors, seen = load_anchors(name), {}
    explicit = (STAGE / f"{name}.quote").exists()      # 暂存文件里的 引： 行是按版面缩进标出的
    for line in (STAGE / f"{name}.txt").read_text(encoding="utf8").split("\n"):
        line0 = line
        line = strip_heads(name, strip_pagemark(line))
        if not line.strip() and line0.strip().startswith(("原：", "引：", "诗：")) and len(line0.strip()) > 2:
            line = "原："      # 页眉整行删掉；留个空行占位，_finish 再去掉（注释锚点的段序号按暂存文件的行数算）
        if True:
            line = line.replace("〈", "《").replace("〉", "》")      # 站点把〈…〉当编者夹注（小字灰体）；OCR 书里的〈〉是书名号/引号，统一成《》
        if line.startswith("# "):
            t = line[2:].strip()
            k = seen[t] = seen.get(t, -1) + 1
            cur = {"title": t, "lines": [], "anchors": anchors.get((t, k)), "explicit": explicit, "join": name in JOIN, "fiction": name in FICTION, "name": name}
            secs.append(cur)
        elif line.strip() and (line.strip() not in ("原：", "引：", "诗：") or line == "原：") and not re.fullmatch(r"原：[*＊\s]+", line.strip()) and cur is not None:
            cur["lines"].append(line)
    return secs


FICTION = {"安娜·卡列尼娜（上）","安娜·卡列尼娜（下）","儿子与情人","十二把椅子","沉船","诱拐","青年近卫军","飘","苦难历程","血字的研究","恐怖谷","四签名","巴斯克维尔的猎犬","草原和群山的故事","一生","这里的黎明静悄悄","八十天环游地球","玛尔戈王后","都兰趣话","城与年","怎么办","好兵帅克历险记","贝姨","童年","在人间","我的大学","当代英雄","伊豆舞女","雪国","千鹤","古都","源氏物语","破戒","冰岛渔夫","菊子夫人","亚瑟王之死（上）","亚瑟王之死（下）","亚瑟王之死·前言","巨人传","希腊神话和传说","十日谈","一千零一夜","格林童话全集","彼得堡故事","狄康卡近乡夜话", "莫泊桑短篇小说选","契诃夫短篇小说选","欧·亨利短篇小说选","劳伦斯中短篇小说选","爱伦·坡短篇小说集","梅里美中短篇小说集","欧文短篇小说选","杰克·伦敦小说选","马克·吐温中短篇小说选","茨威格中短篇小说选","纪德小说选","特罗洛普中短篇小说精选","萨基短篇小说选","奥康纳短篇小说选", "巴黎圣母院","欧也妮·葛朗台","死魂灵","大师和玛格丽特","战争与和平","静静的顿河","静静的顿河（1）","静静的顿河（2）","静静的顿河（3）","静静的顿河（4）", "了不起的盖茨比","夜色温柔","汤姆·索亚历险记","哈克贝利·费恩历险记","白鲸","汤姆叔叔的小屋","嘉莉妹妹","马丁·伊登","红色的英勇标志","小妇人", "傲慢与偏见", "爱玛", "艾凡赫", "吉姆爷", "米德尔马契", "巴赛特的最后纪事", "巴赛特的最后纪事（上）", "巴赛特的最后纪事（下）", "米德尔马契（下）", "德伯家的苔丝", "卡斯特桥市长", "金银岛", "化身博士", "鲁滨孙飘流记", "红与黑", "包法利夫人", "情感教育", "漂亮朋友", "基度山伯爵", "茶花女", "莫班小姐", "娜娜", "复活", "罪与罚", "被欺凌与被侮辱的", "奥勃洛莫夫", "前夜", "父与子", "罗亭", "贵族之家", "母亲", "钢铁是怎样炼成的", "伊凡·杰尼索维奇的一天"}      # 小说：以引号开头的缩进段是对白，不是引文
VERSE = {"叶甫盖尼·奥涅金", "普希金诗选", "泰戈尔诗选·故事诗", "泰戈尔诗选·吉檀迦利", "泰戈尔诗选·新月集", "泰戈尔诗选·园丁集", "莱蒙托夫诗选"}      # 诗集：整节的 原： 行（中位数 ≤22 字）改成 诗：，居中一行一句
JOIN = set()        # 版面没有段首缩进，OCR 逐行成段：行末不是句末标点的，并入下一行


def join_lines(c):
    out, mp, notes = [], {}, False
    for i, l in enumerate(c["lines"]):
        if l.startswith("小题：注释"):
            notes = True
        if out and not notes and out[-1].startswith("原：") and l.startswith("原：") and not re.search(r"[。！？”…’）」；：]$", out[-1]):
            out[-1] += l[2:]
        else:
            out.append(l)
        mp[i] = len(out) - 1
    if c.get("anchors"):
        c["anchors"] = {n: (mp.get(p, p), pre) for n, (p, pre) in c["anchors"].items()}
    c["lines"] = out


JUNK = {"@", "@O", "@6", "X", "※"}
_NORM = re.compile(r"[\s*＊①-⑳\[\]〔〕（）()。，、：:·.．\d]")


def drop_title_dup(c):
    """篇名/章名被识别成正文第一行（或几行碎片）：与标题重复的头一两行删掉"""
    L, tn = c["lines"], _NORM.sub("", c["title"])
    k = 0
    while k < min(2, len(L)) and L[k].startswith("原：") and 2 <= len(_NORM.sub("", L[k][2:])) and _NORM.sub("", L[k][2:]) in tn and len(L[k]) - 2 <= len(c["title"]) + 8:
        k += 1
    if k:
        c["lines"] = L[k:]
        if c.get("anchors"):
            c["anchors"] = {n: (max(p - k, 0), pre) for n, (p, pre) in c["anchors"].items()}

SCENE = re.compile(r"^原：((?:内景|外景)[^。！？]{0,60})$")
_DG = {c: i for i, c in enumerate("零一二三四五六七八九")}


def cnval(t):
    """汉字数字（含“第N章”）→ 整数；认不出返回 None"""
    t = re.sub(r"^第|章$", "", t)
    if not t or any(ch not in "零一二三四五六七八九十" for ch in t):
        return None
    if "十" not in t:
        return _DG[t[0]] if len(t) == 1 else None
    a, _, b = t.partition("十")
    return (_DG[a] if a else 1) * 10 + (_DG[b] if b else 0) if len(a) <= 1 and len(b) <= 1 else None


def lis_drop(lines):
    """各节里的 小题：N 序号：留下最长的递增序列，其余是版面里误认的（页码、插图号）"""
    idx = [(i, cnval(l[3:])) for i, l in enumerate(lines) if l.startswith("小题：") and l != "小题：注释"]
    idx = [(i, v) for i, v in idx if v is not None]
    if not idx:
        return set()
    best, prev = [1] * len(idx), [-1] * len(idx)
    for j in range(len(idx)):
        for i in range(j):
            if idx[i][1] < idx[j][1] and best[i] + 1 > best[j]:
                best[j], prev[j] = best[i] + 1, i
    j = max(range(len(idx)), key=lambda k: best[k])
    keep = set()
    while j >= 0:
        keep.add(idx[j][0])
        j = prev[j]
    return {i for i, _ in idx if i not in keep}


def _finish(secs):
    for c in secs:
        if c["title"] in ("一", "二") and c["name"] in FIRSTNAME and not c["title"].startswith("第"):
            c["lines"] = (["小题：一"] if c["title"] == "一" else []) + c["lines"]
            if c.get("anchors") and c["title"] == "一":
                c["anchors"] = {n: (p + 1, pre) for n, (p, pre) in c["anchors"].items()}
            c["title"] = FIRSTNAME[c["name"]]
        L, out, mp = c["lines"], [], {}
        bad = lis_drop(L)
        for i, l in enumerate(L):
            mp[i] = len(out)
            if i in bad or re.fullmatch(r"原：[：:，。、\s]*", l) or l[2:] in JUNK or re.fullmatch(r"[原引]：[A-Za-z0-9 .．,，·]{2,16}|[原引]：.{0,6}译[.A-Za-z .]{0,6}", l):
                continue                                    # OCR 杂字、误认的章序号
            if l == "原：”" and out and out[-1][:2] in ("原", "引"):
                out[-1] += "”"
                continue
            out.append(l)
        if c.get("anchors"):
            c["anchors"] = {n: (mp.get(p, p), pre) for n, (p, pre) in c["anchors"].items()}
        if c["name"] in ("童年", "在人间", "我的大学") and out and not out[0].startswith("小题："):
            out.insert(0, "小题：前言")      # 第一章之前的题词、序文
            if c.get("anchors"):
                c["anchors"] = {n: (p + 1, pre) for n, (p, pre) in c["anchors"].items()}
        first = next((l for l in out if l.startswith("小题：")), None)
        if first == "小题：二" and out and not out[0].startswith("小题："):
            out.insert(0, "小题：一")      # 章首的“一”常被版式吞掉
            if c.get("anchors"):
                c["anchors"] = {n: (p + 1, pre) for n, (p, pre) in c["anchors"].items()}
        c["lines"] = out
    for c in secs:
        if c.get("join"):
            join_lines(c)
    return secs


HEADFUSED = set()      # 页眉（篇名）被粘进正文行中间、需要去掉的篇


def finish(secs):
    vol = INITVOL.get(secs[0]["name"], "") if secs else ""
    for c in secs:      # 部/卷节之后的章题加前缀；“第一章小城”→“第一章 小城”
        m2 = re.match(r"^(第[一二三四五六七八]\s*[部卷])\s+第.{1,6}章", c["title"])
        if m2:
            vol = m2.group(1) + " "
            continue
        m = re.match(r"^(第[一二三四五六七八]\s*[部卷]|上卷|下卷)", c["title"])
        if m and "章" not in c["title"] and c["name"] in VOLNAMES:
            vol = m.group(1) + " "
        elif vol and c["title"].startswith("第") and "章" in c["title"]:
            c["title"] = vol + c["title"]
        c["title"] = re.sub(r"(第[一二三四五六七八九十百零〇]{1,6}章)(?=[^\s…·.])", r"\1 ", c["title"])
        c["title"] = re.sub(r"[\s…·.]+\d*$", "", c["title"]) if "章" in c["title"] else c["title"]
    secs = _finish(secs)
    if len(secs) > 1 and secs[0]["title"].replace(" ", "") == secs[1]["title"].replace(" ", "") and len(secs[0]["lines"]) <= 3:
        secs = secs[1:]
    for c in secs:      # 章题（或部名）被排成两行：第一段是半截标题的，并回标题
        L = c["lines"]
        if (re.match(r"^(?:第[一二三四五六七八]\s*[部卷]\s*)?第[一二三四五六七八九十百零〇]{1,4}[章期部]", c["title"]) and L and L[0].startswith(("原：", "引：") if c["name"] == "巨人传" else "原：") and 2 <= len(L[0]) - 2 <= (30 if c["name"] == "巨人传" else 14)
                and not re.search(r"[。！？“”；…—\d]" if c["name"] == "巨人传" else r"[，。！？“”：；、…—（(\d]", L[0][2:]) and (c["name"] == "巨人传" or not any(p == 0 for p, _ in (c.get("anchors") or {}).values())) and c["name"] not in ("鲁滨孙飘流记",)):
            c["title"] += ("" if re.search(r"[章期部]\s*\S", c["title"]) else " ") + L[0][2:]
            c["lines"] = L[1:]
            if c.get("anchors"):
                c["anchors"] = {n: (max(p - 1, 0), pre) for n, (p, pre) in c["anchors"].items()}
    for c in secs:
        c["title"] = re.sub(r"^\d{1,3}\s*(?=[^\d\s])", "", c["title"])
        c["title"] = re.sub(r"(第[一二三四五六七八九十]+卷)\1", r"\1", c["title"])
    secs = [c for i, c in enumerate(secs) if not (i and c["title"] == secs[i - 1]["title"] and len(secs[i - 1]["lines"]) <= 8)]
    for c in secs:
        if c["name"] in VERSE:
            Ls = sorted(len(l) - 2 for l in c["lines"] if l.startswith(("原：", "引：")) and not l.startswith("原：〔"))
            if Ls and Ls[len(Ls) // 2] <= 22:
                c["lines"] = ["诗：" + l[2:] if l.startswith(("原：", "引：")) and not l.startswith("原：〔") and len(l) - 2 <= 30 else l for l in c["lines"]]
    out2, carry = [], ""      # 浮士德：只有几个短行的部名/幕名并进下一场的标题
    for c in secs:
        L = [l[2:].replace(" ", "") for l in c["lines"]]
        if c["name"] == "浮士德" and c["title"] != "献词" and len(L) <= 3 and all(len(x) <= 10 for x in L) and (c["title"].startswith("悲剧第") or not L):
            carry += c["title"] + " " + "".join(x + " " for x in L if x not in c["title"])
            continue
        if carry:
            c["title"] = carry + c["title"]
            carry = ""
        out2.append(c)
    secs = out2
    for c in secs:
        c["title"] = c["title"].replace("夜开阔的原野", "夜 开阔的原野")
        if c["name"] == "玛尔戈王后":
            c["title"] = re.sub(r"^(第[一二三四五六七八九十]+章) [一二三四五六七八九十〇]{1,2}(?=[^\s一二三四五六七八九十〇])", r"\1 ", c["title"])
        if c["name"] == "源氏物语":
            c["title"] = re.sub(r"(第[一二三四五六七八九十]+回)", r"\1 ", re.sub(r"[\s\d]+", "", c["title"])).strip()
        c["lines"] = [("小题：第" + re.sub(r"\s+", "", l[3:-1]) + "回" if re.fullmatch(r"小题：第[ 一二三四五六七八九十]+回", l) else l) for l in c["lines"]]
    secs = [c for c in secs if c["lines"] or c["name"] not in ("格林童话全集", "伊索寓言", "克雷洛夫寓言全集", "希腊神话和传说", "一千零一夜")]
    secs = [c for c in secs if c["lines"] or c["title"] not in ("前言",) and not re.match(r"^(?:第[一二三四五六七八]\s*[部卷](?!分)|上卷|下卷)", c["title"])] or secs
    for c in secs:
        c["title"] = re.sub(r"(第[一二三四五六七八九十百零〇]{1,6}章)(?=[^\s…·.])", r"\1 ", c["title"])
        c["title"] = re.sub(r"[\ue000\ue001①-⑳*＊]\d*", "", c["title"]).strip()      # 题里的脚注标记
        c["title"] = re.sub(r"^(\d{1,3})\s*[.．]\s*", r"\1. ", c["title"])
        drop_title_dup(c)
        if c["fiction"]:      # 小说里以引号开头的缩进段是对白（版面上缩进更深），不是引文
            c["lines"] = [("原：" + l[2:]) if l.startswith("引：“") or l.startswith("引：「") else l for l in c["lines"]]
        c["lines"], c["anchors"] = fix_lone_chars(c["lines"], c.get("anchors"))
        if c["title"] in HEADFUSED:
            c["lines"], c["anchors"] = strip_title_heads(c["lines"], c.get("anchors"), c["title"])
        c["lines"] = verse_groups(c["lines"])      # 缩进的连续短行是诗、歌谣：诗：居中，不合并
        c["lines"], c["anchors"] = merge_wrapped(c["lines"], c.get("anchors"), c.get("explicit", False), False)
        c["lines"], c["anchors"] = join_full(c["lines"], c.get("anchors"))
        c["lines"], c["anchors"] = join_open(c["lines"], c.get("anchors"))
        c["lines"] = demote_short_quotes(c["lines"])
    return secs


def paragraphs(lines):
    """src 行 → chapters.json 的段落（原/诗/小题 去掉前缀）。"""
    return [re.sub(r"^(原|诗|引|小题)：", "", l) for l in lines]


def build(slug, groups):
    pages = []
    for group, names in groups:
        for name, ptitle in names:
            if name in MULTI:
                pages.append((ptitle, group, [c for n in MULTI[name] for c in finish(read_stage(n))]))
            elif (STAGE / f"{name}.txt").exists():
                if ptitle == SPLIT:
                    pages += [(sec["title"], group, finish([sec])) for sec in read_stage(name)]
                else:
                    pages.append((ptitle or name, group, finish(read_stage(name))))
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
        text = text.replace("\u200b", "")   # 代理为规避匹配插入的零宽空格
        (out / ps / "01.txt").write_text(text, encoding="utf8")
        chapters.append({"slug": ps, "title": title, "head": "", "url": "", "revision": "", "heads": [],
                         "sections": [{"title": s["title"], "level": 3, "path": [], "author": "",
                                       "paragraphs": paragraphs(s["lines"])} for s in secs]})
        page_list.append([ps, title, group] + ([AUTHORS[title]] if title in AUTHORS else []))
    src = ROOT / "sources" / slug
    src.mkdir(parents=True, exist_ok=True)
    # GitHub 单文件上限 100MB：太大时按页拆成 chapters.01.json、chapters.02.json…（build.py 读时合并）
    for old in list(src.glob("chapters.json")) + list(src.glob("chapters.[0-9]*.json")):
        old.unlink()
    blob = json.dumps(chapters, ensure_ascii=False, indent=1) + "\n"
    if len(blob.encode("utf8")) < 60_000_000:
        (src / "chapters.json").write_text(blob, encoding="utf8")
    else:
        part, size, k = [], 0, 1
        for c in chapters + [None]:
            if c is None or (part and size + len(json.dumps(c, ensure_ascii=False).encode("utf8")) > 30_000_000):
                (src / f"chapters.{k:02d}.json").write_text(
                    json.dumps(part, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
                part, size, k = [], 0, k + 1
            if c is not None:
                part.append(c)
                size += len(json.dumps(c, ensure_ascii=False).encode("utf8"))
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
