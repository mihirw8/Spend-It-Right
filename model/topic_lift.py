"""Does a creator's own record on a topic say something about the next post on it? Checked on tuning posts."""
from paths import DATA as D
import pickle,numpy as np
p,V,f,E,_=pickle.load(open('cache.pkl','rb')); from spendright.topics import TOPICS
T=p[['t_'+k for k in TOPICS]].values.astype(bool); y=V[:,7]; d=p.d.values; day=lambda s:(np.datetime64(s)-np.datetime64('2024-06-01')).astype(int); r=[]
for a,i in p.groupby('a').indices.items():
    for c in (day('2024-10-07'),day('2024-11-11')):
        h=i[(d[i]<=c-8)&(d[i]>c-98)&~np.isnan(y[i])][-60:]; n=i[(d[i]>=c)&(d[i]<c+28)&~np.isnan(y[i])][:10]
        if len(h)<15 or len(n)<3: continue
        u=np.median(y[h])
        for t in np.where(T[h].sum(0)>=3)[0]:
            k=h[T[h,t]]; q=n[T[n,t]]
            if len(q) and len(k)<len(h)*.8: r.append((len(k),y[k].mean()-y[h].mean(),y[q].mean()-u))
r=np.array(r); 
for K in (0,4,8,16,32): s=r[:,1]*r[:,0]/(r[:,0]+K); print('shrink',K,'slope',round(np.polyfit(s,r[:,2],1)[0],2),'corr',round(np.corrcoef(s,r[:,2])[0,1],3),'error',round(np.abs(r[:,2]-s).mean(),4),'no lift',round(np.abs(r[:,2]).mean(),4),len(r))
