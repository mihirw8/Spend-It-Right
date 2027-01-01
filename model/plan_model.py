"""Planning version of Influencer Intel: average, typical, low and high day-7 views for a creator's next posts. Rolling training, labels always older than the plan date."""
import numpy as np,pandas as pd,lightgbm as lgb,pickle,warnings; warnings.filterwarnings('ignore')
day=lambda s:(np.datetime64(s)-np.datetime64('2024-06-01')).astype(int); REL=['avg10','med20','r5','m60','max20','min20']
def prep(X):
    X=X.copy(); X['scale']=np.exp(X.avg10)
    for c in REL: X[c]=X[c]-X.usual
    return X
NOT={'a','t','rank','topic','ly','scale','n_topic'}; K=dict(n_estimators=250,learning_rate=.04,num_leaves=15,min_child_samples=200,subsample=.8,subsample_freq=1,colsample_bytree=.6,verbose=-1,n_jobs=2)
def fit(X,upto,seeds=2):
    tr=X[(X.t<=upto-35)&X.ly.notna()]; F=[c for c in X if c not in NOT]; y=np.where(tr.ly<0,0,np.expm1(tr.ly.clip(lower=0))); pub=tr.ly>=0; r=tr.ly-tr.usual
    from concurrent.futures import ThreadPoolExecutor
    def go(j):
        k,s=j
        if k=='mean': return lgb.LGBMRegressor(objective='tweedie',tweedie_variance_power=1.4,random_state=s,**K).fit(tr[F],np.clip(y/tr.scale,0,15))
        return lgb.LGBMRegressor(random_state=s,**K,**({'objective':'mae'} if k==.5 else {'objective':'quantile','alpha':k})).fit(tr[F][pub],r[pub])
    J=[('mean',s) for s in range(seeds)]+[(.5,0),(.1,0),(.9,0)]
    with ThreadPoolExecutor(2) as ex: return dict(zip(J,ex.map(go,J))),F
def predict(MF,X):
    M,F=MF; o=X[[c for c in ('a','t','rank','topic','ly','usual','avg10','lf','en','posts28','n_topic','nhist','sd20','f_gr28','fresh_mean')+tuple(c for c in X if c.startswith('t_')) if c in X]].copy()
    o['mean']=np.mean([m.predict(X[F]) for (k,_),m in M.items() if k=='mean'],0)*X.scale; q={k:M[(k,0)].predict(X[F])+X.usual for k in(.1,.5,.9)}
    o['mid']=np.expm1(q[.5]).clip(0); o['low']=np.expm1(np.minimum(q[.1],q[.5])).clip(0); o['high']=np.expm1(np.maximum(q[.9],q[.5])); o['avg']=np.expm1(X.usual+X.avg10); o['med']=np.expm1(X.usual); return o
if __name__=='__main__':
    X=prep(pd.read_parquet('plan_panel.parquet')); X['scale']=np.exp(X.avg10+X.usual); out=[]
    for lo,hi,name in (('2024-10-07','2024-10-28','tune'),('2024-11-04','2024-12-09','tune'),('2025-01-13','2025-02-10','test')):
        m=fit(X,day(lo)); z=predict(m,X[(X.t>=day(lo))&(X.t<=day(hi))]); z['split']=name; out.append(z)
        if name=='test': pickle.dump(m,open('models/intel_plan.pkl','wb'))
    Z=pd.concat(out); Z.to_parquet('plan_scored.parquet')
    for n,g in Z[Z.ly>=0].groupby('split'): e=g.ly; print(n,len(g),'mid',(e-np.log1p(g.mid)).abs().mean().round(4),'usual',(e-g.usual).abs().mean().round(4),'cover',((e>=np.log1p(g.low))&(e<=np.log1p(g.high))).mean().round(3),'calib mean',(np.expm1(e).clip(upper=g.avg*15).sum()/g['mean'].sum()).round(2))
