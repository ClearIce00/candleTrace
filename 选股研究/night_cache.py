"""只保留当日候选和次日以后所需的原始柱，按年重建。"""
from collections import defaultdict
import json
from snapshot import ROOT
from night import select_close
from market_screen import tags
from market_sync import write
from reproduce import inputs
from windows_run import windows,FIRST,LAST


class Replay:
    def __init__(self):
        self.groups=defaultdict(dict)
        self.n=0
        self.days={}
        self.missing=[]

    def __call__(self,hist):
        self.n+=1
        d,entries=hist[-1]
        file=ROOT/'题材'/(str(d)+'.json')
        labels=json.loads(file.read_text('utf8')) if file.exists() else {}
        if not labels:self.missing.append(str(d))
        for k,r in entries.items():
            if r['z'] and k in labels:
                for g in tags(labels[k][0]):self.groups[k][g]=self.n
            r['g']=sorted(g for g,j in self.groups.get(k,{}).items() if self.n-j<60)

    def finish(self,d,hist,series,q,p,state):
        s=dict(history=[(str(day),x) for day,x in hist],number=self.n,series=series,groups=self.groups)
        self.days[d]=select_close(d,dict(daily=[d,p,state],warnings=[]),s,q)


def build(a,b,prior):
    obs=Replay()
    m,idx,*_=inputs((a,b),True,obs)
    history=list(prior) or [obs.days[d]['rows'] for d in m.days[1:6]]
    for j,d in enumerate(m.days[6:],6):
        r=obs.days[d]
        keys={x['k'] for batch in history for x in batch}
        raw=m.raw[j]
        ref=m.refs[j]

        r['bars']={k:[ref[idx[k],:3].tolist(),raw[idx[k]].tolist()] for k in keys if k in idx and ref[idx[k],7]>0}
        r['gap']=d in obs.missing
        history=history[-4:]+[r['rows']]
    write('晚选回放',b,[obs.days[d] for d in m.days[6:]])
    return history


if __name__=='__main__':
    from market_sync import path,load
    history=[]
    for a,b in [*windows(FIRST,LAST),('2026-12-19','2026-12-25')]:
        if path('晚选回放',b).exists():
            for r in load('晚选回放',b):history=history[-4:]+[r['rows']]
        else:history=build(a,b,history)
