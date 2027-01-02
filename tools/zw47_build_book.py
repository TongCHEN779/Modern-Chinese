import pickle,re,json,os
J='/Users/tchen/Documents/Python/OCR/cluster/20世纪中文小说100强/47、台湾人三部曲（第1部，沉沦）/json/'
out=pickle.load(open('lines.pkl','rb'))
TERM=set('。！？…”’）」』：；.?!:—')
# ---- noise cleaning
def clean(s):
    s=re.sub(r'^。?\d{1,4}(?=[“一-鿿])','',s)
    s=re.sub(r'(?<=[一-鿿])。\d{3}(?=[一-鿿])','',s)
    s=s.replace('是0新竹','是新竹').replace('眼看t着','眼看着').replace('验3','').replace('有1 ','有').replace('发Y','发')
    s=re.sub(r'^L(?=正在燃着)','',s); s=re.sub(r'有1$','有',s); s=re.sub(r'^: ','',s)
    return s
body=[o for o in out if o['pn']>=18]
rows=[]
for o in body:
    t=o['text']
    if t in ('s',) or re.fullmatch(r'\d{1,2}',t) or re.fullmatch(r'。\d+',t): continue
    rows.append({'t':clean(t),'pn':o['pn']})
# manual joins (join row i with next)
def idx(prefix,pn=None):
    r=[i for i,x in enumerate(rows) if x['t'].startswith(prefix) and (pn is None or x['pn']==pn)]
    assert len(r)==1,(prefix,r); return r[0]
joinset=set()
a=idx('这村镇虽然不大'); b=idx('被装成“茶栈”'); b2=idx('是要什么特别的设备'); b3=idx('的茶叶受潮')
joinset|=set(range(a,b3))
i=idx('昆、仑兄弟俩来到街路时'); joinset|={i,i+1}
i=idx('有一只焙茶的火炉') if False else None
for pre in ['惟','仁勇得了命令']: pass
joinset.add(idx('惟'))
# p346 and others: in-page join if previous lacks TERM
for k in range(len(rows)-1):
    if rows[k]['pn']==346 and rows[k]['pn']==rows[k+1]['pn'] and rows[k]['t'][-1] not in TERM: joinset.add(k)
for k,x in enumerate(rows):
    if x['pn']==182 and k+1<len(rows) and rows[k+1]['pn']==182 and x['t'][-1] not in TERM and len(x['t'])>20: joinset.add(k)
for pre in ['敌人炽烈的火力','阿嵩倒也没再问','验3']:
    pass
for pre,pn in [('仁勇他们赶到时',244),('阿嵩倒也没再问',314),('有一只焙茶',None),('没有本钱',None),('走在前头的是仁勇',390),('四下完全暗下来',343),('小孩早就喊饿了',343)]:
    pass
# explicit by content
def j(sub):
    r=[i for i,x in enumerate(rows) if sub in x['t'][-30:]]
    return r
for sub,pn in [('抵挡得了',314),('炮弹。' ,None)]:
    pass
for k in range(len(rows)-1):
    x=rows[k];y=rows[k+1]
    if x['pn']==314 and x['t'].endswith('抵挡得了') : joinset.add(k)
    if x['pn']==244 and x['t'].endswith('可怕') : joinset.add(k)
    if x['pn']==129 and x['t'].endswith('如果'): joinset.add(k)
    if x['pn']==174 and x['t'].endswith('焙茶的火炉'): joinset.add(k)
    if x['pn']==390 and x['t'].endswith('，有'): joinset.add(k)
    if x['pn']==392 and x['t'].endswith('中发'): joinset.add(k)
    if (x['pn']==244 and x['t'].endswith('打，')) or (x['pn']==343 and x['t'].endswith('较开')) or (x['pn']==366 and x['t'].endswith('告诉他')) or (x['pn']==369 and x['t'].endswith('也不')) or (x['pn']==314 and x['t'].endswith('胜仗的')): joinset.add(k)
    if x['pn']==296 and x['t'].endswith('眼看着'): pass
paras=[]
k=0
while k<len(rows):
    t=rows[k]['t'];pn0=rows[k]['pn']
    while k in joinset and k+1<len(rows):
        k+=1;t+=rows[k]['t']
    paras.append((pn0,t));k+=1
# check leftovers
for pn,t in paras:
    if re.search(r'[A-Za-z]',t) or t[-1] not in TERM and len(t)>40: print('CHK',pn,t[:20],'...',t[-25:])
pickle.dump(paras,open('paras.pkl','wb'))
print(len(paras))
