"""Do posts that use a rising hashtag get more views? Same creator, same four weeks, posts with a top-10% forecast hashtag against their other posts.
It does not, on Oct-Dec or Jan-Mar, so Trend Scout advises what to make and never moves money."""
import numpy as np,pandas as pd,pickle,json,trend_tags as G
from trend import day
G.setup(); p=G.p; p['y']=pickle.load(open('cache.pkl','rb'))[1][:,7]; r=np.random.default_rng(0); R={}
for k,(a,b) in dict(tune=('2024-10-07','2024-12-09'),test=('2025-01-13','2025-02-10')).items():
    P=[]
    for t in range(day(a),day(b)+1,7):
        x=G.table(t,False); q=G.vt[(G.vt.d>=t)&(G.vt.d<t+28)].merge(x[['pct']],left_on='h',right_index=True); s=q.groupby('video_id').pct.agg(['max','size']).reset_index(); z=p[(p.d>=t)&(p.d<t+28)&(p.en==1)&p.y.notna()].merge(s,on='video_id'); z['g']=z.a+'_'+str(t); P.append(z)
    P=pd.concat(P); P['hi']=(P['max']>=.9)*1.; C=['hi','nh','size']+G.TC; W=P[C+['y']].astype(float)-P.groupby('g')[C+['y']].transform('mean'); X=W[C].values; Y=W.y.values
    u,i=np.unique(P.a,return_inverse=True); XX=np.zeros((len(u),len(C),len(C))); XY=np.zeros((len(u),len(C))); np.add.at(XY,i,X*Y[:,None]); [np.add.at(XX[:,j],i,X*X[:,[j]]) for j in range(len(C))]
    f=lambda w:np.linalg.solve(np.tensordot(w,XX,1)+1e-9*np.eye(len(C)),w@XY)[0]; B=[f(r.multinomial(len(u),np.ones(len(u))/len(u))) for _ in range(300)]; R[k]={'extra_views':float(np.expm1(f(np.ones(len(u))))),'ci':np.expm1(np.quantile(B,[.025,.975])).round(3).tolist(),'posts':len(P)}
print(R); json.dump(R,open('results/trend_views.json','w'),indent=1)
