"""Language model baseline: blind guesses by Claude Opus 5.6 on 200 later posts, from caption, date, followers and the same 10 earlier results."""
import numpy as np,pandas as pd,json
s=pd.read_pickle('results/llm_sample.pkl'); g=np.array(open('results/llm_guesses.txt').read().split(),float); assert len(g)==len(s)==200
e=pd.DataFrame({'model':(s.t-s.mid).abs(),'llm':(s.ly-np.log1p(g)).abs(),'median':s.t.abs(),'average':(s.t-s.avg10).abs()}); r=np.random.default_rng(0)
R={'n':200,'llm_name':'Claude Opus 5.6'}; 
for n,x in (('all',e),('seen',e[~s.un.values]),('unseen',e[s.un.values])):
    B=[(lambda z:(z.llm-z.model).mean())(x.iloc[r.integers(0,len(x),len(x))]) for _ in range(1000)]; R[n]={**x.mean().round(4).to_dict(),'gain_vs_llm_ci':np.quantile(B,[.025,.975]).round(4).tolist()}
json.dump(R,open('results/llm.json','w'),indent=1); print(R)
pd.DataFrame({'post':range(200),'guess_views':g.astype(int),'model_views':np.expm1(s.usual+s.mid).round().astype(int),'usual_views':np.expm1(s.usual).round().astype(int),'actual_views':np.expm1(s.ly).round().astype(int),'unseen_creator':s.un}).to_csv('results/llm_guesses.csv',index=False)
