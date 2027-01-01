"""Post-level features for Influencer Intel. Every input is dated before the post's publish day.
Output: features.parquet (one row per post with a day-7 result and 10+ matured earlier posts)."""
from paths import DATA as D
import duckdb,numpy as np,pandas as pd,sys,time
from multiprocessing import Pool
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from spendright.topics import TOPICS,sql_regex
from paths import DATA as D; EPOCH=np.datetime64('2024-06-01'); TRAIN_END='2024-12-01'
def load():
    c=duckdb.connect()
    tcols=','.join([f"regexp_matches(t,'{sql_regex(p)}')::tinyint t_{k}" for k,(_,p) in TOPICS.items()])
    p=c.sql(f"""select * exclude(t),t as txt,{tcols} from (select v.author_id a,v.video_id,date_diff('day',date '2024-06-01',cast(create_date as date))::int d,hour(cast(create_time as timestamp)) hr,duration,coalesce(len(hashtags),0) nh,is_english en,music_id,(music_owner_id=author_id)::int own_sound,lower(coalesce("desc",'')) t from '{D}videos.parquet' v) order by a,d,video_id""").df()
    e=c.sql(f"select video_id,days_since_post k,play_count y,like_count lk,comment_count cm,share_count sh from '{D}engagement_daily.parquet' where days_since_post<=7").df()
    ix=pd.Series(np.arange(len(p)),index=p.video_id.values); r=ix.reindex(e.video_id.values).values; ok=~np.isnan(r); r=r[ok].astype(int); e=e[ok]
    V=np.full((len(p),8),np.nan,np.float32); V[r,e.k.values]=np.log1p(e.y.values)
    m=e.k.values==7
    for n in('lk','cm','sh'):
        z=np.full(len(p),np.nan,np.float32); z[r[m]]=(e[n].values[m]+1)/(e.y.values[m]+10); p[n]=z
    f=c.sql(f"select author_id a,date_diff('day',date '2024-06-01',cast(date as date))::int d,follower_count fc from '{D}creator_daily.parquet' where follower_count is not null order by a,d").df()
    return p,V,f
def one(g):
    """g: dict of arrays for one creator, sorted by day. q*: the posts (or planning dates) to describe."""
    d,V,E,y=g['d'],g['V'],g['E'],g['V'][:,7]; D_,QE,QD,QO=g.get('qd',d),g.get('qE',E),g.get('qdur',g['dur']),g.get('qown',g['own']); n=len(D_); out=np.full((n,len(COLS)),np.nan,np.float32)
    fd,fc=g['fd'],g['fc']; first=np.searchsorted(d,D_,'left')   # posts strictly before this day
    for i in range(n):
        mat=np.searchsorted(d,D_[i]-8,'right'); H=np.arange(max(0,mat-60),mat); H=H[~np.isnan(y[H])]
        if len(H)<10: continue
        h=y[H]; l=h[-20:]; u=np.median(h[-10:]); res=h-u; o=out[i]; L=H[-20:]
        o[0]=u;o[1]=np.log1p(np.expm1(h[-10:]).mean());o[2]=np.median(l);o[3]=l.std();o[4]=h[-5:].mean();o[5]=h.mean();o[6]=l.max();o[7]=l.min();o[8]=len(H)
        s=E[H]@QE[i]; w=np.exp(6*s); o[9]=(w*res).sum()/w.sum(); o[10]=s.max(); o[11]=s.mean()
        fr=np.arange(mat,first[i]); R=[]
        for j in fr:
            a=D_[i]-1-d[j]
            if 1<=a<=7:
                k=a if a<7 else 7
                if not np.isnan(V[j,k]): R.append(V[j,k]-CURVE[k]-u)
        if R: o[12]=np.mean(R);o[13]=R[-1];o[14]=len(R)
        else: o[14]=0
        o[15]=D_[i]-d[first[i]-1] if first[i] else np.nan; o[16]=first[i]-np.searchsorted(d,D_[i]-28,'left')
        o[17]=np.nanmedian(g['lk'][L]);o[18]=np.nanmedian(g['cm'][L]);o[19]=np.nanmedian(g['sh'][L]); o[20]=np.median(g['dur'][L])
        q=np.searchsorted(fd,D_[i]-1,'right')-1
        if q>=0:
            o[21]=np.log1p(fc[q]);o[22]=D_[i]-fd[q]; q2=np.searchsorted(fd,D_[i]-29,'right')-1
            if q2>=0:o[23]=np.log1p(fc[q])-np.log1p(fc[q2])
        o[24]=np.searchsorted(d,D_[i],'left')*0+(i-first[i] if 'qd' not in g else 0)  # posts already out today
        sm=np.array([y[j]-u for j in H if g['own'][j]==QO[i]]); o[25]=sm.mean() if len(sm)>2 else np.nan
        ld=np.log1p(g['dur']); w=np.exp(-2*np.abs(ld[H]-np.log1p(QD[i]))); o[26]=(w*res).sum()/w.sum()
        # baselines: average and median of the latest 10 matured posts
    return g['i'],out
