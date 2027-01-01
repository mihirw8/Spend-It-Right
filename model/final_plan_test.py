"""Spending-plan test. `tune` picks the trend weight and audit rule on Oct-Dec; `test` runs Jan-Feb once with everything frozen."""
from paths import DATA as D
import sys,json,pickle,numpy as np,pandas as pd
import features as Fe; from auditor import checks,score,plant; from policy import pool,PRICE,BRIEF; from spendright.topics import TOPICS; from plan_model import prep,predict
Z=pd.read_parquet('plan_scored.parquet'); FS=pd.read_parquet('fit.parquet'); GG=pd.read_parquet('group_growth.parquet').pivot(index='t',columns='topic',values='g'); ref=pickle.load(open('models/auditor_ref.pkl','rb')); p,V,f,E,_=pickle.load(open('cache.pkl','rb')); IX=p.groupby('a').indices; d=p.d.values
SH={}
def shares(t,a):
    i=IX[a]; i=i[(d[i]<t)&(d[i]>=t-60)]; return p[['t_'+k for k in TOPICS]].values[i].mean(0)
TV=p[['t_'+k for k in TOPICS]].values.astype(float)
def hist(a,t): i=IX[a]; i=i[d[i]<t]; y=V[i,7].astype(float); y[d[i]>t-8]=np.nan; return d[i],y,E[i]
def enrich(G,brief=None):
    K=list(TOPICS); w=np.array([1. if (brief and k in brief) else 0. for k in K])   # no brief, no trend tilt
    for g in G:
        t=g.t[0]; gr=GG.loc[t,K].values; s=np.array([TV[(i:=IX[a])[(d[i]<t)&(d[i]>=t-60)]].mean(0) for a in g.a])*w; g['growth']=np.where(s.sum(1)>0,(s@gr)/np.maximum(s.sum(1),1e-9),1.); sc=[score(checks(*hist(a,t))[0],ref) for a in g.a]; g['aud']=[max(x.values()) for x in sc]
    return G
def run(g,key='mean',cap=.35,maxn=3,floor=1.,tw=0.,aud=None,pen=.5,follow=False,B0=1e6,bad=None):
    V3=g[['v1','v2','v3']].values; V3=V3*(~bad)[:,None] if bad is not None else V3; fc=g.fc.values;pr=g.price.values;o=None if follow else g[key].values*np.clip(g.growth.values,.8,1.25)**tw; flag=(g.aud.values>=aud) if aud else np.zeros(len(g),bool)
    r=fc if follow else o*np.where(flag,1-pen,1)/pr;B=B0;q={};mega=0;held=0;wasted=0
    for _ in range(3 if follow else 1):
        for i in np.argsort(-r,kind='stable'):
            if B<5e3 or (not follow and r[i]<floor): break
            n=q.get(i,0);big=fc[i]>=1e6
            for _ in range(1 if follow else maxn):
                if n>=3 or (n+1)*pr[i]>cap*B0 or pr[i]>B or (big and n==0 and mega>=2): break
                if flag[i] and n==1:
                    held+=pr[i];B-=pr[i];break
                mega+=big and n==0;n+=1;B-=pr[i];q[i]=n
    sp=sum(n*pr[i] for i,n in q.items()); return dict(views=sum(V3[i,:n].sum() for i,n in q.items()),n=len(q),spent=sp,held=held,wasted=sum(n*pr[i] for i,n in q.items() if bad is not None and bad[i]),top=max([n*pr[i] for i,n in q.items()],default=0)/B0)
def corrupt(G,seed):
    """Alter 20% of eligible creators' history before the plan date, recompute what every agent sees."""
    M=pickle.load(open('models/intel_plan.pkl','rb')); r=np.random.default_rng(seed); out=[]; Fe.CURVE=pickle.load(open('cache.pkl','rb'))[4]
    for g in G:
        g=g.copy(); t=g.t[0]; pool_=[a for a in g.a if (d[IX[a]]<t).sum()>=20]; H={a:hist(a,t) for a in pool_}; alt=r.choice(pool_,int(.2*len(g)),replace=False); bad=g.a.isin(alt).values
        for k,a in enumerate(alt):
            kind=('burst','gap','drift')[k%3]; dd,y,e=plant(H,a,kind,r,pool_); i=IX[a]; v=np.full((len(dd),8),np.nan); v[:,7]=y
            q=dict(i=np.arange(1),d=dd,V=v,E=e,**{k2:np.full(len(dd),np.nanmedian(p[k2].values[i])) for k2 in('lk','cm','sh')},dur=np.full(len(dd),np.nanmedian(p.duration.values[i])),own=np.zeros(len(dd)),fd=f.d.values[fa[a]],fc=f.fc.to_numpy(float)[fa[a]],qd=np.array([t]),qE=(e.mean(0)/(np.linalg.norm(e.mean(0))+1e-9))[None],qdur=np.array([np.nanmedian(p.duration.values[i])]),qown=np.array([2.]))
            _,o=Fe.one(q); x=pd.DataFrame(o,columns=Fe.COLS).assign(a=a,t=t,rank=1,topic=-1,ly=np.nan,n_topic=0,posts28=g.shape[0],en=1.)
            row=g.index[g.a==a][0]
            if np.isnan(x.usual[0]): continue
            x=prep(x); x['scale']=np.exp(x.avg10+x.usual); z=predict(M,x); g.loc[row,['mean','avg','med']]=[z['mean'][0],z.avg[0],z.med[0]]; g.loc[row,'aud']=max(score(checks(dd,y,e)[0],ref).values())
        out.append((g,bad))
    return out
