"""Ways of choosing creators for different business goals, measured on past plans like calibrate.py does for the default.
The default ('views') is untouched. Ranges come from Oct-Dec plans and are checked once on the later ones."""
from paths import DATA as D,ENGINE
import numpy as np,pandas as pd,pickle,json,os
from policy import pool; from spendright.topics import TOPICS
def pick(g,f,B0,how,floor=1.):
    m=g['mean'].values; pr=g.price.values; o=m/pr; rank=o if how in('views','efficient') else g['low'].values/pr if how=='steady' else o*f*f
    if how=='efficient': q=pick(g,f,B0,'views')[0]; floor=max(floor,sum(m[i]*n for i,n in q.items())/max(1,sum(pr[i]*n for i,n in q.items()))/2)
    B=B0;q={};mega=0
    for i in np.argsort(-rank,kind='stable'):
        if B<5e3: break
        if o[i]<floor or (g.fc[i]>=1e6 and mega>=2): continue
        n=0
        while n<3 and (n+1)*pr[i]<=.35*B0 and pr[i]<=B: n+=1;B-=pr[i]
        if n: q[i]=n; mega+=g.fc[i]>=1e6
    V=g[['v1','v2','v3']].values; c=sum(n*pr[i] for i,n in q.items())
    return q,sum(V[i,:n].sum() for i,n in q.items()),sum(m[i]*n for i,n in q.items()),len(q),c,sum(f[i]*n*pr[i] for i,n in q.items())/max(1,c)
def main():
    Z=pd.read_parquet('plan_scored.parquet'); p=pickle.load(open('cache.pkl','rb'))[0]; d=p.d.values; TV=p[['t_'+k for k in TOPICS]].values.astype(float); IX=p.groupby('a').indices; r=np.random.default_rng(4)
    briefs=[(r.choice(len(TOPICS),r.integers(1,5),replace=False),r.choice([4e5,6e5,1e6,1.5e6])) for _ in range(60)]; H=('views','steady','fit','efficient'); R={}
    for sp in('tune','test'):
        o={h:[] for h in H}
        for g in pool(Z,sp):
            t=g.t[0]; s=np.array([TV[(i:=IX[a])[(d[i]<t)&(d[i]>=t-60)]].mean(0) for a in g.a])
            for b,B in briefs:
                f=np.minimum(1,s[:,b].sum(1)); k=f>=.15; h_=g[k].reset_index(drop=True)
                if len(h_)<=20: continue
                x={h:pick(h_,f[k],B,h)[1:] for h in H}
                if all(v[2]>=4 for v in x.values()): [o[h].append(v) for h,v in x.items()]
        R[sp]={h:np.array(v) for h,v in o.items()}
    out={}
    for h in H:
        a,u=R['tune'][h],R['test'][h]; l=lambda z:np.log((z[:,0]+1)/(z[:,1]+1)); q=np.exp(np.quantile(l(a),[.1,.5,.9])); m=a[:,0].sum()/a[:,1].sum()
        out[h]=dict(low=round(float(q[0]),3),mid=round(float(q[1]),3),high=round(float(q[2]),3),mean=round(float(m),3),plans=len(a),later_plans=len(u),later_coverage=round(float(((l(u)>=np.log(q[0]))&(l(u)<=np.log(q[2]))).mean()),3))
        for n,z in(('tune',a),('later',u)):
            v=R['tune' if n=='tune' else 'test']['views']
            out[h][n]=dict(views_m=round(float(z[:,0].mean()/1e6),3),weak_week_m=round(float(np.quantile(z[:,0],.1)/1e6),3),per_1000=round(float(z[:,3].sum()/z[:,0].sum()*1000),1),spent=round(float(z[:,3].mean())),fit=round(float(z[:,4].mean()),3),creators=round(float(z[:,2].mean()),1),beats_views=round(float((z[:,0]>v[:,0]).mean()),3))
    json.dump(out,open('results/strategies.json','w'),indent=1)
    # what the app serves: the range for each way of choosing, and what it did on the later plans in one sentence. Estimates keep the default's correction.
    K=json.load(open('results/plan_calibration.json'))['mean']; L={h:out[h]['later'] for h in H}; gap=lambda k,h:L[h][k]/L['views'][k]-1; pc=lambda x:f'{abs(x):.0%}'; n=str(out['views']['later_plans'])
    text={'steady':("On {{n}} later plans it brought {{d}} "+('more' if gap('views_m','steady')>0 else 'fewer')+" real views than my usual way, so it's a cautious choice and not a proven shield against flops.",{'n':n,'d':pc(gap('views_m','steady'))}),
          'fit':("On {{n}} later plans it brought {{d}} "+('more' if gap('views_m','fit')>0 else 'fewer')+" real views than my usual way.",{'n':n,'d':pc(gap('views_m','fit'))}),
          'efficient':("On {{n}} later plans a thousand real views cost {{d}} "+('more' if gap('per_1000','efficient')>0 else 'less')+" than my usual way.",{'n':n,'d':pc(gap('per_1000','efficient'))})}
    json.dump({h:{'range':{'low':round(out[h]['low']/K,3),'high':round(out[h]['high']/K,3)},'later_coverage':out[h]['later_coverage'],'plans':out[h]['plans'],'later_plans':out[h]['later_plans'],**({'text':text[h][0],'figures':text[h][1]} if h in text else {})} for h in H if h!='views'}|{'views':{'note':'the default keeps the range in data.json'}},open(os.path.join(ENGINE,'strategies.json'),'w'),indent=1)
    return out
if __name__=='__main__': print(json.dumps(main(),indent=1))
