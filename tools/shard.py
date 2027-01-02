#!/usr/bin/env python3
"""把 build.py 生成的整站按 shards.json 拆成“主站 + 若干分区站”，各自发布到一个仓库的 GitHub Pages。

    python3 tools/shard.py assign          给还没分区的书分配分区，写回 shards.json
    python3 tools/shard.py main <输出目录>   主站：首页、总目录、assets、旧网址跳转页
    python3 tools/shard.py <n> <输出目录>    第 n 个分区：分给它的书 + assets

各站同在 https://<用户>.github.io/ 下，跨站链接改写成以 / 开头的路径；本机直接打开 build.py 的输出不受影响。
已分配的书永远不挪（网址稳定），新书放进最后一个分区，放不下就开下一个。
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / "books"
MAP = ROOT / "shards.json"
MAIN_REPO = "Modern-Chinese"
SHARD_REPO = "Modern-Chinese-books-{}"
LIMIT = 850_000_000          # 每个分区的目标上限（GitHub Pages 上限 1 GB，留余量）
STAY = {"zongmulu"}          # 留在主站的目录


def book_dirs():
    return sorted(d.name for d in BOOKS.iterdir() if d.is_dir() and d.name not in STAY)


def size(slug):
    return sum(f.stat().st_size for f in (BOOKS / slug).rglob("*") if f.is_file())


def assign(save=True):
    """返回 {slug: 分区号}；只给新书分配，结果只取决于 shards.json 与生成内容。"""
    mapping = json.loads(MAP.read_text(encoding="utf8")) if MAP.exists() else {}
    slugs = book_dirs()
    new = [s for s in slugs if s not in mapping]
    if new:
        used = {}
        for s in slugs:
            if s in mapping:
                used[mapping[s]] = used.get(mapping[s], 0) + size(s)
        n = max(used, default=1)
        for s in new:
            b = size(s)
            if used.get(n, 0) and used[n] + b > LIMIT:
                n += 1
            mapping[s] = n
            used[n] = used.get(n, 0) + b
        if save:
            MAP.write_text(json.dumps(mapping, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf8")
    return mapping


def url(mapping, slug):
    repo = SHARD_REPO.format(mapping[slug]) if slug in mapping else MAIN_REPO
    return f"/{repo}/books/{slug}/"


ATTR = re.compile(r'((?:href|src)=")((?:\.\./)*)([^"]*)')


def rewrite(html, mapping, here, depth):
    """here=本页所在站（"main" 或分区号），depth=本页在站内的目录层数（首页 0，books/<slug>/ 为 2）。"""
    def site(slug):
        return "main" if slug in STAY else mapping.get(slug)

    def sub(m):
        attr, ups, rest = m.groups()
        level = depth - ups.count("../")
        if depth == 2 and level == 1:                     # ../<slug>/…
            parts = rest.split("/", 1)
        elif level == 0 and rest.startswith("books/"):    # books/<slug>/…
            parts = rest[6:].split("/", 1)
        elif depth == 2 and level == 0 and here != "main" and rest.startswith("index.html"):
            return f"{attr}/{MAIN_REPO}/{rest}"
        else:
            return m.group(0)
        if len(parts) != 2 or site(parts[0]) in (None, here):
            return m.group(0)
        if parts[0] in STAY:
            return f"{attr}/{MAIN_REPO}/books/{parts[0]}/{parts[1]}"
        return f"{attr}{url(mapping, parts[0])}{parts[1]}"
    return ATTR.sub(sub, html)


def copy(src, dst, mapping, here, depth):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix == ".html":
        dst.write_text(rewrite(src.read_text(encoding="utf8"), mapping, here, depth), encoding="utf8")
    else:
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)


def copy_book(slug, out, mapping, here):
    for f in (BOOKS / slug).rglob("*"):
        if f.is_file() and f.name != ".DS_Store":
            copy(f, out / "books" / slug / f.relative_to(BOOKS / slug), mapping, here, 2)


NOT_FOUND = """<!doctype html><meta charset="utf-8"><title>页面不存在</title>
<p id="m">页面不存在。<a href="/Modern-Chinese/index.html">回到现代文库</a></p>
<script>
var map = %s;
var m = location.pathname.match(/^\\/Modern-Chinese\\/books\\/([^\\/]+)\\/(.*)$/);
if (m && map[m[1]]) location.replace("/%s" + map[m[1]] + "/books/" + m[1] + "/" + m[2] + location.search + location.hash);
</script>
"""


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    what = sys.argv[1]
    mapping = assign()
    if what == "assign":
        return
    here = what if what == "main" else int(what)
    out = Path(sys.argv[2])
    if out.exists():
        sys.exit(f"{out} 已存在，请换一个空目录")
    out.mkdir(parents=True)
    shutil.copytree(ROOT / "assets", out / "assets")
    (out / ".nojekyll").touch()
    if here == "main":
        copy(ROOT / "index.html", out / "index.html", mapping, here, 0)
        for slug in STAY:
            copy_book(slug, out, mapping, here)
        prefix = SHARD_REPO.format("")
        (out / "404.html").write_text(NOT_FOUND % (json.dumps(mapping, separators=(",", ":")), prefix), encoding="utf8")
    else:
        (out / "index.html").write_text(
            f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=/{MAIN_REPO}/">', encoding="utf8")
        for slug in book_dirs():
            if mapping[slug] == here:
                copy_book(slug, out, mapping, here)


if __name__ == "__main__":
    main()
