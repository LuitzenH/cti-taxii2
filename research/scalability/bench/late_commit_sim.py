"""Keyset paging with concurrent writers whose date_added is stamped at request start, visible at commit.
cursor (date_added,id) = tie-safe `next` as proposed. Compare with watermark: only serve rows older than oldest open txn."""
import random,heapq
def run(watermark,seed,writers=4,posts=400,batch=50,limit=100):
    r=random.Random(seed); ev=[];uid=0;t=0
    for w in range(writers):
        t=0
        for p in range(posts//writers):
            start=t+r.random()*.05; dur=r.choice([.02,.05,.3]); ev.append((start,start+dur,[(start,"%08x"%r.getrandbits(32)+str((w,p,i))) for i in range(batch)])); t=start+dur
    allrows={x for e in ev for x in e[2]}; end=max(e[1] for e in ev)
    got=set(); cur=(-1,""); now=0
    while now<end+1:
        wm=min([e[0] for e in ev if e[0]<=now<e[1]],default=now) if watermark else 1e9
        vis=sorted(x for e in ev if e[1]<=now for x in e[2] if x>cur and x[0]<wm)
        page=vis[:limit]
        if page: got.update(page); cur=page[-1]
        now+=.05
    return len(allrows),len(allrows-got)
for wm in (False,True):
    a=[run(wm,s) for s in range(5)]
    print("watermark" if wm else "tie-safe keyset only",a)
