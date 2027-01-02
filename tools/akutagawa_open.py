import json,glob,statistics as st,sys
R="/Users/tchen/Documents/Python/OCR/cluster/芥川龙之介（Ryūnosuke Akutagawa）/"
def openers(v,a=1,b=10**6):
    d=f"{R}芥川龙之介全集（第{v}卷）"
    n=len(glob.glob(d+"/json/p*.json")); out=[]
    for p in range(max(a,1),min(b,n)+1):
        try: j=json.load(open(f"{d}/json/p{p:04d}.json"))
        except Exception: continue
        bx=sorted(zip(j["boxes"],j["texts"]),key=lambda x:x[0][1])
        bx=[(x,t) for x,t in bx if x[1]>250]
        if not bx or bx[0][0][1]<520: continue
        med=st.median([x[3]-x[1] for x,_ in bx])
        top=[(x,t.strip()) for x,t in bx if x[3]-x[1]>=1.2*med and x[1]<bx[0][0][1]+250]
        out.append((p,"/".join(t for _,t in top)))
    return out
if __name__=="__main__":
    v=int(sys.argv[1]); a=int(sys.argv[2]); b=int(sys.argv[3])
    print(" ".join(f"{p}:{t or '?'}" for p,t in openers(v,a,b)))
