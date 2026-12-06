import re,json,sys
D="/Users/tchen/Documents/Python/OCR/cluster/20世纪中文小说100强/47、台湾人三部曲（第1部，沉沦）/full.txt"
t=open(D,encoding='utf8').read()
parts=re.split(r'^\[p(\d{4})\]\n',t,flags=re.M)
pages={int(parts[i]):parts[i+1] for i in range(1,len(parts),2)}
TOK=re.compile(r'(?:[A-Za-z]\s*)?(?:[•●]\s*\d{1,3}\s*[•●。]?|\d{1,3}\s*[•●])(?:\s*[A-Za-z](?=[“‘（一-鿿]))?')
TERM=set('。！？…”’）」』：；.?!:—')
lines=[] # (text, startsPage, hadLeadTok, hadTrailTok, pageno)
for pn in range(4,401):
    first=True
    for raw in pages.get(pn,'').split('\n'):
        raw=raw.rstrip()
        if not raw.strip(): continue
        raw=re.sub(r'^。(?=\d{1,3}\s*[•●])','',raw)
        lead=bool(re.match(TOK,raw))
        trail=bool(re.search(TOK.pattern+r'\s*$',raw))
        s=TOK.sub('',raw).strip()
        if not s: continue
        lines.append([s,first,lead,trail,pn]); first=False
# join
out=[]
for s,first,lead,trail,pn in lines:
    if out:
        p=out[-1]
        if p['text'][-1] not in TERM and (first or lead or p['trail']):
            p['text']+=s; p['trail']=trail; continue
    out.append({'text':s,'trail':trail,'pn':pn})
import pickle
pickle.dump(out,open('lines.pkl','wb'))
print(len(out))
for o in out:
    if re.search(r'[•●]|[A-Za-z]',o['text']) and not o['text'].startswith('('): print(o['pn'],o['text'][:80])
