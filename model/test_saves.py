"""Would saves per view improve Influencer Intel? October to December data only. Optional: not part of reproduce.sh (about 5 minutes).
Rule fixed before running: adopt saves only if error drops by at least 0.5% with a 95% interval above zero on Oct-Dec posts, and Oct-Dec plans are not worse.
Result: no gain, so the model does not use saves."""
import numpy as np,pandas as pd,pickle,duckdb,lightgbm as lgb,json,time
from paths import DATA as D
p,V,f,E,_=pickle.load(open('cache.pkl','rb')); e=duckdb.sql(f"select video_id,play_count y,like_count lk,collect_count sv from '{D}engagement_daily.parquet' where days_since_post=7").df()
print('recorded',round(e.sv.notna().mean(),3),'over zero',round((e.sv>0).mean(),3)); e['r']=np.log((e.sv+1)/(e.y+10)); e['l']=np.log((e.sv+1)/(e.lk+5)); e=e.set_index('video_id')
r=e.r.reindex(p.video_id).values; l=e.l.reindex(p.video_id).values; d=p.d.values; y=V[:,7]; IX=p.groupby('a').indices
def feats(a,t):
    """saves on the creator's posts that were at least 8 days old on day t"""
    i=IX[a]; k=i[:np.searchsorted(d[i],t-8,'right')][-60:]; k=k[~np.isnan(y[k])&~np.isnan(r[k])][-20:]
    if len(k)<5: return (np.nan,)*4
    return np.median(r[k]),np.median(l[k]),r[k[-5:]].mean()-r[k].mean(),np.corrcoef(r[k],y[k])[0,1] if r[k].std()>0 and y[k].std()>0 else 0.
S=['sv_r','sv_lk','sv_recent','sv_corr']
def add(X,tc):
    u=X[['a',tc]].drop_duplicates(); u[S]=[feats(a,t) for a,t in zip(u.a,u[tc])]; return X.merge(u,on=['a',tc],how='left')
import intel as I
X=I.X; X=add(X[X.date<'2025-01-05'].reset_index(drop=True),'d'); F=I.F; dt=X.date; out=[]; rng=np.random.default_rng(0)
P=dict(I.P); P['n_estimators']=450
for lo,hi,cut in (('2024-10-07','2024-11-03','2024-09-28'),('2024-11-04','2024-12-01','2024-10-26'),('2024-12-10','2025-01-04','2024-12-01')):
    tr=X[(dt<=cut)&~X.un]; te=X[(dt>=lo)&(dt<=hi)][['a','t','un']].copy(); T=X.loc[te.index]; a=b=0
    for s in range(3):
        for n,c in (('old',F),('new',F+S)):
            m=lgb.LGBMRegressor(**{**P,'random_state':s},objective='mae').fit(tr[c],tr.t); q=m.predict(T[c]); a,b=(a+q/3,b) if n=='old' else (a,b+q/3)
    te['old']=(te.t-a).abs(); te['new']=(te.t-b).abs(); te['fold']=lo; out.append(te); print(lo,len(te),te[['old','new']].mean().round(4).to_dict(),'gain importance',round(pd.Series(m.booster_.feature_importance('gain'),F+S).pipe(lambda z:z/z.sum())[S].sum(),4),flush=True)
T=pd.concat(out); g=T.groupby('a')[['old','new']].sum().values; k=T.groupby('a').size().values; B=[]
for _ in range(1000): i=rng.integers(0,len(k),len(k)); z=g[i].sum(0)/k[i].sum(); B.append(z[0]-z[1])
R={'posts':len(T),'error_without':T.old.mean(),'error_with':T.new.mean(),'gain_ci':np.quantile(B,[.025,.975]).tolist(),'folds_better':int((T.groupby('fold').old.mean()>T.groupby('fold').new.mean()).sum())}
print(R,flush=True)
import plan_model as M
from policy import pool,run
Y=M.prep(pd.read_parquet('plan_panel.parquet')); Y['scale']=np.exp(Y.avg10+Y.usual); Y=Y[Y.t<=M.day('2024-12-09')]; fs=pd.read_parquet('fit.parquet'); YS=add(Y,'t')
for n,Q in (('without',Y),('with',YS)):
    o=[]
    for lo,hi in (('2024-10-07','2024-10-28'),('2024-11-04','2024-12-09')): m=M.fit(Q,M.day(lo),4); z=M.predict(m,Q[(Q.t>=M.day(lo))&(Q.t<=M.day(hi))]); z['split']='tune'; o.append(z)
    Z=pd.concat(o); w=Z[Z.ly>=0]; R['plan_error_'+n]=float((w.ly-np.log1p(w.mid)).abs().mean())
    for kk in('all','fit'): v=[run(g,g['mean'],.35,3,1.)[0] for g in pool(Z,'tune',kk=='fit',fs)]; R[f'plans_{kk}_{n}']=[round(sum(v)/1e6,1),round(float(np.exp(np.mean(np.log(np.array(v)+1))))/1e6,2)]
print(json.dumps(R,indent=1)); json.dump(R,open('results/saves.json','w'),indent=1)
