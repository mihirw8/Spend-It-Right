"""Campaign Auditor: three checks on a creator's own history (burst, gap, off-topic), plus follower jumps.
Each check is turned into a percentile against ordinary creators, so scores are comparable. Flags mean 'check this', not 'fake'."""
import numpy as np,pandas as pd,pickle,json
def checks(d,y,E,fd=None,fc=None):
    o=dict(burst=0.,gap=0.,drift=0.,jump=0.); info={}; n=len(d)
    if n<12: return o,info
    ok=~np.isnan(y); dy,yy=d[ok],y[ok]
    if len(yy)>=12:
        med=np.median(yy); sd=max(.25,1.4826*np.median(np.abs(yy-med)))
        cs=np.r_[0,np.cumsum(np.clip(yy-med,-3,3))]; i=np.arange(len(dy)); j=np.searchsorted(dy,dy+14,'left'); k=j-i; g=k>=2
        m=(cs[j]-cs[i])/k; s=np.where(g,m*np.sqrt(np.minimum(k,10))/sd*(m>.7),0)
        # a real burst lifts the whole window: use the window's lower quartile too
        b=int(np.argmax(s)); best=0
        for q in np.argsort(-s)[:6]:
            w=yy[q:j[q]]; out=np.r_[yy[max(0,q-20):q],yy[j[q]:j[q]+20]]
            if len(out)<5: continue
            lift=np.quantile(w,.3)-np.median(out); v=max(0,lift)*np.sqrt(min(len(w),8))/sd
            if v>best: best=v; info['burst']={'times':round(float(np.exp(np.median(w)-np.median(out))),1),'posts':int(len(w)),'from_day':int(dy[q])}
        o['burst']=float(best)
    gp=np.diff(d); k=int(np.argmax(gp)); rate=n/max(1,(d[-1]-d[0])-gp[k]); o['gap']=float(gp[k]*rate/np.sqrt(1+gp[k]*rate*.15)*(gp[k]/max(1,d[-1]-d[0]))**.5); info['gap']={'days':int(gp[k]),'from_day':int(d[k])}
    if n>=20:
        H=E[:-5]; c=H.mean(0); c/=np.linalg.norm(c)+1e-9; sims=H@c; cs=np.r_[0,np.cumsum(sims)]; r5=(cs[5:]-cs[:-5])/5; now=(E[-5:]@c).mean(); 
        knn=np.sort(E[-5:]@H[-60:].T,1)[:,-3:].mean(); self=np.sort((H[-25:]@H[-60:].T)-2*np.eye(len(H[-25:]),len(H[-60:]),max(0,len(H[-60:])-len(H[-25:]))),1)[:,-3:].mean()
        o['drift']=float(max(0,(np.median(r5)-now)/(r5.std()+.05))+4*max(0,self-knn)); info['drift']={}
    if fd is not None and len(fd)>20:
        lf=np.log1p(fc); df=np.diff(lf)/np.maximum(1,np.diff(fd))**.5; s=1.4826*np.median(np.abs(df-np.median(df)))+.003; k=int(np.argmax(df)); o['jump']=float(df[k]/s*(df[k]>.05)); info['jump']={'percent':round(float(np.expm1(lf[k+1]-lf[k])*100)),'day':int(fd[k+1])}
    return o,info
NAMES=('burst','gap','drift')
def score(o,ref,names=NAMES):
    """Rarity among ordinary creators: -log10 of the share with an equal or larger value."""
    return {k:float(-np.log10((1+np.sum(ref[k]>=o[k]))/(1+len(ref[k])))) if o[k]>0 else 0. for k in names}
def jump_rule(d,y):
    y=y[~np.isnan(y)]; r=[]
    for i in range(10,len(y)-1):
        u=np.median(y[i-10:i]); r.append(min(y[i],y[i+1])-u)
    return max(r) if r else -9
def plant(H,i,kind,rng,pool):
    d,y,E=(z.copy() for z in H[i])
    if kind=='burst':
        for _ in range(50):
            s=rng.integers(d[0],max(d[0]+1,d[-1]-13)); m=(d>=s)&(d<s+14)
            if m.sum()>=2: break
        y[m]+=np.log(5)
    elif kind=='gap':
        L=(d[-1]-d[0])/3; s=rng.uniform(d[0]+1,d[-1]-L-1); k=~((d>s)&(d<s+L)); d,y,E=d[k],y[k],E[k]
    else:
        c=E.mean(0); far=sorted(rng.choice(pool,30,replace=False),key=lambda j:c@H[j][2].mean(0))[:10]; o=H[rng.choice(far)]; E[-5:]=o[2][-5:]; y[-5:]=o[1][-5:]
    return d,y,E
if __name__=='__main__':
    p,V,f,E,_=pickle.load(open('cache.pkl','rb')); cut=(np.datetime64('2025-01-13')-np.datetime64('2024-06-01')).astype(int)
    m=(p.d.values<cut); q=p[m]; en=q.groupby('a').en.mean(); B=q.groupby('a').indices; iv=np.where(m)[0]; H={}
    for a,i in B.items():
        if len(i)>=20 and en[a]>.5: r=iv[i]; H[a]=(p.d.values[r],V[r,7].astype(float),E[r])
    A=np.array(sorted(H)); rng=np.random.default_rng(5); rng.shuffle(A); dev,test=A[:len(A)//2],A[len(A)//2:]; print(len(dev),len(test))
    ref=pd.DataFrame([checks(*H[a])[0] for a in dev]); ref={k:ref[k].values for k in ref}
    def trial(pool,seed,n=20):
        r=np.random.default_rng(seed); o=[]
        for _ in range(n):
            s=r.choice(pool,50,replace=False); k=dict(zip(s[:10],['burst']*3+['gap']*3+['drift']*4)); S=[];J=[]
            for a in s:
                h=plant(H,a,k[a],r,pool) if a in k else H[a]; S.append(max(score(checks(*h)[0],ref).values())); J.append(jump_rule(h[0],h[1]))
            t=set(s[np.argsort(-np.array(S))[:10]]); u=set(s[np.argsort(-np.array(J))[:10]]); o.append([len(t&set(k))]+[sum(a in t for a in k if k[a]==z) for z in('burst','gap','drift')]+[len(u&set(k))]+[sum(a in u for a in k if k[a]==z) for z in('burst','gap','drift')])
        return np.mean(o,0)
    print('dev',trial(dev,1)); z=trial(test,99); R=dict(zip(['caught','burst_of_3','gap_of_3','offtopic_of_4','rule_caught','rule_burst','rule_gap','rule_offtopic'],z.tolist())); json.dump({**R,'planted':10,'draws':20},open('results/auditor.json','w'),indent=1); print('TEST',R); pickle.dump(ref,open('models/auditor_ref.pkl','wb'))
