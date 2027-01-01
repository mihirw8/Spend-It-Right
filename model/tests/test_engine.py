import json,random,sys,os; ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','engine'); sys.path.insert(0,ROOT)
from spendright.plan import *
d=load(os.path.join(ROOT,'data.json')); T=[t['id'] for t in d['meta']['topics']]; C={c['id']:c for c in d['creators']}
def test_limits_hold_for_many_briefs():
    r=random.Random(1)
    for _ in range(150):
        b={'budget':r.choice([5e4,3e5,6e5,1e6,2.5e6]),'topics':{t:r.random() for t in r.sample(T,r.randint(0,4))},'avoid':r.sample([x['id'] for x in d['meta']['risks']],r.randint(0,2))}; p=make_plan(d,b); t=p['totals']
        assert t['spent']+t['held']<=b['budget'] and abs(t['spent']+t['held']+t['unspent']-b['budget'])<1; assert sum(k['price_per_post']>=3e5 for k in p['picks'])<=2
        for k in p['picks']:
            assert k['amount']+k['held']<=.35*b['budget'] and 1<=k['posts']<=3; assert all(C[k['id']]['risks'].get(x,0)<.1 for x in b['avoid']); assert k['decision']=='pilot' if k['audit']['status']=='check' else k['held']==0
            if k['decision']=='pilot': assert k['posts']==1
        assert t['low']<=t['expected_views']<=t['high']
def test_plan_follows_the_model():
    b={'topics':{'skincare':1,'makeup':.7}}; p=make_plan(d,b); e=copy.deepcopy(d); top=p['picks'][0]['id']
    for c in e['creators']:
        if c['id']==top: c['pred'].update(avg=1,mid=1,low=0,high=2)
    assert top not in [k['id'] for k in make_plan(e,b)['picks']]
def test_budget_cut_why_not_and_repeatable():
    b={'topics':{'gaming':1,'tech':.8}}; p=make_plan(d,b); assert p==make_plan(d,b); c=make_plan(d,{**b,'budget':6e5}); assert compare(p,c)['spent_change']<0
    w=why_not(d,b,p['rejected'][0]['id'],p); assert w['forced_plan'] is None or any(k['id']==w['id'] for k in w['forced_plan']['picks']); assert why_not(d,b,'nobody',p)['status']=='unknown_creator'
def test_trend_scout_decides_hashtags_not_money():
    b={'budget':1e6,'topics':{'skincare':1,'student':.7}}; o=make_plan(d,b); n=make_plan(d,{**b,'agents':{'trend':False}})
    assert [(r['id'],r['amount']) for r in o['picks']]==[(r['id'],r['amount']) for r in n['picks']]
    rising={g['tag'] for g in d['tags'] if g['rising']}
    for r in o['picks']: a=r['ask_for']; assert a['campaign'] and {g['tag'] for g in a['campaign']+([a['own']] if a['own'] else [])}<=rising
    assert all(not r['ask_for']['campaign'] for r in n['picks'])
RISKS=[x['id'] for x in d['meta']['risks']]; BASE={'budget':1e6,'topics':{'skincare':1,'student':.7}}
def breaks(cid,avoid): return any(C[cid]['risks'].get(x,0)>=.1 for x in avoid)
def test_price_limit_beats_a_forced_creator():
    dear=next(c['id'] for c in d['creators'] if c['price']==120000); b={**BASE,'max_price':40000,'include':[dear]}
    assert all(k['price_per_post']<=40000 for k in make_plan(d,b)['picks']); w=why_not(d,{**BASE,'max_price':40000},dear); assert w['forced_plan'] is None and w['difference'] is None and w['reason']=='over_price'
def test_why_not_only_shows_a_plan_with_the_creator_in_it():
    seen=set(); r=random.Random(5)
    for b in ({**BASE,'budget':5e4},BASE,{**BASE,'budget':3e5,'avoid':RISKS},{**BASE,'max_price':12000},{**BASE,'budget':1e6,'max_mega':0},{**BASE,'max_share':.9,'budget':1.1e5,'include':[max((c for c in d['creators'] if c['price']==40000 and c['audit']['status']=='clear'),key=lambda c:c['pred']['avg'])['id']]}):
        cur=make_plan(d,b); got={k['id'] for k in cur['picks']}
        out=[c for c in d['creators'] if c['id'] not in got]; some=r.sample(out,30)+[c for c in out if c['price']==40000][:5]+[c for c in out if breaks(c['id'],b.get('avoid',[]))][:5]
        for c in some:
            w=why_not(d,b,c['id'],cur); f=w['forced_plan']
            if f: assert c['id'] in {k['id'] for k in f['picks']} and w['difference']
            else: assert w['difference'] is None; seen.add(w['reason'].split(':')[0])
    assert {'over_price','share_limit','avoid','mega_limit','budget'}<=seen<={'over_price','share_limit','avoid','mega_limit','budget'},seen
def test_avoid_rules_hold_without_the_auditor():
    for a in RISKS:
        b={'budget':2e6,'avoid':[a]}
        for p in (make_plan(d,{**b,'agents':{'auditor':False}}),make_plan(d,{**b,'agents':{'auditor':False,'intel':False,'trend':False}}),most_followed_plan(d,b)): assert p['picks'] and not any(breaks(k['id'],[a]) for k in p['picks'])
def test_most_followed_keeps_every_limit():
    for n in (1,2,3):
        m=most_followed_plan(d,{'budget':3e6,'topics':{'books':1},'max_posts':n,'max_price':120000}); assert max(k['posts'] for k in m['picks'])==n and all(k['price_per_post']<=120000 and k['amount']<=.35*3e6 for k in m['picks'])
