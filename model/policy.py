"""Choose the planner's rules on Oct-Dec 2024 plans only."""
from paths import DATA as D
import numpy as np,pandas as pd,itertools,sys
from spendright.topics import TOPICS
PRICE=lambda f:np.select([f<1e4,f<5e4,f<2.5e5,f<1e6],[5e3,12e3,4e4,12e4],3e5); BRIEF=['skincare','makeup','student','lifestyle']
def pool(Z,split,fit=False,fitshare=None):
    Z=Z[(Z.split==split)&(Z.en>.5)&Z.lf.notna()&(Z.posts28>=3)]; y=np.where(Z.ly>=0,np.expm1(Z.ly.clip(lower=0)),0); w=Z.assign(y=y).pivot_table(index=['t','a'],columns='rank',values='y',aggfunc='sum').fillna(0)
    s=Z.groupby(['t','a'])[['mean','mid','low','avg','med','lf']].mean(); s[['v1','v2','v3']]=w[[1,2,3]]; s['fc']=np.expm1(s.lf).round(); s['price']=PRICE(s.fc.values); s=s.reset_index()
    if fit: s=s.merge(fitshare,on=['t','a']); s=s[s.fit>=.15]
    return [g.reset_index(drop=True) for _,g in s.groupby('t')]
def run(g,o,cap=.35,maxn=2,floor=0,follow=False,B0=1e6):
    V=g[['v1','v2','v3']].values;fc=g.fc.values;pr=g.price.values;r=fc if follow else np.asarray(o)/pr;B=B0;q={};mega=0
    for _ in range(3 if follow else 1):
        for i in np.argsort(-r,kind='stable'):
            if B<5e3 or (not follow and r[i]<floor): break
            n=q.get(i,0);big=fc[i]>=1e6
            for _ in range(1 if follow else maxn):
                if n>=3 or (n+1)*pr[i]>cap*B0 or pr[i]>B or (big and n==0 and mega>=2): break
                mega+=big and n==0;n+=1;B-=pr[i];q[i]=n
    return sum(V[i,:n].sum() for i,n in q.items()),len(q),B0-B
def fitshares():
    """Share of each creator's posts in the previous 60 days on the sunscreen brief's topics, at each plan date."""
    import pickle
    p=pickle.load(open('cache.pkl','rb'))[0]; B=p[['t_'+t for t in BRIEF]].max(axis=1); o=[]
    for t in np.arange(65,255,7):
        m=(p.d<t)&(p.d>=t-60); s=B[m].groupby(p.a[m]).mean(); o.append(pd.DataFrame({'t':t,'a':s.index,'fit':s.values}))
    X=pd.concat(o); X.to_parquet('fit.parquet'); return X
if __name__=='__main__':
    Z=pd.read_parquet('plan_scored.parquet'); fs=fitshares(); P={'all':pool(Z,'tune'),'fit':pool(Z,'tune',True,fs)}; print({k:[len(g) for g in v] for k,v in P.items()}); R=[]
    S={'model':lambda g:g['mean'],'average':lambda g:g.avg,'median':lambda g:g.med,'typical':lambda g:g.mid,'model+avg':lambda g:np.sqrt(g['mean']*g.avg)}
    for s,cap,n in itertools.product(S,[.35,.2,.1],[1,2,3]):
        x=[s,cap,n]
        for k in P: v=[run(g,S[s](g),cap,n) for g in P[k]]; x+=[np.exp(np.mean(np.log([z[0]+1 for z in v])))/1e6,sum(z[0] for z in v)/1e6,np.mean([z[1] for z in v])]
        R.append(x)
    R=pd.DataFrame(R,columns='score cap maxn all_geo all_tot all_n fit_geo fit_tot fit_n'.split()); R['joint']=np.sqrt(R.all_geo*R.fit_geo); print(R.sort_values('joint',ascending=False).head(12).round(2).to_string()); print(R.sort_values('joint',ascending=False).groupby('score').head(1).round(2).to_string())
    print('followed',{k:[round(run(g,None,follow=True)[0]/1e6,1) for g in P[k]] for k in P})
    for fl in(0,.25,.5,1,1.5): print('floor',fl,{k:[round(float(np.mean([run(g,g['mean'],.2,2,fl)[j] for g in P[k]]))/d,2) for j,d in((0,1e6),(1,1),(2,1e5))] for k in P})
