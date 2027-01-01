"""Final test of Influencer Intel on later posts. Writes results/intel.json and the blind sample for the language model baseline."""
from intel import *
import os,pickle; os.makedirs('results',exist_ok=True); os.makedirs('models',exist_ok=True)
from concurrent.futures import ThreadPoolExecutor
P['n_jobs']=2; jobs=[('mae',None),('quantile',.1),('quantile',.9)]
with ThreadPoolExecutor(2) as ex: M=dict(zip(('mid','lo','hi'),ex.map(lambda j:fit(*j),jobs)))
pickle.dump((M,F),open('models/intel_post.pkl','wb'))
for q in (tu,te):
    for k in M: q[k]=M[k].predict(q[F])
    q['lo']=np.minimum(q.lo,q.mid); q['hi']=np.maximum(q.hi,q.mid)
# conformal widening, separately for creators with steady and unsteady histories
ed=tu.sd20.quantile([.33,.67]).values; seg=lambda q:np.digitize(q.sd20,ed); tu['s'],te['s']=seg(tu),seg(te)
K={s:float(np.quantile(np.maximum(g.lo-g.t,g.t-g.hi),.8)) for s,g in tu.groupby('s')}; te['lo']-=te.s.map(K); te['hi']+=te.s.map(K)
te['in']=(te.t>=te.lo)&(te.t<=te.hi); bq=tr.t.quantile([.1,.9]).values
te['m']=(te.t-te.mid).abs();te['b']=te.t.abs();te['v']=(te.t-te.avg10).abs(); R={'config':{'edges':ed.tolist(),'widen':K}}
for n,g in (('seen',te[~te.un]),('unseen',te[te.un]),('all',te)):
    R[n]=dict(posts=len(g),creators=g.a.nunique(),model=g.m.mean(),median=g.b.mean(),average=g.v.mean(),gain_vs_median_ci=boot(g,'m','b'),gain_vs_average_ci=boot(g,'m','v'),coverage=g['in'].mean(),width=(g.hi-g.lo).mean(),baseline_width=bq[1]-bq[0],baseline_coverage=((g.t>=bq[0])&(g.t<=bq[1])).mean(),closer_than_median=(g.m<g.b).mean())
te['tier']=pd.cut(np.expm1(te.lf),[0,1e4,5e4,2.5e5,1e6,1e12],labels=['<10k','10-50k','50-250k','250k-1M','1M+'])
R['by_followers']={str(k):dict(n=len(g),model=g.m.mean(),median=g.b.mean(),coverage=g['in'].mean()) for k,g in te.groupby('tier',observed=True)}
te['month']=te.date.dt.strftime('%Y-%m'); R['by_month']={k:dict(n=len(g),model=g.m.mean(),median=g.b.mean(),coverage=g['in'].mean()) for k,g in te.groupby('month')}
v=te[te.t>np.log(5)]; R['viral_5x']=dict(share=len(v)/len(te),predicted_2x_or_more=float((v.mid>np.log(2)).mean()),above_high=float((v.t>v.hi).mean()))
json.dump(R,open('results/intel.json','w'),indent=1,default=float); print(json.dumps(R,default=lambda x:round(float(x),4)))
te.to_parquet('results/test_posts.parquet')
import duckdb
s=pd.concat([te[~te.un&(te.en==1)].sample(100,random_state=1),te[te.un&(te.en==1)].sample(100,random_state=1)]).reset_index(drop=True)
c=duckdb.connect();from paths import DATA as D
c.register('s',s[['video_id','a','d']]); q=c.sql(f"""select s.video_id,any_value(v."desc") cap,any_value(v.create_date) date,list(round(h.y) order by h.d) ys from s join '{D}videos.parquet' v on v.video_id=s.video_id join lateral (select date_diff('day',date '2024-06-01',cast(w.create_date as date)) d,e.play_count y from '{D}videos.parquet' w join '{D}engagement_daily.parquet' e on e.video_id=w.video_id and e.days_since_post=7 where w.author_id=s.a and date_diff('day',date '2024-06-01',cast(w.create_date as date))<=s.d-8 order by 1 desc,w.video_id desc limit 10) h on true group by 1""").df()
s=s.merge(q,on='video_id'); s.to_pickle('results/llm_sample.pkl')
