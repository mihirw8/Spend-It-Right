"""Planner: turns creator predictions + a structured brief into a spending plan.
Standard library only. Every number returned comes from the data file or from arithmetic on it.
Prices are SIMULATED. Public functions: load, make_plan, why_not, compare."""
import json, math, copy
DEFAULT_BRIEF={'budget':1_000_000,'topics':{},'avoid':[],'min_creators':4,'max_mega':2,'max_posts':3,'max_share':0.35,
  'min_fit':0.15,'include':[],'exclude':[],'max_price':None,'min_followers':None,'max_followers':None,'min_value':0.7,'strategy':'views','min_return':None,'agents':{'trend':True,'intel':True,'auditor':True}}
MEGA_PRICE=300_000
# How creators are ranked. 'views' is the tested default and every published result uses it. The others change only the order, or how
# much a view may cost. They never lift a limit, an avoid rule or the Auditor's trial rule.
STRATEGIES={'views':'most planned views per rupee','steady':'highest low forecast per rupee','fit':'planned views per rupee times the square of topic fit','efficient':'most planned views per rupee, without creators who give under half the plan\'s average'}
def load(path):
    with open(path) as f: return json.load(f)
def _brief(b):
    o=copy.deepcopy(DEFAULT_BRIEF); ag={**o['agents'],**(b or {}).get('agents',{})}; o.update(b or {}); o['agents']=ag
    if not isinstance(o['budget'],(int,float)) or not math.isfinite(o['budget']) or o['budget']<=0: raise ValueError('budget must be a positive number of rupees')
    if o['strategy'] not in STRATEGIES: raise ValueError('unknown strategy')
    return o
def fit(c,topics):
    """Share of the creator's recent posts on the brief's topics, weighted by importance (0 to 1)."""
    if not topics: return 1.0
    m=max(topics.values()) or 1
    return min(1.0,sum(w/m*c['topics'].get(t,0) for t,w in topics.items()))
def post_topic(c,topics):
    """Which of the brief's topics this creator should post about, from their own record on it."""
    o=[(c['topic_record'].get(t,{'times':1})['times']*(.5+.5*w),t) for t,w in topics.items() if c['topics'].get(t,0)>0]
    return max(o)[1] if o else None
def _on_brief(g,topics): return not topics or sum(g['topics'].get(t,0) for t in topics)>=.3
def _tag(g,**k): return {'tag':g['tag'],'growth':g['growth'],**k}
def campaign_tags(data,topics,n=2):
    """Trend Scout's fastest-rising hashtags on the brief. growth is against the typical hashtag over the next four weeks."""
    return [_tag(g) for g in sorted((g for g in data.get('tags',[]) if g['rising'] and _on_brief(g,topics)),key=lambda g:-g['growth'])[:n]]
def ask_for(data,c,topics,trend=True):
    """What to ask this creator to make: the campaign's rising hashtags plus one rising hashtag they already use. Without Trend Scout: the ones they use most."""
    G=data.get('tags',[]); U=[(G[i],n) for i,n in c.get('tags',[]) if _on_brief(G[i],topics)]; most=[_tag(g,used=n) for g,n in sorted(U,key=lambda x:-x[1])[:3]]
    if not trend: return {'campaign':[],'own':None,'usual':most}
    camp=campaign_tags(data,topics); names={g['tag'] for g in camp}; own=sorted((x for x in U if x[0]['rising'] and x[0]['tag'] not in names),key=lambda x:-x[0]['growth'])
    return {'campaign':camp,'own':_tag(own[0][0],used=own[0][1]) if own else None,'usual':most}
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
        bad=[r for r in brief['avoid'] if c['risks'].get(r,0)>=data['meta'].get('risk_share',0.1)]   # the manager's rule, so it holds even with the Auditor switched off
        status='excluded' if bad or c['id'] in brief['exclude'] else 'off_brief' if f<brief['min_fit'] and c['id'] not in brief['include'] else 'pilot' if au['status']=='check' else 'ok'
        if brief['max_price'] and c['price']>brief['max_price'] and status!='excluded': status='over_price'   # a price limit also holds for creators the manager asked for
        if status!='excluded' and ((brief['max_followers'] and c['followers']>brief['max_followers']) or (brief['min_followers'] and c['followers']<brief['min_followers'])): status='followers'
        v=base*tm*am; rank=v if brief['strategy'] in('views','efficient') else c['pred']['low']*am if brief['strategy']=='steady' else v*f*f
        out.append({'c':c,'topic':post_topic(c,brief['topics']),'fit':f,'growth':g,'trend_mult':tm,'audit_mult':am,'value':v,'ratio':v/c['price'],'rank':rank/c['price'],'status':status,'risk_hits':bad,'audit':au})
    return out
