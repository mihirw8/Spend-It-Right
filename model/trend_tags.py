"""Trend Scout in the plan: which rising hashtags to ask each creator for. `tune` looks at Oct-Dec plans, `test` runs Jan-Feb once.
Every suggestion is compared with what the creator would use anyway: their own most used hashtags on the brief."""
from paths import DATA as D
import numpy as np,pandas as pd,pickle,json,sys,re,duckdb,trend as H
from spendright.topics import TOPICS,RISKS,COMPILED
from policy import pool,BRIEF; from trend import day
ON_BRIEF=.3; RISING=.6; MIN_CREATORS=15     # at least 30% of a hashtag's posts are on the brief, and its forecast beats 60% of hashtags
# not for a brand to ask for: shops and rival brands, celebrities, teams, sensitive subjects, or words that say nothing
BLOCK=re.compile(r'ulta|sephora|target|walmart|amazon|shein|temu|tiktokshop|ttshop|costco|ikea|starbucks|dunkin|stanley|apple|iphone|samsung|nike|adidas|lululemon|disney|barbie|marvel|netflix|taylor|swift|eras|beyonce|drake|kpop|bts|blackpink|football|nfl|nba|depress|anxiety|covid|suicid|cancer|trauma|grief|rip$|divorce|lgbt|lesbian|gay|trans$|christian|jesus|god|bible|muslim|trump|biden|election|blackgirl|blackwoman|latina|review$|^fake$|^best$|^time$|weightloss|glp|ozempic|tymo|medicube|gopure|wavytalk|fenty|tarte|maybelline|elfcosmetics|rarebeauty|oqq|chipotle|pinterest|instagram|youtube|spotify|^bmw|tesla|^jeep|mustang|magickingdom|pixar|naruto|dbz|onepiece|timburton|smallbusinesscheck|neurodivergent|chronicpain|surgery|hospital|^(popular|back|fam|queen|waves|subscribe|algorithm|mens|yolo|true|hack|focus|model|chat|army|brat|hurt|pain|win|original|quality)$|minnesota|newjersey|washington|ohio|haitian')
def setup():
    global p,vt,IX,TV,d,TC
    first=H.h.groupby('h').a.nunique(); H.setup(first[first>=20].index,rolling=True)
    p=pickle.load(open('cache.pkl','rb'))[0]; p['video_id']=p.video_id.astype(str); TC=['t_'+k for k in TOPICS]; d=p.d.values; TV=p[TC].values.astype(float); IX=p.groupby('a').indices
    vt=duckdb.connect().sql(f"select distinct video_id::varchar video_id,t.hashtag_name h from (select video_id,unnest(hashtags) t from '{D}videos.parquet')").df(); vt=vt[vt.h.isin(H.M.index)].merge(p[['video_id','a','d']+TC],on='video_id')
def table(t,label=True):
    """Hashtags alive on day t: forecast growth against the typical hashtag, and the topics their posts are about. Uses posts before t only."""
    x=H.rows(t,label); x['p']=H.train(t)(x); x=x.set_index('h'); o=vt[(vt.d<t)&(vt.d>=t-56)]; x[TC]=o.groupby('h')[TC].mean().reindex(x.index).fillna(0); x['rel']=x.p/np.exp(np.log(x.p).mean()); x['pct']=x.p.rank(pct=True)
    x['safe']=[not(BLOCK.search(z) or any(COMPILED[k].search(z) for k in RISKS)) for z in x.index]; x['n_cr']=np.expm1(x.creators)
    return x
def used(t):
    """How often each creator used each hashtag in the previous 60 days."""
    return vt[(vt.d<t)&(vt.d>=t-60)].groupby(['a','h']).size().reset_index(name='n')
