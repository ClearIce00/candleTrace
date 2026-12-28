"""近期沪深京样本单列，行业成分复用原快照。"""
from sw_run import evaluate_set,idx,defaultdict,load
from market_sync import path
import focus_lab as lab
lab.factors_by_day=lab.factors()
seq=lab.sequence('G','sizeclimate')
peers={}
for j,(d,p,_) in enumerate(seq[:-1]):
    if path('主行业',d).exists():
        group={r[1][3:]:r[3] for r in load('主行业',d) if r[3] and r[0]<=d}
    buckets=defaultdict(list)
    for k,g in group.items():
        if k in idx and (not j or lab.m.refs[j-1,idx[k],6]):buckets[g].append(idx[k])
    for _,_,k,_ in p:peers[lab.days[j],k]=buckets.get(group.get(k),[])
import sys
if '--cycle' in sys.argv:
    from cycle_run import execute
    execute(lab.m,lab.days,seq,lab.corp,2026,True)
else:evaluate_set(lab.m,lab.days,peers,seq,lab.corp,2026,True)
