"""短篇集：按目次里的篇名，在各页首行找篇首页。python3 tools/mingzhu_stories.py 册名 目次起页 目次止页 正文起页 正文止页"""
import re, sys
R = "/Users/tchen/Documents/Python/OCR/cluster/名著名译插图本/"


def pages(d):
    t = open(R + d + "/full.txt", encoding="utf8").read()
    return {int(m.group(1)): [l.strip() for l in m.group(2).split("\n") if l.strip()] for m in re.finditer(r"\[p(\d+)\]\n(.*?)(?=\n\[p|\Z)", t, re.S)}


def norm(s):
    return re.sub(r"[\s…·.．。,，、:：;；“”\"'‘’《》()（）\-—－\d]", "", s)


def toc_titles(p, a, b):
    out = []
    for k in range(a, b + 1):
        for l in p.get(k, []):
            if re.fullmatch(r"目\s*[次录]", l):
                continue
            for part in re.split(r"[\d]+|[…\.]{2,}", l):
                n = norm(part)
                part = part.lstrip('、 ')
                if 2 <= len(n) <= 24:
                    out.append((part.strip(" …·."), n))
    return out


def find(d, ta, tb, ba, bb):
    p = pages(d)
    titles = toc_titles(p, ta, tb)
    res, pos = [], ba
    for raw, n in titles:
        for k in range(pos, bb + 1):
            L = p.get(k, [])
            cand = [norm(x) for x in L[:4]]
            if any(c and (c == n or (len(c) >= 3 and (n.startswith(c) or c.startswith(n)) and abs(len(c) - len(n)) <= 6)) for c in cand):
                res.append((k, raw))
                pos = k + 1
                break
    return titles, res


if __name__ == "__main__":
    d, ta, tb, ba, bb = sys.argv[1], *map(int, sys.argv[2:6])
    titles, res = find(d, ta, tb, ba, bb)
    miss = [r for r, n in titles if r not in [x[1] for x in res]]
    print(len(titles), "目次项", len(res), "命中；未命中:", miss)
    print(",".join(f"{k}:{t}" for k, t in res))