COLS='usual avg10 med20 sd20 r5 m60 max20 min20 nhist sim_res sim_max sim_mean fresh_mean fresh_last fresh_n gap k28 lk_r cm_r sh_r dur_med lf f_stale f_gr28 same_day own_res dur_res'.split()
CURVE=None
if __name__=='__main__':
    t0=time.time(); p,V,f=load(); cut=(np.datetime64(TRAIN_END)-EPOCH).astype(int); tr=p.d.values<cut
    CURVE=np.array([np.nanmedian(V[tr,k]-V[tr,7]) for k in range(8)]); print('curve',CURVE.round(2))
    tf=TfidfVectorizer(min_df=30,max_df=.3,sublinear_tf=True,token_pattern=r'[a-z0-9]{3,}',max_features=40000); S=tf.fit(p.txt[tr].sample(250000,random_state=0)).transform(p.txt)
    E=normalize(TruncatedSVD(32,random_state=0,n_iter=3).fit(S[np.where(tr)[0][::4]]).transform(S)).astype(np.float32); print('text',round(time.time()-t0))
    import pickle; pickle.dump((p,V,f,E,CURVE),open('cache.pkl','wb'),protocol=4)
    if 'cache' in sys.argv: sys.exit()
    b=p.groupby('a',sort=False).indices; fg=f.groupby('a').indices; jobs=[]
    for a,i in b.items():
        q=fg.get(a,[]); jobs.append(dict(i=i,d=p.d.values[i],V=V[i],E=E[i],lk=p.lk.values[i],cm=p.cm.values[i],sh=p.sh.values[i],dur=p.duration.fillna(15).values[i],own=p.own_sound.fillna(0).values[i],fd=f.d.values[q],fc=f.fc.to_numpy(float)[q]))
    O=np.full((len(p),len(COLS)),np.nan,np.float32)
    with Pool(4) as P:
        for i,o in P.imap_unordered(one,jobs,chunksize=20): O[i]=o
    X=pd.DataFrame(O,columns=COLS); print('hist',round(time.time()-t0))
    X=pd.concat([p.drop(columns=['txt','lk','cm','sh']),X,pd.DataFrame(E[:,:16],columns=[f'e{i}' for i in range(16)])],axis=1)
    X['ly']=V[:,7]; X['caplen']=p.txt.str.len(); X['dow']=(X.d+5)%7
    # sound popularity in the panel over the previous 7 days
    m=p[['music_id','d']].dropna().groupby(['music_id','d']).size().reset_index(name='n'); c=duckdb.connect(); c.register('m',m); c.register('x',X[['video_id','music_id','d']])
    X=X.merge(c.sql("select x.video_id,coalesce(sum(m.n),0) snd7 from x left join m on m.music_id=x.music_id and m.d<x.d and m.d>=x.d-7 group by 1").df(),on='video_id',how='left').drop(columns='music_id')
    X=X[X.usual.notna()&X.ly.notna()]; X['date']=pd.Timestamp('2024-06-01')+pd.to_timedelta(X.d,unit='D'); X.to_parquet('features.parquet'); print(X.shape,round(time.time()-t0))