def _allocate(ev,b):
    if b['strategy']=='efficient':   # first see what the plan would pay on average, then refuse anyone worth less than half of that
        base,_=_allocate(ev,{**b,'strategy':'views'}); paid=sum(k['posts']*k['e']['c']['price'] for k in base); got=sum(k['posts']*k['e']['value'] for k in base)
        for e in ev: e.pop('lost',None)
        b={**b,'strategy':'views','min_value':max(b['min_value'],got/paid/2 if paid else 0)}
    left=b['budget']; cap=b['max_share']*b['budget']; picks=[]; mega=0; held=0
    order=sorted([e for e in ev if e['status'] in('ok','pilot')],key=lambda e:(e['c']['id'] not in b['include'],-e['rank'],e['c']['id']))
    for e in order:
        p=e['c']['price']; big=p>=MEGA_PRICE
        if big and mega>=b['max_mega']: e['lost']='mega_limit'; continue
        if e['ratio']<b['min_value'] and e['c']['id'] not in b['include']: e['lost']='low_value'; continue
        if b['min_return'] and e['c']['pred']['avg']/p<b['min_return'] and e['c']['id'] not in b['include']: e['lost']='no_payback'; continue   # costs more than the manager's own figures say it brings back
        # disagreement rule: suspicious numbers -> one pilot post now, money for a second post held until the checkpoint
        n=0; top=min(2,b['max_posts']) if e['status']=='pilot' else b['max_posts']
        while n<top and (n+1)*p<=cap and p<=left: n+=1; left-=p
        if not n: e['lost']='share_limit' if p>cap else 'budget'; continue
        if big: mega+=1
        h=(n-1)*p if e['status']=='pilot' else 0
        picks.append({'e':e,'posts':1 if e['status']=='pilot' else n,'held':h}); held+=h
    return picks,left
def make_plan(data,brief,_light=False):
    b=_brief(brief); ev=evaluate(data,b); picks,left=_allocate(ev,b); rows=[]
    for k in picks:
        e,c=k['e'],k['e']['c']; p=c['pred']
        rows.append({'id':c['id'],'decision':'pilot' if e['status']=='pilot' else 'back','posts':k['posts'],'price_per_post':c['price'],'amount':k['posts']*c['price'],'held':k['held'],
          'followers':c['followers'],'expected_views':round(p['avg']*k['posts']),'per_post':p,'usual':c['usual'],'vs_usual':round(p['mid']/c['usual'],2) if c['usual'] else None,
          'fit':round(e['fit'],2),'post_topic':e['topic'],'ask_for':ask_for(data,c,b['topics'],b['agents']['trend']),'topic_growth':round(e['growth'],2),'audit':e['audit'],'views_per_rupee':round(p['avg']/c['price'],2),'reasons':_reasons(e,data),
          'checkpoint':{'day':7,'if_views_below':p['low'],'then':'move_held_money' if k['held'] else 'stop_next_post'}})
    spent=sum(r['amount'] for r in rows); held=sum(r['held'] for r in rows)
    out={'brief':b,'plan_date':data['meta']['plan_date'],'picks':rows,'totals':{'budget':b['budget'],'spent':spent,'held':held,'unspent':b['budget']-spent-held,'creators':len(rows),'posts':sum(r['posts'] for r in rows),
         'expected_views':sum(r['expected_views'] for r in rows)},'simulated_prices':True,
         'warnings':[w for w in (['fewer_than_min_creators'] if len(rows)<b['min_creators'] else [])+(['no_creator_fits'] if not rows else [])]}
    if _light: return out
    # 80% range measured on whole past plans (real total / expected total), not built from the creators' ranges
    k=data['meta'].get('strategy_ranges',{}).get(b['strategy']) or data['meta']['plan_range']; out['totals'].update(low=round(out['totals']['expected_views']*k['low']),high=round(out['totals']['expected_views']*k['high']))
    got={r['id'] for r in rows}; out['campaign_tags']=campaign_tags(data,b['topics']) if b['agents']['trend'] else []
    rej=sorted([e for e in ev if e['c']['id'] not in got and e['status'] in('ok','pilot','excluded','over_price','followers') and e['fit']>=b['min_fit']],key=lambda e:-e['rank'])[:12]
    out['rejected']=[{'id':e['c']['id'],'reason':e.get('lost') or ('avoid:'+','.join(e['risk_hits']) if e['risk_hits'] else e['status']),'price_per_post':e['c']['price'],'per_post':e['c']['pred'],'views_per_rupee':round(e['c']['pred']['avg']/e['c']['price'],2),'fit':round(e['fit'],2),'audit':e['audit']} for e in rej]
    out['agent_effect']={a:_effect(data,b,out,a) for a in('trend','intel','auditor')}
    return out
def _effect(data,b,full,a):
    """What the plan would be without one agent: names and rupees that move."""
    if a=='trend': return {'creators_added_by_agent':[],'creators_removed_by_agent':[],'money_moved':0,'creators_given_rising_tags':sum(bool(r['ask_for']['campaign'] or r['ask_for']['own']) for r in full['picks']),'hashtags':sorted({g['tag'] for r in full['picks'] for g in [*r['ask_for']['campaign'],*([r['ask_for']['own']] if r['ask_for']['own'] else [])]})}   # advises what to make; its forecasts do not raise views, so it never moves money
    nb={**b,'agents':{**b['agents'],a:False}}; o=make_plan(data,nb,True); d=compare(o,full)
    return {'creators_added_by_agent':d['added'],'creators_removed_by_agent':d['removed'],'money_moved':d['money_moved']}
