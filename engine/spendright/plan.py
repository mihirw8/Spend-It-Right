"""Planner: turns creator predictions + a structured brief into a spending plan.
Standard library only. Every number returned comes from the data file or from arithmetic on it.
Prices are SIMULATED. Public functions: load, make_plan, why_not, compare."""
import json, math, random, copy
DEFAULT_BRIEF={'budget':1_000_000,'topics':{},'avoid':[],'min_creators':4,'max_mega':2,'max_posts':2,'max_share':0.35,
  'min_fit':0.15,'include':[],'exclude':[],'max_price':None,'agents':{'trend':True,'intel':True,'auditor':True}}
MEGA_PRICE=300_000
def load(path):
    with open(path) as f: return json.load(f)
def _brief(b):
    o=copy.deepcopy(DEFAULT_BRIEF); ag={**o['agents'],**(b or {}).get('agents',{})}; o.update(b or {}); o['agents']=ag
    if not isinstance(o['budget'],(int,float)) or not math.isfinite(o['budget']) or o['budget']<=0: raise ValueError('budget must be a positive number of rupees')
    return o
def fit(c,topics):
    """Share of the creator's recent posts on the brief's topics, weighted by importance (0 to 1)."""
    if not topics: return 1.0
    m=max(topics.values()) or 1
    return min(1.0,sum(w/m*c['topics'].get(t,0) for t,w in topics.items()))
def _trend(c,topics,trends):
    ts={t:c['topics'].get(t,0)*w for t,w in (topics or dict.fromkeys(c['topics'],1)).items() if t in trends}
    s=sum(ts.values())
    return sum(trends[t]['growth']*v for t,v in ts.items())/s if s else 1.0
def evaluate(data,brief):
    """Each agent's view of each creator, and what it does to the creator's planning value."""
    tr={t['id']:t for t in data['trends']}; W=data['meta'].get('weights',{'trend':0.25,'audit':0.5}); out=[]
    for c in data['creators']:
        ag=brief['agents']; f=fit(c,brief['topics']); base=c['pred']['avg'] if ag['intel'] else c['usual_avg']
        g=_trend(c,brief['topics'],tr); tm=max(.8,min(1.25,g))**W['trend'] if ag['trend'] else 1.0
        au=c['audit'] if ag['auditor'] else {'status':'clear','score':0,'flags':[]}
        am=1-W['audit']*au['score'] if au['status']!='clear' else 1.0
        bad=[r for r in brief['avoid'] if c['risks'].get(r,0)>=data['meta'].get('risk_share',0.1)] if ag['auditor'] else []
        status='excluded' if bad or c['id'] in brief['exclude'] else 'off_brief' if f<brief['min_fit'] and c['id'] not in brief['include'] else 'pilot' if au['status']=='check' else 'ok'
        if brief['max_price'] and c['price']>brief['max_price'] and status!='excluded' and c['id'] not in brief['include']: status='over_price'
        v=base*tm*am
        out.append({'c':c,'fit':f,'growth':g,'trend_mult':tm,'audit_mult':am,'value':v,'ratio':v/c['price'],'status':status,'risk_hits':bad,'audit':au})
    return out
def _allocate(ev,b):
    left=b['budget']; cap=b['max_share']*b['budget']; picks=[]; mega=0; held=0
    order=sorted([e for e in ev if e['status'] in('ok','pilot')],key=lambda e:(e['c']['id'] not in b['include'],-e['ratio'],e['c']['id']))
    for e in order:
        p=e['c']['price']; big=p>=MEGA_PRICE
        if big and mega>=b['max_mega']: e['lost']='mega_limit'; continue
        n=0
        while n<b['max_posts'] and (n+1)*p<=cap and p<=left and (n+1)*p+held*0<=b['budget']: n+=1; left-=p
        if not n: e['lost']='share_limit' if p>cap else 'budget'; continue
        if big: mega+=1
        # disagreement rule: suspicious numbers -> one pilot post, the second post's money is held until the checkpoint
        h=(n-1)*p if e['status']=='pilot' else 0
        picks.append({'e':e,'posts':1 if e['status']=='pilot' else n,'held':h}); held+=h
    return picks,left
def _simulate(picks,n=2000,seed=7):
    r=random.Random(seed); S=[0.0]*n
    for k in picks:
        p=k['e']['c']['pred']; lo=max(1e-9,math.log1p(p['mid'])-math.log1p(p['low']))/1.2816; hi=max(1e-9,math.log1p(p['high'])-math.log1p(p['mid']))/1.2816; d=[]
        for _ in range(n):
            s=r.gauss(0,1); t=0
            for _ in range(k['posts']): z=.6*s+.8*r.gauss(0,1); t+=(p['mid']+1)*math.exp(min(z*(hi if z>0 else lo),8))-1
            d.append(t)
        m=sum(d)/n; f=p['avg']*k['posts']/m if m>0 else 1
        for i in range(n): S[i]+=d[i]*f
    S.sort(); return S
