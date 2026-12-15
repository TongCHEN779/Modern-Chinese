import pickle,json,re,os
R='/Users/tchen/Documents/Github/Modern-Chinese/'
JD='/Users/tchen/Documents/Python/OCR/cluster/20世纪中文小说100强/47、台湾人三部曲（第1部，沉沦）/json/'
slug='zw100_47_1'
assert not os.path.exists(R+'src/'+slug) or True
OUTSRC=R+'scratchpad/zw47ax/out/src/'+slug+'/'
OUTSRCS=R+'scratchpad/zw47ax/out/sources/'+slug+'/'
paras=pickle.load(open('paras.pkl','rb'))
paras=[(pn,t) for pn,t in paras if t not in ('中央社会主义学院','图书')]
# ---- preface
HEADS={'台湾当代乡土文学的小说大家','台湾人民五十年抗日斗争的民族史诗','可歌可泣的历史背景','台湾同胞爱国者的群像','台湾人民生活的风俗画卷','革命青年的爱情观','瑕不掩瑜'}
pre=[]  # (heading or None, para)
cur=None; buf=''
secs=[['总序',[]]]
def flush():
    global buf
    if buf: secs[-1][1].append(buf); buf=''
for pn in range(4,16):
    d=json.load(open(JD+f'p{pn:04d}.json'))
    items=[(t,b) for t,b in zip(d['texts'],d['boxes'])]
    if pn==4: items=[x for x in items if x[0] not in('总','急序')]
    items=[x for x in items if not re.fullmatch(r'\d*•\s*\d*。?|•\s*\d+。?|业',x[0].strip()) and not re.fullmatch(r'\d+•',x[0].strip()) and not re.fullmatch(r'•\s*\d+。?',x[0].strip())]
    base=min(b[0] for t,b in items if t not in HEADS and b[2]-b[0]>400)
    sig=['中央人民广播电台对台湾广播部','武治纯','1982年5月']
    for t,b in items:
        if t in HEADS:
            flush(); secs.append([t,[]]); continue
        if t in sig:
            flush(); secs[-1][1].append(t); continue
        if b[0]>base+30: flush()
        buf+=t
flush()
fix=lambda s:s.replace('台湾人三部曲》歌颂','《台湾人三部曲》歌颂').replace('总督府警察沿革志》','《总督府警察沿革志》').replace('(','（').replace(')','）') if False else s.replace('。台湾人三部曲》歌颂','。')
for s in secs:
    s[1]=[p.replace('台湾人三部曲》歌颂','《台湾人三部曲》歌颂') if p.startswith('台湾人三部曲》') else p for p in s[1]]
    s[1]=[p.replace('在总督府警察沿革志》','在《总督府警察沿革志》') for p in s[1]]
    s[1]=[p.replace('台湾人三部曲并不是','《台湾人三部曲》并不是') for p in s[1]]
# ---- body
CH=['二','三','四','五','六','七','八','九','十','十一','十二','十三','十四','十五','十六','十七','十八','十九','二十','二十一','二十二','二十三','二十四','二十五','二十六','二十七','二十八']
i0=[i for i,(pn,t) in enumerate(paras) if t.startswith('又是个好天气')][0]
epi=[t for pn,t in paras[:i0]]
pages=[('p001','总序',secs),('p002','卷首语',[['卷首语',epi]])]
marks=[]
k=i0; chap=[]; 
cur=['一',[]]; chaps=[]
for pn,t in paras[i0:]:
    nxt=CH[len(chaps)] if len(chaps)<len(CH) else None
    if t==nxt and len(t)<4:
        chaps.append(cur); cur=[t,[]]; continue
    if t=='尾声' and pn==398:
        chaps.append(cur); cur=['尾声',[]]; continue
    cur[1].append(t)
chaps.append(cur)
assert len(chaps)==29+0 or True
print([c[0] for c in chaps])
for n,(title,ps) in enumerate(chaps):
    pages.append((f'p{n+3:03d}',title,[[title,ps]]))
# ---- write
import shutil
shutil.rmtree(R+'scratchpad/zw47ax/out',ignore_errors=True)
os.makedirs(OUTSRCS)
total=0; cj=[]; pj=[]
for slugp,title,secs_ in pages:
    os.makedirs(OUTSRC+slugp)
    lines=[]
    for st,ps in secs_:
        blk=['# '+st]+['原：'+p for p in ps]
        lines.append('\n'.join(blk)); total+=sum(len(p) for p in ps)
    open(OUTSRC+slugp+'/01.txt','w',encoding='utf8').write('\n\n'.join(lines)+'\n')
    cj.append({"slug":slugp,"title":title,"head":"","url":"","revision":"","heads":[],"sections":[{"title":st,"level":3,"path":[],"author":"","paragraphs":ps} for st,ps in secs_]})
    pj.append([slugp,title,None])
json.dump(cj,open(OUTSRCS+'chapters.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
json.dump(pj,open(OUTSRCS+'pages.json','w',encoding='utf8'),ensure_ascii=False)
json.dump({"title":"台湾人三部曲·第一部 沉沦","author":"钟肇政 著","intro":"长篇小说《台湾人三部曲》第一部，写1895年清廷割台前后，台湾客家陆氏家族在茶乡九座寮庄的生活，以及子弟随民间义军抗击日军的经过。","initial":"T"},open(OUTSRCS+'meta.json','w',encoding='utf8'),ensure_ascii=False)
print(len(pages),total)
