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
