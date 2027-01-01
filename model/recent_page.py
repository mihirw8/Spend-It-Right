"""Builds the private page with names from recent_next.py. Usage: python recent_page.py OUTPUT.html. Never commit, host or submit the output."""
from paths import DATA as D
import duckdb,json,os,re,sys,numpy as np,pandas as pd
from spendright.topics import TOPICS
out=os.path.abspath(sys.argv[1]); repo=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); assert os.path.commonpath([out,repo])!=repo,'Save it outside the repository: it has real names in it.'
n=pd.read_parquet(D+'recent_next.parquet'); f=pd.read_parquet(D+'recent_post_forecasts.parquet'); sh=pd.read_parquet(D+'recent_topics.parquet'); T=list(TOPICS)
who=duckdb.connect().sql(f"select author_id a,arg_max(author_nickname,scraped_timestamp) n,arg_max(username,scraped_timestamp) u,arg_max((author_stats::json->>'followerCount')::bigint,scraped_timestamp) f from '{D}recent.parquet' where scraped_timestamp>='2026-12-01' group by 1").df().set_index('a')
g=lambda v:int(round(float(v))); C=[]; al=np.random.default_rng().permutation(len(n))+1; G=dict(list(f.groupby('a')))
for i,r in zip(al,n.to_dict('records')):
    w=who.loc[r['a']]; x=G[r['a']].sort_values('d',ascending=False); s=sh.loc[r['a']].values; t=[int(j) for j in np.argsort(-s) if s[j]>=.15][:3]
    C.append(dict(i=int(i),n=re.sub(r'\+?\d[\d\s-]{7,}\d','[number]',str(w.n)).strip() or w.u,u=w.u,f=int(w.f),t=t,p=[g(r[k]) for k in('low','mid','high','usual')],o=[[(pd.Timestamp('2024-06-01')+pd.Timedelta(days=int(z.d))).day,g(z.low),g(z.mid),g(z.high),int(z.y),int(z.low-.5<=z.y<=z.high+.5)] for z in x.itertuples()]))
J=json.dumps(dict(topics=[TOPICS[t][0][:1].upper()+TOPICS[t][0][1:] for t in T],c=C),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
open(out,'w',encoding='utf-8').write(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'recent_page.html'),encoding='utf-8').read().replace('__DATA__',J)); print(len(C),'creators',sum(len(c['o']) for c in C),'posts in range',sum(o[5] for c in C for o in c['o']),round(os.path.getsize(out)/1e6,1),'MB')
