"""Does the model still work today? It is trained only on 2024 posts and never adjusted here, then tested on posts from October 2026.
Data: ScrapeExchange/tiktok-video-2m-plus on Hugging Face (CC BY-SA 4.0), the part collected on 22 and 23 December 2026. Run after features.py and test_intel.py.
Views are each post's total when collected (52 or more days old), not day-7 views. Inputs the file lacks (daily view history, followers on the day) are left blank.
Writes results/recent.json. No creator names or ids are saved."""
from paths import DATA as D
import duckdb,json,os,pickle,sys,numpy as np,pandas as pd,features as Fe
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from spendright.topics import TOPICS,sql_regex
SRC=os.path.join(D,'recent.parquet'); REL=('avg10','med20','r5','m60','max20','min20')
def load():
    t=','.join(f"regexp_matches(txt,'{sql_regex(p)}')::tinyint t_{k}" for k,(_,p) in TOPICS.items())
    return duckdb.connect().sql(f"""select *,{t} from (select author_id a,video_id,date_diff('day',date '2024-06-01',(created_timestamp at time zone 'UTC')::date)::int d,hour(created_timestamp at time zone 'UTC') hr,duration::double duration,
      coalesce(json_array_length(hashtags::json),0) nh,(text_language='en')::int en,((sound::json->>'original')='true' and (sound::json->>'author_name')=author_nickname)::int own_sound,lower(coalesce(description,'')) txt,
      view_count y,(like_count+1)/(view_count+10) lk,(comment_count+1)/(view_count+10) cm,(share_count+1)/(view_count+10) sh,(author_stats::json->>'followerCount')::double followers_now
      from '{SRC}' where scraped_timestamp>='2026-12-01' and view_count is not null) order by a,d,video_id""").df()
def text(p,old,Eold,tr):
    """Refits the word model exactly as features.py does, checks it matches, then describes the new captions with it."""
    tf=TfidfVectorizer(min_df=30,max_df=.3,sublinear_tf=True,token_pattern=r'[a-z0-9]{3,}',max_features=40000); tf.fit(old[tr].sample(250000,random_state=0)); S=tf.transform(old)
    sv=TruncatedSVD(32,random_state=0,n_iter=3).fit(S[np.where(tr)[0][::4]]); k=np.arange(0,len(old),997); assert np.allclose(normalize(sv.transform(S[k])),Eold[k],atol=1e-3)
    return normalize(sv.transform(tf.transform(p.txt))).astype(np.float32)
def features():
    old,V,f,Eold,Fe.CURVE=pickle.load(open('cache.pkl','rb')); p=load(); assert not set(p.a)&set(old.a.astype(str)),'a creator was in training'
    E=text(p,old.txt,Eold,old.d.values<(np.datetime64(Fe.TRAIN_END)-Fe.EPOCH).astype(int)); O=np.full((len(p),len(Fe.COLS)),np.nan,np.float32); W=np.full((len(p),8),np.nan,np.float32); W[:,7]=np.log1p(p.y)
    for i in p.groupby('a',sort=False).indices.values():
        O[i]=Fe.one(dict(i=i,d=p.d.values[i],V=W[i],E=E[i],lk=p.lk.values[i],cm=p.cm.values[i],sh=p.sh.values[i],dur=p.duration.fillna(15).values[i],own=p.own_sound.fillna(0).values[i],fd=np.array([]),fc=np.array([])))[1]
    X=pd.concat([p.drop(columns=['txt','lk','cm','sh']),pd.DataFrame(O,columns=Fe.COLS),pd.DataFrame(E[:,:16],columns=[f'e{i}' for i in range(16)])],axis=1)
    X['ly']=W[:,7]; X['caplen']=p.txt.str.len(); X['dow']=(X.d+5)%7; X['snd7']=0; X['date']=pd.Timestamp('2024-06-01')+pd.to_timedelta(X.d,unit='D'); X=X[X.usual.notna()]
    for c in REL: X[c]-=X.usual
    X['t']=X.ly-X.usual; return X
def boot(g,x,y,n=1000):
    s=g.groupby('a')[[x,y]].sum().values;k=g.groupby('a').size().values;r=np.random.default_rng(0);o=[]
    for _ in range(n): i=r.integers(0,len(k),len(k));z=s[i].sum(0)/k[i].sum();o.append(z[1]-z[0])
    return np.quantile(o,[.025,.975]).round(4).tolist()
def score(te,M,F,cfg):
    te=te.copy(); mid,lo,hi=(M[k].predict(te[F]) for k in('mid','lo','hi')); w=pd.Series(np.digitize(te.sd20,cfg['edges'])).map({int(k):v for k,v in cfg['widen'].items()}).values
    te['mid']=mid; te['in']=(te.t>=np.minimum(lo,mid)-w)&(te.t<=np.maximum(hi,mid)+w); te['above']=te.t>np.maximum(hi,mid)+w; te['m']=(te.t-mid).abs(); te['b']=te.t.abs(); te['v']=(te.t-te.avg10).abs(); return te
def summary(g): return dict(posts=len(g),creators=g.a.nunique(),model=g.m.mean(),median=g.b.mean(),average=g.v.mean(),gain_vs_median_ci=boot(g,'m','b'),gain_vs_average_ci=boot(g,'m','v'),coverage=g['in'].mean(),above_range=g.above.mean(),closer_than_average=(g.m<g.v).mean(),closer_than_median=(g.m<g.b).mean())
if __name__=='__main__':
    X=features(); te=X[X.date>='2026-10-01']; M,F=pickle.load(open('models/intel_post.pkl','rb')); cfg=json.load(open('results/intel.json'))['config']
    Z=score(te,M,F,cfg); R=dict(period='1 to 31 October 2026',all=summary(Z))
    fo=pd.cut(Z.followers_now,[-1,1e4,1e5,1e6,1e12],labels=['<10k','10-100k','100k-1M','1M+']); R['by_followers_when_collected']={str(k):summary(g) for k,g in Z.groupby(fo,observed=True)}
    R['by_topic']={k:summary(g) for k in TOPICS if (g:=Z[Z['t_'+k]==1]).a.nunique()>=40}; R['english']=summary(Z[Z.en==1])
    Z.to_parquet('results/recent_scored.parquet'); json.dump(R,open('results/recent.json','w'),indent=1,default=float); print(json.dumps({k:R[k] for k in('period','all','english','by_followers_when_collected')},default=lambda x:round(float(x),4),indent=1)); print({k:(v['posts'],round(v['model'],3),round(v['median'],3),round(v['average'],3)) for k,v in R['by_topic'].items()})
