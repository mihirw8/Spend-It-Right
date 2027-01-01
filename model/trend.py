"""Trend Scout: which hashtags will grow most over the next four weeks? Tested on the first five test Mondays."""
from paths import DATA as D
import numpy as np,pandas as pd,lightgbm as lgb,json,warnings,pickle,duckdb; warnings.filterwarnings('ignore')
from spendright.topics import TOPICS
from paths import DATA as D; GENERIC=r'^(fy|foryou|foru|viral|trend|tiktok|explore|blowthis|parati|capcut|stitch|duet|greenscreen|creatorsearch|contentcreator|like|follow|xyz|onthisday|live$|pov$|real$|[0-9]+$|fun$|love$|lol$|help$|me$|ad$|2024|2025)'
c=duckdb.connect()
h=c.sql(f"select t.hashtag_name h,a,d,count(*) n from (select author_id a,date_diff('day',date '2024-06-01',cast(create_date as date)) d,unnest(hashtags) t from '{D}videos.parquet') where not regexp_matches(t.hashtag_name,'{GENERIC}') and length(t.hashtag_name)>2 group by 1,2,3").df()
day=lambda s:(np.datetime64(s)-np.datetime64('2024-06-01')).astype(int)
tot=c.sql(f"select date_diff('day',date '2024-06-01',cast(create_date as date)) d,count(*) n from '{D}videos.parquet' group by 1").df().set_index('d').n.reindex(range(0,300),fill_value=0)
keep=h[h.d<day('2024-12-02')].groupby('h').a.nunique(); keep=keep[keep>=25].index      # topic list frozen before the test
def setup(tags,rolling=False):
    """Choose which hashtags to track. rolling: a hashtag counts only once 20 creators had used it before the plan date."""
    global M,C,Cr,SEEN
    Cr=h[h.h.isin(tags)]; M=Cr.groupby(['h','d']).n.sum().unstack(fill_value=0).reindex(columns=range(0,300),fill_value=0); C=M.values.cumsum(1)
    SEEN=Cr.groupby(['h','a']).d.min().reset_index().groupby(['h','d']).size().unstack(fill_value=0).reindex(index=M.index,columns=range(0,300),fill_value=0).values.cumsum(1) if rolling else None
setup(keep)
W=lambda t,a,b:C[:,t-a-1]-C[:,t-b-1]      # posts a..b days before t, excluding t
def rows(t,label=True):
    w=[W(t,7*i,7*(i+1)) for i in range(8)]; l4=sum(w[:4]);p4=sum(w[4:]); T=[tot[t-7*(i+1):t-7*i].sum() for i in range(8)]
    x=pd.DataFrame({f'l{i}':np.log((w[i]+1)/T[i]*1e5) for i in range(8)}); x['last4']=np.log(l4+5);x['mom']=np.log((l4+5)/(p4+5));x['w1']=np.log((w[0]*4+5)/(l4+5));x['w2']=np.log((w[0]+w[1]+2.5)*2/(l4+5)); x['peak']=np.max(w,0)*4/(l4+5); x['lo']=np.min(w,0)*4/(l4+5)
    u=Cr[(Cr.d<t)&(Cr.d>=t-28)].groupby('h').a.nunique().reindex(M.index,fill_value=0).values; x['creators']=np.log1p(u); x['conc']=(l4+1)/(u+1)
    for j in range(8): x[f'l{j}']-=x[[f'l{k}' for k in range(8)]].mean(1) if j==0 else 0
    x['h']=M.index; x['t']=t; x['ok']=(l4>=15)&(SEEN[:,t-1]>=20 if SEEN is not None else True); x['base']=(l4+5)/(p4+5)   # only topics alive now: dead seasonal tags rebound from zero and are useless to a brand
    if label: x['g']=(C[:,t+27]-C[:,t-1]+5)/(l4+5)
    return x[x.ok]
F=None
def train(upto):
    tr=pd.concat([rows(t) for t in range(day('2024-08-12'),upto-27,7)]); f=[c for c in tr if c not in('h','t','ok','base','g')]; y=np.log(tr.g)-np.log(tr.g).groupby(tr.t).transform('mean')
    from sklearn.linear_model import RidgeCV; from sklearn.pipeline import make_pipeline; from sklearn.preprocessing import StandardScaler
    a=make_pipeline(StandardScaler(),RidgeCV(np.logspace(-1,4,12))).fit(tr[f],y); b=lgb.LGBMRegressor(n_estimators=150,learning_rate=.04,num_leaves=7,min_child_samples=100,subsample=.8,subsample_freq=1,colsample_bytree=.7,verbose=-1,random_state=0).fit(tr[f],y)
    lvl=float(np.log(tr.g)[tr.t>=tr.t.max()-21].mean()); return lambda x:np.exp(.5*a.predict(x[f])+.5*b.predict(x[f])+lvl)
def evaluate(dates,m):
    o=[]
    for t in dates:
        x=rows(t); top=set(x.nlargest(max(1,round(len(x)*.2)),'g').h); p=x.assign(p=m(x)).nlargest(10,'p'); b=x.nlargest(10,'base')
        o.append((len(x),len(top&set(p.h)),len(top&set(b.h)),np.corrcoef(x.assign(p=m(x)).p.rank(),x.g.rank())[0,1],np.corrcoef(x.base.rank(),x.g.rank())[0,1],p.g.mean(),b.g.mean(),list(p.h)))
    return o
if __name__=='__main__':
    print('topics',len(M)); tune=evaluate(range(day('2024-11-04'),day('2024-12-10'),7),train(day('2024-11-04'))); print('tune hits',[(a,b,c_) for a,b,c_,*_ in tune],[round(z[3],2) for z in tune])
    dates=[day('2025-01-13')+7*i for i in range(5)]; m=train(dates[0]); R=evaluate(dates,m); A=lambda i:float(np.mean([r[i] for r in R]))
    res=dict(topics=len(M),eligible=[r[0] for r in R],hits=[r[1] for r in R],hits_last_month=[r[2] for r in R],avg_hits=A(1),avg_last_month=A(2),random=2.0,rank_corr=A(3),rank_corr_last_month=A(4),growth_of_picks=A(5),growth_of_last_month_picks=A(6)); json.dump(res,open('results/trend.json','w'),indent=1); print(res); print(R[0][7],R[3][7])