fa=f.groupby('a').indices
def main(mode):
    P={'all':enrich(pool(Z,mode)),'fit':enrich(pool(Z,mode,True,FS),BRIEF)}
    if mode=='tune':
        gm=lambda k,**a:np.exp(np.mean([np.log(run(g,**a)['views']+1) for g in P[k]]))/1e6
        for tw in(0,.5,1,2): print('trend weight',tw,{k:round(gm(k,tw=tw),2) for k in P})
        for au in(None,1.3,1.7,2,2.5): print('audit',au,{k:round(gm(k,aud=au),2) for k in P},{k:round(float(np.mean([(g.aud>=(au or 99)).mean() for g in P[k]])),3) for k in P})
        C=corrupt(P['all'][::3],3)
        for au in(None,1.3,1.7,2,2.5):
            for pen in(.5,.9): z=[run(g,aud=au,pen=pen,bad=b) for g,b in C]; print('with planted problems',au,pen,round(sum(x['views'] for x in z)/1e6,2),'wasted lakh',round(np.mean([x['wasted'] for x in z])/1e5,2))
        return
    cfg=json.load(open('config.json')); A=dict(tw=cfg['trend_weight'],aud=cfg['audit_threshold'],pen=cfg['audit_penalty']); rng=np.random.default_rng(0); R={}
    S={'ours':lambda g,b=None:run(g,**A,bad=b),'without Influencer Intel (recent average)':lambda g,b=None:run(g,'avg',**A,bad=b),'without Trend Scout':lambda g,b=None:run(g,**{**A,'tw':0},bad=b),'without Auditor':lambda g,b=None:run(g,**{**A,'aud':None},bad=b),'recent median, no agents':lambda g,b=None:run(g,'med',bad=b),'recent average, no agents':lambda g,b=None:run(g,'avg',bad=b),'most followed':lambda g,b=None:run(g,follow=True,bad=b)}
    for k,G in P.items():
        R[k]={n:{'by_date':[round(s(g)['views']) for g in G]} for n,s in S.items()}
        for n,s in S.items(): z=[s(g) for g in G]; R[k][n].update(total=sum(R[k][n]['by_date']),creators=np.mean([x['n'] for x in z]),spent=np.mean([x['spent'] for x in z]),held=np.mean([x['held'] for x in z]),biggest_share=max(x['top'] for x in z))
        ids=np.unique(np.concatenate([g.a.values for g in G])); B=[]; keys=['recent median, no agents','recent average, no agents','most followed']
        for _ in range(300):
            w=pd.Series(rng.multinomial(len(ids),np.ones(len(ids))/len(ids)),index=ids); t=dict.fromkeys(['ours']+keys,0)
            for g in G: y=g.loc[g.index.repeat(w.reindex(g.a).values)].reset_index(drop=True); [t.__setitem__(n,t[n]+S[n](y)['views']) for n in t]
            B.append([t['ours']/t[n]-1 for n in keys])
        B=np.array(B); R[k]['gain']={n:{'ci':np.quantile(B[:,i],[.025,.975]).round(2).tolist(),'win_rate':float((B[:,i]>0).mean())} for i,n in enumerate(keys)}
    C=[c for s in(11,12,13) for c in corrupt(P['all'],s)]; R['planted']={n:{'views_m':sum(s(g,b)['views'] for g,b in C)/3e6,'wasted_rupees_per_plan':np.mean([s(g,b)['wasted'] for g,b in C])} for n,s in S.items() if n in('ours','without Auditor','most followed')}
    json.dump(R,open('results/plan.json','w'),indent=1,default=float)
    for k in('all','fit'): print(k,{n:(round(v['total']/1e6,1),[round(x/1e6,1) for x in v['by_date']],round(v['creators'],1),round(v['biggest_share'],2)) for n,v in R[k].items() if n!='gain'},R[k]['gain'])
    print(R['planted'])
if __name__=='__main__': main(sys.argv[1])
