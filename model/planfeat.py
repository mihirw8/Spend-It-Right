"""Planning-date features: what we know about a creator on a Monday, for a post on a given topic whose caption does not exist yet."""
from paths import DATA as D
import features as Fe,numpy as np,pandas as pd,pickle
from multiprocessing import Pool
from spendright.topics import TOPICS
T=list(TOPICS); day=lambda s:(np.datetime64(s)-np.datetime64('2024-06-01')).astype(int)
def jobs(mode):
    p,V,f,E,Fe.CURVE=pickle.load(open('cache.pkl','rb')); TM=p[[f't_{t}' for t in T]].values.astype(bool); b=p.groupby('a',sort=False).indices; fg=f.groupby('a').indices; out=[]; meta=[]
    plans=np.arange(day('2024-08-05'),day('2025-02-10')+1,7) if mode=='panel' else np.array([day('2025-01-13')])
    d=p.d.values; dur=p.duration.fillna(15).values; n0=0
    for a,i in b.items():
        di=d[i]; qs=[]
        for t in plans:
            k=np.searchsorted(di,t,'left'); mat=np.searchsorted(di,t-8,'right')
            if mat<10 or k-np.searchsorted(di,t-28,'left')<3: continue
            H=i[max(0,mat-60):mat]; cnt=TM[H].sum(0)
            if mode=='panel':
                e=np.searchsorted(di,t+28,'left'); nx=[(j-k+1,i[j]) for j in range(k,min(e,k+3))]; its=[]
                for r,j in nx: its.append((r,-1,V[j,7]))   # the next post's real topic is unknown on the plan date, so it is never used
                its+=[(r,-1,-1.) for r in range(len(nx)+1,4)]   # bought but never published: ly=-1
            else: its=[(0,-1,np.nan)]
            for r,z,ly in its:
                S=H if z<0 else H[TM[H,z]]; c=E[S].mean(0); c=c/(np.linalg.norm(c)+1e-9); qs.append((t,c,np.median(dur[S]))); meta.append((a,t,r,z,ly,len(S),k-np.searchsorted(di,t-28,'left'),p.en.values[H].mean()))
        if qs:
            q=fg.get(a,[]); m=len(qs); out.append(dict(i=np.arange(n0,n0+m),d=di,V=V[i],E=E[i],lk=p.lk.values[i],cm=p.cm.values[i],sh=p.sh.values[i],dur=dur[i],own=p.own_sound.fillna(0).values[i],fd=f.d.values[q],fc=f.fc.to_numpy(float)[q],qd=np.array([x[0] for x in qs]),qE=np.array([x[1] for x in qs]),qdur=np.array([x[2] for x in qs]),qown=np.full(m,2.)) ); n0+=m
    return out,pd.DataFrame(meta,columns='a t rank topic ly n_topic posts28 en'.split())
def build(mode):
    J,M=jobs(mode); O=np.full((len(M),len(Fe.COLS)),np.nan,np.float32)
    with Pool(4) as P:
        for i,o in P.imap_unordered(Fe.one,J,chunksize=20): O[i]=o
    X=pd.concat([M,pd.DataFrame(O,columns=Fe.COLS)],axis=1).drop(columns=['own_res','same_day']); 
    X=X[X.usual.notna()]; X.to_parquet(f'plan_{mode}.parquet'); print(mode,X.shape)
if __name__=='__main__':
    for m in('panel','demo'): build(m)
