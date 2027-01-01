"""Deleting everything after a post's day, and changing counts not yet visible, must not change that post's features."""
import sys,os,pickle,numpy as np,pytest; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R)
import features as Fe
@pytest.mark.skipif(not os.path.exists(R+'/cache.pkl'),reason='needs downloaded data')
def test_features_ignore_the_future():
    p,V,f,E,Fe.CURVE=pickle.load(open(R+'/cache.pkl','rb')); B=p.groupby('a').indices; G=f.groupby('a').indices; r=np.random.default_rng(0); n=0
    for a in r.choice(sorted(B),40,replace=False):
        i=B[a]; q=G.get(a,np.array([],int)); d=p.d.values[i]
        if len(i)<40: continue
        mk=lambda i,q,V: dict(i=i,d=p.d.values[i],V=V,E=E[i],lk=p.lk.values[i],cm=p.cm.values[i],sh=p.sh.values[i],dur=p.duration.fillna(15).values[i],own=p.own_sound.fillna(0).values[i],fd=f.d.values[q],fc=f.fc.to_numpy(float)[q])
        j=len(i)*2//3; full=Fe.one(mk(i,q,V[i]))[1][j]; k=i[:j+1]; W=V[k].copy(); t=d[j]
        for c in range(8): W[(d[:j+1]+c)>=t,c]=99.   # counts seen on or after publish day are scrambled
        cut=Fe.one(mk(k,q[f.d.values[q]<t],W))[1][j]; np.testing.assert_allclose(full,cut,rtol=1e-4,equal_nan=True); n+=1
    assert n>15
@pytest.mark.skipif(not os.path.exists(R+'/cache.pkl'),reason='needs downloaded data')
def test_hashtag_forecasts_ignore_the_future():
    import trend as H,trend_tags as G
    t=H.day('2025-01-13'); G.setup(); a=G.table(t,False); H.h=H.h[H.h.d<t]; H.tot[H.tot.index>=t]=0; G.setup(); G.vt=G.vt[G.vt.d<t]; b=G.table(t,False)
    assert list(a.index)==list(b.index); np.testing.assert_allclose(a.p,b.p,rtol=1e-6)
