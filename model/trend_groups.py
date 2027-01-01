"""Four-week growth forecast for the 28 manager-facing topics, used by the planner and the app."""
from paths import DATA as D
import numpy as np,pandas as pd,pickle,json
from spendright.topics import TOPICS
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
p=pickle.load(open('cache.pkl','rb'))[0]; p=p[p.en==1]; T=list(TOPICS); day=lambda s:(np.datetime64(s)-np.datetime64('2024-06-01')).astype(int)
C=np.stack([np.bincount(p.d[p['t_'+t]==1],minlength=300) for t in T]).cumsum(1); N=np.bincount(p.d,minlength=300).cumsum()
W=lambda A,t,a,b:A[...,t-a-1]-A[...,t-b-1]
def rows(t):
    w=np.stack([W(C,t,7*i,7*i+7)/max(1,W(N,t,7*i,7*i+7)) for i in range(8)],1)+1e-5; l=np.log(w); m=l[:,:4].mean(1,keepdims=True); return np.c_[l[:,0:1]-m,l[:,:2].mean(1,keepdims=True)-m,m-l[:,4:].mean(1,keepdims=True),l[:,:4].std(1,keepdims=True)]
# growth of a topic's share of all posts, so platform-wide dips (holidays, missing days) do not look like trends
def truth(t): a=(C[:,t+27]-C[:,t-1])/(N[t+27]-N[t-1]); b=W(C,t,0,28)/W(N,t,0,28); return np.log((a+1e-5)/(b+1e-5))
def forecast(t):
    past=range(70,t-27,7); X=np.concatenate([rows(s) for s in past]); y=np.concatenate([truth(s) for s in past]); m=make_pipeline(StandardScaler(),RidgeCV(np.logspace(-1,3,9))).fit(X,y); r=y-m.predict(X); return m.predict(rows(t)),float(np.quantile(np.abs(r),.8))
if __name__=='__main__':
    R={}
    for n,(a,b) in dict(tune=('2024-10-07','2024-12-09'),test=('2025-01-13','2025-02-10')).items():
        e=[];c=[];z=[]
        for t in range(day(a),day(b)+1,7): f,_=forecast(t); y=truth(t); e.append(np.abs(y-f).mean()); z.append(np.abs(y).mean()); c.append(np.abs(y-rows(t)[:,2]).mean())
        R[n]=dict(forecast_error=np.mean(e),no_change_error=np.mean(z),repeat_last_month_error=np.mean(c))
    print(json.dumps(R,default=lambda x:round(float(x),4))); json.dump(R,open('results/trend_groups.json','w'),indent=1,default=float)
    pd.concat([pd.DataFrame({'t':t,'topic':T,'g':np.exp(forecast(t)[0])}) for t in range(day('2024-10-07'),day('2025-02-10')+1,7)]).to_parquet('group_growth.parquet')