def make_plan(data,brief,_light=False):
    b=_brief(brief); ev=evaluate(data,b); picks,left=_allocate(ev,b); rows=[]
    for k in picks:
        e,c=k['e'],k['e']['c']; p=c['pred']
        rows.append({'id':c['id'],'decision':'pilot' if e['status']=='pilot' else 'back','posts':k['posts'],'price_per_post':c['price'],'amount':k['posts']*c['price'],'held':k['held'],
          'followers':c['followers'],'expected_views':round(p['avg']*k['posts']),'per_post':p,'usual':c['usual'],'vs_usual':round(p['mid']/c['usual'],2) if c['usual'] else None,
          'fit':round(e['fit'],2),'topic_growth':round(e['growth'],2),'audit':e['audit'],'views_per_rupee':round(p['avg']/c['price'],2),'reasons':_reasons(e,data),
          'checkpoint':{'day':7,'if_views_below':p['low'],'then':'move_held_money' if k['held'] else 'stop_next_post'}})
    spent=sum(r['amount'] for r in rows); held=sum(r['held'] for r in rows)
    out={'brief':b,'plan_date':data['meta']['plan_date'],'picks':rows,'totals':{'budget':b['budget'],'spent':spent,'held':held,'unspent':b['budget']-spent-held,'creators':len(rows),'posts':sum(r['posts'] for r in rows),
         'expected_views':sum(r['expected_views'] for r in rows)},'simulated_prices':True,
         'warnings':[w for w in (['fewer_than_min_creators'] if len(rows)<b['min_creators'] else [])+(['no_creator_fits'] if not rows else [])]}
    if _light: return out
    S=_simulate(picks) if picks else [0]; q=lambda a:round(S[int(a*(len(S)-1))])
    out['totals'].update(low=q(.1),high=q(.9))
    got={r['id'] for r in rows}
    rej=sorted([e for e in ev if e['c']['id'] not in got and e['status'] in('ok','pilot','excluded','over_price') and e['fit']>=b['min_fit']],key=lambda e:-e['ratio'])[:12]
    out['rejected']=[{'id':e['c']['id'],'reason':e.get('lost') or ('avoid:'+','.join(e['risk_hits']) if e['risk_hits'] else e['status']),'price_per_post':e['c']['price'],'per_post':e['c']['pred'],'views_per_rupee':round(e['c']['pred']['avg']/e['c']['price'],2),'fit':round(e['fit'],2),'audit':e['audit']} for e in rej]
    out['agent_effect']={a:_effect(data,b,out,a) for a in('trend','intel','auditor')}
    return out
def _effect(data,b,full,a):
    """What the plan would be without one agent: names and rupees that move."""
    nb={**b,'agents':{**b['agents'],a:False}}; o=make_plan(data,nb,True); d=compare(o,full)
    return {'creators_added_by_agent':d['added'],'creators_removed_by_agent':d['removed'],'money_moved':d['money_moved']}
def compare(old,new):
    A={r['id']:r for r in old['picks']}; B={r['id']:r for r in new['picks']}
    ch=[{'id':i,'from':A[i]['amount'],'to':B[i]['amount']} for i in A if i in B and (A[i]['amount'],A[i]['held'])!=(B[i]['amount'],B[i]['held'])]
    mv=sum(abs(B.get(i,{'amount':0})['amount']-A.get(i,{'amount':0})['amount']) for i in {*A,*B})
    return {'added':[i for i in B if i not in A],'removed':[i for i in A if i not in B],'changed':ch,'money_moved':mv,'expected_views_change':new['totals']['expected_views']-old['totals']['expected_views'],'spent_change':new['totals']['spent']-old['totals']['spent']}
def why_not(data,brief,cid,current=None):
    """Force a creator in, re-plan, and report the trade."""
    b=_brief(brief); cur=current or make_plan(data,b); e=next((x for x in evaluate(data,b) if x['c']['id']==cid),None)
    if e is None: return {'id':cid,'status':'unknown_creator'}
    if any(r['id']==cid for r in cur['picks']): return {'id':cid,'status':'already_in_plan'}
    _allocate(ev:=evaluate(data,b),b); lost=next((x.get('lost') for x in ev if x['c']['id']==cid),None)
    f=make_plan(data,{**b,'include':[*b['include'],cid],'exclude':[x for x in b['exclude'] if x!=cid]}); cut=min((r['views_per_rupee'] for r in cur['picks']),default=None)
    return {'id':cid,'status':'excluded' if e['risk_hits'] else e['status'],'reason':('avoid:'+','.join(e['risk_hits'])) if e['risk_hits'] else lost or e['status'],'fit':round(e['fit'],2),'per_post':e['c']['pred'],'usual':e['c']['usual'],'price_per_post':e['c']['price'],
      'views_per_rupee':round(e['c']['pred']['avg']/e['c']['price'],2),'lowest_in_plan':cut,'audit':e['audit'],'forced_plan':None if e['risk_hits'] else f,'difference':None if e['risk_hits'] else compare(cur,f)}
def _reasons(e,data):
    c=e['c'];p=c['pred'];R=[]
    def add(code,agent,**v): R.append({'code':code,'agent':agent,'values':v})
    add('value','intel',expected_views_per_post=p['avg'],price=c['price'])
    if c['usual'] and p['mid']/c['usual']>=1.1: add('above_usual','intel',mid=p['mid'],usual=c['usual'])
    if c['usual'] and p['mid']/c['usual']<=.9: add('below_usual','intel',mid=p['mid'],usual=c['usual'])
    if e['growth']>=1.1: add('topic_growing','trend',growth=round(e['growth'],2))
    if e['growth']<=.9: add('topic_cooling','trend',growth=round(e['growth'],2))
    if (p['high']+1)/(p['low']+1)>=15 or c['history_posts']<15: add('unsure','intel',low=p['low'],high=p['high'],history_posts=c['history_posts'])
    for f in e['audit']['flags']: add('flag_'+f['code'],'auditor',**f.get('values',{}))
    return R