def on_brief(x,topics): return x[['t_'+k for k in topics]].sum(axis=1).values>=ON_BRIEF
def rising(x): return (x.pct.values>=RISING)&x.safe.values&(x.n_cr.values>=MIN_CREATORS-1e-6)
def picks(g,B=1e6):
    """The creators the planner would pay, before the Auditor: best expected views per rupee inside the limits."""
    pr=g.price.values; o=g['mean'].values/pr; q=[]; mega=0
    for i in np.argsort(-o,kind='stable'):
        if o[i]<1 or B<5e3: break
        if (g.fc[i]>=1e6 and mega>=2) or pr[i]>B: continue
        n=int(min(3,.35e6//pr[i],B//pr[i])); B-=n*pr[i]; q.append(g.a[i]); mega+=g.fc[i]>=1e6
    return q
def evaluate(split):
    r=np.random.default_rng(4); K=list(TOPICS); briefs=[BRIEF]+[[K[i] for i in r.choice(len(K),r.integers(1,5),replace=False)] for _ in range(80)]; R=[]; N=[]
    for g in pool(pd.read_parquet('plan_scored.parquet'),split):
        t=int(g.t[0]); x=table(t); pos={k:i for i,k in enumerate(x.index)}; gr=(np.log(x.g)-np.log(x.g).mean()).values; top=(x.g.rank(pct=True)>=.8).values; p_=x.p.values; mom=x.base.values; ri=rising(x); u=used(t); u=u[u.h.isin(pos)]; u=dict(tuple(u.groupby('a')))
        s=np.array([TV[(i:=IX[a])[(d[i]<t)&(d[i]>=t-60)]].mean(0) for a in g.a])
        for j,b in enumerate(briefs):
            m=np.minimum(1,s[:,[K.index(k) for k in b]].sum(1))>=.15
            if m.sum()<20: continue
            on=on_brief(x,b); fit_=lambda L,v,n:L[np.argsort(-v[L],kind='stable')][:n]; camp=fit_(np.where(on&ri)[0],p_,2); last=fit_(np.where(on&x.safe.values&(x.n_cr.values>=MIN_CREATORS-1e-6))[0],mom,2)
            for a in picks(g[m].reset_index(drop=True)):
                q=u.get(a); ids=np.array([pos[h] for h in q.h],int) if q is not None else np.array([],int); n=q.n.values if q is not None else np.array([]); w=on[ids]; ids,n=ids[w],n[w]
                own=fit_(ids[ri[ids]],p_,1); usual=ids[np.argsort(-n,kind='stable')][:len(own)+len(camp)]; N.append((j,len(own)>0,len(ids)>0))
                for nm,L in(('campaign hashtags',camp),('own rising hashtag',own),('Trend Scout',np.r_[camp,own]),("creator's most used",usual),("last month's fastest",last)): R+=[(t,j,nm,int(y),gr[y],top[y],x.index[y]) for y in L]
    return pd.DataFrame(R,columns='t brief rule tag log_growth top20 name'.split()),np.array(N)
def summary(R):
    f=lambda q:q.groupby(['brief','rule'])[['log_growth','top20']].mean().groupby('rule').mean(); a=f(R); tags=R.name.unique(); r=np.random.default_rng(0); B=[]
    G=R.groupby(['name','brief','rule'])[['log_growth','top20']].agg(['sum','size']); G.columns=['l','n','h','n2']; G=G.reset_index(); i=pd.Categorical(G.name,categories=tags).codes
    for _ in range(300):       # resample hashtags, because the same one is suggested in many plans
        w=r.multinomial(len(tags),np.ones(len(tags))/len(tags))[i]; z=G.assign(l=G.l*w,h=G.h*w,n=G.n*w).groupby(['brief','rule'])[['l','h','n']].sum(); z=z[z.n>0]; z=pd.DataFrame({'log_growth':z.l/z.n,'top20':z.h/z.n}).groupby('rule').mean(); z=z.log_growth; B.append([z.get('Trend Scout',np.nan)-z.get(k,np.nan) for k in("creator's most used","last month's fastest")])
    q=np.nanquantile(B,[.025,.975],axis=0)
    return {'faster_growth':{k:float(np.exp(v)-1) for k,v in a.log_growth.items()},'top_fifth':a.top20.to_dict(),'lead_over_most_used_ci':np.expm1(q[:,0]).round(3).tolist(),'lead_over_last_month_ci':np.expm1(q[:,1]).round(3).tolist()}
if __name__=='__main__':
    setup(); S={}
    for k in sys.argv[1:] or ['tune','test']:
        R,N=evaluate(k); S[k]={'all_briefs':summary(R),'sunscreen':summary(R[R.brief==0]),'by_date':R.groupby(['t','rule']).log_growth.mean().unstack()[['Trend Scout',"creator's most used"]].round(3).values.tolist(),'creators_with_own_rising_hashtag':float(N[:,1].mean())}; print(k,json.dumps(S[k],indent=1)); print({t:z.name.value_counts().index[:5].tolist() for t,z in R[(R.brief==0)&(R.rule=='campaign hashtags')].groupby('t')})
    if 'test' in S: json.dump(S,open('results/trend_tags.json','w'),indent=1)
