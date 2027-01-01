"""Plan totals are optimistic because the planner picks the highest predictions. Measure real / predicted for whole plans on Oct-Dec, check on Jan-Feb."""
from paths import DATA as D
import numpy as np,pandas as pd,pickle,json
from policy import pool,PRICE; from spendright.topics import TOPICS
Z=pd.read_parquet('plan_scored.parquet'); p=pickle.load(open('cache.pkl','rb'))[0]; d=p.d.values; TV=p[['t_'+k for k in TOPICS]].values.astype(float); IX=p.groupby('a').indices; r=np.random.default_rng(4)
def pick(g,B0):
    pr=g.price.values;o=g['mean'].values/pr;B=B0;q={};mega=0
    for i in np.argsort(-o,kind='stable'):
        if o[i]<1 or B<5e3: break
        if g.fc[i]>=1e6 and mega>=2: continue
        n=0
        while n<3 and (n+1)*pr[i]<=.35*B0 and pr[i]<=B: n+=1;B-=pr[i]
        if n: q[i]=n; mega+=g.fc[i]>=1e6
    V=g[['v1','v2','v3']].values; return sum(V[i,:n].sum() for i,n in q.items()),sum(g['mean'][i]*n for i,n in q.items()),len(q)
R={}
briefs=[(r.choice(len(TOPICS),r.integers(1,5),replace=False),r.choice([4e5,6e5,1e6,1.5e6])) for _ in range(60)]
for sp in('tune','test'):
    o=[]
    for g in pool(Z,sp):
        t=g.t[0]; s=np.array([TV[(i:=IX[a])[(d[i]<t)&(d[i]>=t-60)]].mean(0) for a in g.a])
        for b,B in briefs:
            h=g[np.minimum(1,s[:,b].sum(1))>=.15].reset_index(drop=True)
            if len(h)>20: v,e,n=pick(h,B); o.append((np.log((v+1)/(e+1)),v,e,n)) if n>=4 else None
    R[sp]=np.array(o)
a=R['tune']; q=np.exp(np.quantile(a[:,0],[.1,.5,.9])); m=a[:,1].sum()/a[:,2].sum(); u=R['test']; c=((u[:,0]>=np.log(q[0]))&(u[:,0]<=np.log(q[2]))).mean()
print('plans',len(a),len(u),'tune mean ratio',m.round(3),'quantiles',q.round(2),'test coverage',c.round(3),'test mean ratio',(u[:,1].sum()/u[:,2].sum()).round(3),'test q',np.exp(np.quantile(u[:,0],[.1,.5,.9])).round(2))
json.dump({'low':round(float(q[0]),3),'mid':round(float(q[1]),3),'high':round(float(q[2]),3),'mean':round(float(m),3),'plans':len(a),'test_coverage':round(float(c),3),'test_plans':len(u)},open('results/plan_calibration.json','w'))
