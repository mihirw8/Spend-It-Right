"""Train and test Influencer Intel. Train: posts to 1 Dec 2024 wk; tune: Dec to 5 Jan; test: 13 Jan to 13 Mar 2025."""
import numpy as np,pandas as pd,lightgbm as lgb,json,warnings,sys; warnings.filterwarnings('ignore')
X=pd.read_parquet('features.parquet'); X=X[X.date>='2024-07-15'].reset_index(drop=True)
DROP={'a','video_id','d','ly','date'}; F=[c for c in X if c not in DROP]
ids=np.sort(X.a.unique()); un=set(np.random.default_rng(2027).choice(ids,len(ids)//10,replace=False)); X['un']=X.a.isin(un)
for c in ('avg10','med20','r5','m60','max20','min20'): X[c]=X[c]-X.usual      # relative to the creator's usual result
X['t']=X.ly-X.usual
tr=X[(X.date<'2024-12-02')&~X.un]; tu=X[(X.date>='2024-12-10')&(X.date<'2025-01-05')&~X.un]; te=X[(X.date>='2025-01-13')&(X.date<='2025-03-13')]
P=dict(n_estimators=900,learning_rate=.05,num_leaves=63,min_child_samples=150,subsample=.8,subsample_freq=1,colsample_bytree=.6,verbose=-1,n_jobs=4,random_state=0)
def fit(obj,a=None,cols=F,tr=tr): 
    return lgb.LGBMRegressor(**P,objective=obj,**({'alpha':a} if a else {})).fit(tr[cols],tr.t,eval_set=[(tu[cols],tu.t)],callbacks=[lgb.early_stopping(40,verbose=False)])
def boot(g,x,y,n=1000):
    s=g.groupby('a')[[x,y]].sum().values;k=g.groupby('a').size().values;r=np.random.default_rng(0);o=[]
    for _ in range(n): i=r.integers(0,len(k),len(k));z=s[i].sum(0)/k[i].sum();o.append(z[1]-z[0])
    return np.quantile(o,[.025,.975]).round(4).tolist()
if __name__=='__main__':
    print(len(tr),len(tu),len(te))
    G={'history only':[c for c in F if not(c.startswith(('t_','e')) and c not in('en',)) and c not in('sim_res','sim_max','sim_mean','fresh_mean','fresh_last','fresh_n','own_res','dur_res','snd7','caplen')],'+ fresh posts':None,'all':F}
    G['+ fresh posts']=G['history only']+['fresh_mean','fresh_last','fresh_n']
    for n,c in G.items():
        m=fit('mae',cols=c); e=(tu.t-m.predict(tu[c])).abs().mean(); print(f"{n:15s} tune {e:.4f} usual {tu.t.abs().mean():.4f} avg {(tu.t-tu.avg10).abs().mean():.4f} trees {m.best_iteration_}",flush=True)
    print(pd.Series(m.booster_.feature_importance('gain'),F).sort_values(ascending=False).head(18).round(0).to_dict())
