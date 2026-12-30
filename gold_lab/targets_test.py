"""يقيس كم مرة وصل السعر أهداف الشارت قبل الستوب لكل إشارات 2017 وبعدها، ويكتب gold_radar/targets.json."""
import json,os,sys
HERE=os.path.dirname(os.path.abspath(__file__)); R_=os.path.join(HERE,'../gold_radar'); sys.path.insert(0,R_)
import numpy as np,pandas as pd,setups as S,targets as G
from multiprocessing import Pool
from scipy.optimize import minimize
m=pd.read_csv(os.path.join(HERE,'../evolution/data/XAUUSD_5m_dukascopy.csv.gz'),index_col=0,parse_dates=True); m=m[m.index>='2015-01']
a={"open":"first","high":"max","low":"min","close":"last"}
b=m.resample('1h').agg(a|{"volume":"sum"}).dropna(); b.index+=pd.Timedelta('1h'); q=m.resample('15min').agg(a).dropna(); q.index+=pd.Timedelta('15min')
x,_=S.frame(b); y=S.frame15(q,b); B=G.build(b,q)
T=m.index.as_unit('s').asi8; O,H,L,C=(m[k].to_numpy() for k in('open','high','low','close'))
def go(a):
    kind,hold,items=a; out=[]
    for ts,k,d,r,part in items:
        j=np.searchsorted(T,ts+60)
        if j>=len(T)-2 or T[j]-ts>7200: continue
        e=min(j+hold*12,len(T)-1); px=O[j]
        fav=(H[j:e]-px)*d if d>0 else px-L[j:e]; adv=px-L[j:e] if d>0 else H[j:e]-px
        s=np.nonzero(adv>=r)[0]; st=len(s)>0; s=s[0] if st else len(adv)
        mf=fav[:s].max()/r if s else 0.; en=-1. if st else (C[e]-px)*d/r
        tg=G.pick(B,ts,px,d,r,2,G.CT) if kind[0]=='c' else G.pick(B,ts,px,d,r)
        out.append((ts,kind,k,d,r/px,mf,en,[t['x'] for t in tg]))
    return out
J=[]
for kind,X,sg,K,hold in (('c_quick',y,S.against(y,free=True),S.QUICK,S.QUICK_HOLD),('c_main',x,S.against(x,free=True,**S.LOOSE),S.COUNTER,S.HOLD),('c_zone',y,S.against(y,S.zone_signals),S.ZONES,S.QUICK_HOLD),
    ('quick',y,S.signals(y),S.QUICK,S.QUICK_HOLD),('main',x,S.signals(x,**S.LOOSE),S.SETUPS,S.HOLD),('zone',y,S.zone_signals(y),S.ZONES,S.QUICK_HOLD)):
    at=X.atr4.to_numpy(); t=X.index.as_unit('s').asi8
    for k in [c for c in sg if c in K]:
        v=sg[k].to_numpy(); i=np.nonzero(v)[0]; i=i[(t[i]>=1483228800)&(at[i]>0)]
        J+=[(kind,hold,[(t[z],k,int(v[z]),at[z]*K[k][1],None) for z in i[n::4]]) for n in range(4)]
if __name__=='__main__':
    with Pool(4) as p: R=sum(p.map(go,J,chunksize=1),[])
    A=pd.DataFrame([(t,k+('+' if d>0 else '-'),x,mf>=x) for t,k,_,d,_,mf,_,tg in R for x in tg],columns=['t','g','x','hit'])
    def fit(z):
        X,Y=np.log(z.x.to_numpy()),z.hit.to_numpy(float)
        return minimize(lambda p:np.logaddexp(0,-(p[0]+p[1]*X)*(2*Y-1)).mean(),[0,-1.5]).x
    cut=pd.Timestamp('2023',tz='UTC').timestamp(); print('النسبة المتوقعة من قبل 2023، والحقيقية بعدها:')
    for g,z in A.groupby('g'):
        a,b=fit(z[z.t<cut]),z[z.t>=cut]; q=100/(1+np.exp(-(a[0]+a[1]*np.log(b.x)))); print(g,len(b),f'{q.mean():.0f}% مقابل {100*b.hit.mean():.0f}%')
    # عكس الاتجاه: الخروج كله بالهدف الأول القريب (أو نص الستوب إذا ماكو مستوى)، ويه كلفة السبريد
    Z=pd.DataFrame([(d,rp,mf,en,tg[0] if tg else .5) for _,k,_,d,rp,mf,en,tg in R if k[0]=='c'],columns=['d','rp','mf','en','x'])
    Z['win']=Z.mf>=Z.x; Z['R']=np.where(Z.win,Z.x,Z.en)-.00012/Z.rp
    counter={k:{'n':len(z),'win':round(100*z.win.mean()),'avgR':round(z.R.mean(),3),'x':round(z.x.median(),2)} for k,z in (('buy',Z[Z.d>0]),('sell',Z[Z.d<0]))}; print(counter)
    json.dump({'from':'2017','counter':counter,'curve':{g:fit(z).round(3).tolist() for g,z in A.groupby('g')}},open(os.path.join(R_,'targets.json'),'w'))
