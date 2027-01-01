"""Forecasts the next post of each October 2026 creator, before its caption exists, and checks that way of forecasting on their real October posts.
Run after test_recent.py. The output with names goes to data/ (ignored by Git) and is for private use on one computer. Only the scores, results/recent_next.json, are public."""
from test_recent import *
POST=['hr','duration','nh','en','own_sound','caplen','dow']; TP=['t_'+t for t in TOPICS]
def typical(p,E,Q,k_last):
    """p: all posts. Q: rows (a, d). Every input describing the post itself is replaced by what the creator usually does in matured earlier posts."""
    W=np.full((len(p),8),np.nan,np.float32); W[:,7]=np.log1p(p.y); p=p.assign(caplen=p.txt.str.len(),dow=(p.d+5)%7); B=p.groupby('a',sort=False).indices; out=[]
    PV=p[POST].fillna(15).to_numpy(float); TV=p[TP].to_numpy(float)
    for a,q in Q.groupby('a',sort=False):
        i=B[a]; d=p.d.values[i]; qd=q.d.values; qe=[];qu=[];qo=[];ex=[]
        for t in qd:
            h=i[:np.searchsorted(d,t-8,'right')][-60:]; c=E[h].mean(0); c=c/(np.linalg.norm(c)+1e-9); m=np.median(PV[h],0) if len(h) else np.full(len(POST),np.nan); qe.append(c);qu.append(m[1]);qo.append(m[4]); ex.append(np.r_[m,(TV[h].mean(0)>=.5) if len(h) else np.zeros(len(TP)),c[:16]])
        g=dict(i=np.arange(len(q)),d=d,V=W[i],E=E[i],lk=p.lk.values[i],cm=p.cm.values[i],sh=p.sh.values[i],dur=p.duration.fillna(15).values[i],own=p.own_sound.fillna(0).values[i],fd=np.array([]),fc=np.array([]),qd=qd,qE=np.array(qe),qdur=np.array(qu),qown=np.array(qo))
        o=pd.DataFrame(Fe.one(g)[1],columns=Fe.COLS,index=q.index)
        if k_last: o['gap']=np.median(np.diff(d)[-20:]); o['k28']=(d>=d[-1]-27).sum()
        o[POST+TP+[f'e{j}' for j in range(16)]]=np.array(ex); out.append(o)
    X=pd.concat(out).loc[Q.index]; X['snd7']=0
    for c in REL: X[c]-=X.usual
    return X
def forecast(X,M,F,cfg):
    mid,lo,hi=(M[k].predict(X[F]) for k in('mid','lo','hi')); w=pd.Series(np.digitize(X.sd20,cfg['edges'])).map({int(k):v for k,v in cfg['widen'].items()}).values; v=lambda z:np.expm1(z+X.usual).clip(0)
    return pd.DataFrame(dict(a=X.a,low=v(np.minimum(lo,mid)-w),mid=v(mid),high=v(np.maximum(hi,mid)+w),usual=np.expm1(X.usual),avg=np.expm1(X.usual+X.avg10)),index=X.index)
if __name__=='__main__':
    old,_,_,Eold,Fe.CURVE=pickle.load(open('cache.pkl','rb')); p=load(); E=text(p,old.txt,Eold,old.d.values<(np.datetime64(Fe.TRAIN_END)-Fe.EPOCH).astype(int)); M,F=pickle.load(open('models/intel_post.pkl','rb')); cfg=json.load(open('results/intel.json'))['config']
    Z=pd.read_parquet('results/recent_scored.parquet'); te=p.loc[Z.index]; X=typical(p,E,te[['a','d']],False); X['a']=te.a; f=forecast(X,M,F,cfg); ly=np.log1p(te.y); S=pd.DataFrame(dict(a=te.a,m=(ly-np.log1p(f.mid)).abs(),b=(ly-np.log1p(f.usual)).abs(),v=(ly-np.log1p(f.avg)).abs()))
    S['in']=(te.y>=f.low-.5)&(te.y<=f.high+.5); S['above']=te.y>f.high+.5; R=summary(S); json.dump(R,open('results/recent_next.json','w'),indent=1,default=float); print(json.dumps(R,default=lambda x:round(float(x),4)))
    L=p[p.a.isin(set(Z.a))].groupby('a').tail(1)[['a','d']].copy(); L['d']+=9; X=typical(p,E,L,True); X['a']=L.a; n=forecast(X,M,F,cfg); print(len(n),n.mid.isna().sum())
    f['y']=te.y; f['d']=te.d; f['video']=te.video_id; f.to_parquet('data/recent_post_forecasts.parquet'); n.to_parquet('data/recent_next.parquet')
    sh=p[p.a.isin(set(Z.a))].groupby('a')[TP].mean(); sh.to_parquet('data/recent_topics.parquet')
