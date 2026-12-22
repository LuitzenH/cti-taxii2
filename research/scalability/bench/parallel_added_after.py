import sys,json,time,requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
B="http://127.0.0.1:5111/api/collections/b/objects/"; F="%Y-%m-%dT%H:%M:%S.%fZ"
t0=datetime(2026,6,1,tzinfo=timezone.utc)-timedelta(milliseconds=1); N=100000; W=8
def rng(lo,hi):
    s=requests.Session();s.trust_env=False;got=set();n=0;p={"added_after":lo.strftime(F),"limit":1000}
    while 1:
        time.sleep(.05); r=s.get(B,params=p);n+=1;e=r.json();o=e.get("objects",[])
        got|={(x["id"],x["modified"]) for x in o}
        if not e["more"] or r.headers["X-TAXII-Date-Added-Last"]>=hi.strftime(F): return got,n
        p={"added_after":r.headers["X-TAXII-Date-Added-Last"],"limit":1000}
for w in (1,W):
    b=[t0+timedelta(milliseconds=N/w*i) for i in range(w)]+[t0+timedelta(days=9)]
    t=time.time()
    with ThreadPoolExecutor(w) as x: r=list(x.map(rng,b[:-1],b[1:]))
    u=set().union(*[g for g,_ in r]); print(w,"workers unique",len(u),"requests",sum(n for _,n in r),"s %.1f"%(time.time()-t))