def most_followed_plan(data,brief):
    """The usual way to choose: most followers first, one post each, then round again. Same pool, prices and limits."""
    b=_brief(brief); pool=sorted([e for e in evaluate(data,{**b,'agents':dict.fromkeys(b['agents'],False)}) if e['status']=='ok'],key=lambda e:(-e['c']['followers'],e['c']['id'])); left=b['budget']; n={}; mega=0
    for _ in range(b['max_posts']):
        for e in pool:
            c=e['c']; k=n.get(c['id'],0); p=c['price']; big=p>=MEGA_PRICE
            if p>left or (k+1)*p>b['max_share']*b['budget'] or (big and not k and mega>=b['max_mega']): continue
            mega+=big and not k; n[c['id']]=k+1; left-=p
    rows=[{'id':e['c']['id'],'decision':'back','posts':n[e['c']['id']],'price_per_post':e['c']['price'],'amount':n[e['c']['id']]*e['c']['price'],'held':0,'followers':e['c']['followers'],'expected_views':round(e['c']['pred']['avg']*n[e['c']['id']]),'per_post':e['c']['pred']} for e in pool if e['c']['id'] in n]
    return {'picks':rows,'totals':{'budget':b['budget'],'spent':b['budget']-left,'held':0,'unspent':left,'creators':len(rows),'posts':sum(n.values()),'expected_views':sum(r['expected_views'] for r in rows)},'simulated_prices':True}
def compare(old,new):
    A={r['id']:r for r in old['picks']}; B={r['id']:r for r in new['picks']}
    ch=[{'id':i,'from':A[i]['amount'],'to':B[i]['amount']} for i in A if i in B and (A[i]['amount'],A[i]['held'])!=(B[i]['amount'],B[i]['held'])]
    mv=sum(abs(B.get(i,{'amount':0})['amount']-A.get(i,{'amount':0})['amount']) for i in {*A,*B})
    return {'added':[i for i in B if i not in A],'removed':[i for i in A if i not in B],'changed':ch,'money_moved':mv,'expected_views_change':new['totals']['expected_views']-old['totals']['expected_views'],'spent_change':new['totals']['spent']-old['totals']['spent']}
def why_not(data,brief,cid,current=None):
    """Force a creator in, re-plan, and report the trade. If a limit still keeps them out, forced_plan and difference are None and reason names the limit."""
    b=_brief(brief); cur=current or make_plan(data,b); ev=evaluate(data,b); e=next((x for x in ev if x['c']['id']==cid),None)
    if e is None: return {'id':cid,'status':'unknown_creator'}
    if any(r['id']==cid for r in cur['picks']): return {'id':cid,'status':'already_in_plan'}
    _allocate(ev,b); c=e['c']; reason=('avoid:'+','.join(e['risk_hits'])) if e['risk_hits'] else e.get('lost') or e['status']
    fb={**b,'include':[*b['include'],cid],'exclude':[x for x in b['exclude'] if x!=cid]}; f=make_plan(data,fb)
    if not any(r['id']==cid for r in f['picks']):
        f=None; fe=evaluate(data,fb); _allocate(fe,fb); x=next(x for x in fe if x['c']['id']==cid)
        if not x['risk_hits']: reason=x.get('lost') or x['status']
    return {'id':cid,'status':'excluded' if e['risk_hits'] else e['status'],'reason':reason,'fit':round(e['fit'],2),'per_post':c['pred'],'usual':c['usual'],'price_per_post':c['price'],'views_per_rupee':round(c['pred']['avg']/c['price'],2),
      'lowest_in_plan':min((r['views_per_rupee'] for r in cur['picks']),default=None),'audit':e['audit'],'forced_plan':f,'difference':compare(cur,f) if f else None}
def _reasons(e,data):
    c=e['c'];p=c['pred'];R=[]
    def add(code,agent,**v): R.append({'code':code,'agent':agent,'values':v})
    add('value','intel',expected_views_per_post=p['avg'],price=c['price'])
    if c['usual'] and p['mid']/c['usual']>=1.1: add('above_usual','intel',mid=p['mid'],usual=c['usual'])
    if c['usual'] and p['mid']/c['usual']<=.9: add('below_usual','intel',mid=p['mid'],usual=c['usual'])
    if (p['high']+1)/(p['low']+1)>=15 or c['history_posts']<15: add('unsure','intel',low=p['low'],high=p['high'],history_posts=c['history_posts'])
    r=c['topic_record'].get(e['topic'])
    if r and r['times']>=1.1: add('good_on_topic','intel',topic=e['topic'],times=r['times'],posts=r['posts'])
    for f in e['audit']['flags']: add('flag_'+f['code'],'auditor',**f.get('values',{}))
    return R
