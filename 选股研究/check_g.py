"""用模拟账户全期重放核对研究账户，再以真实两段行情检查日结恢复。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import focus_lab as lab
import paper,market_sync
from versions import configs,gtests
from research import m,corp,daily,days,load

def check():
    fs=lab.factors_by_day=lab.factors()
    items=[]
    for day in daily:
        x,y,_,mid=fs.get(day[0],(0,0,None,0))
        items.append(dict(daily=day,breadth=[x,y],median=mid))
    keys=[('G',v) for v in gtests]
    saved={v:load('独立实验','G-'+v)['accounts']['G'] for _,v in keys}
    with TemporaryDirectory() as folder,patch.object(market_sync,'BASE',Path(folder)),patch.object(paper,'accounts',keys):
        paper.run('整段',items,m,corp,{})
        cut=days.index('2026-01-08')+1
        paper.run('盘中模拟',items[:cut+1],m,corp,{})
        paper.run('接续',items[cut:],m,corp,{},'日结'+days[cut-1])
        for _,v in keys:
            a=load('整段','G-'+v)
            b=load('接续','G-'+v)
            assert a['ledger']==b['ledger'] and a['accounts']==b['accounts'],v
            account=a['accounts']['G']
            fields='kind code day index side cause price qty fee'.split()
            def record(acc):return [[e.get(k) for k in fields] for e in acc['events']]
            assert account['curve']==saved[v]['curve'] and record(account)==record(saved[v])
            assert all(paper.watch('G',v,t)==row for t,row in zip(items[:-1],lab.sequence('G',v)))
            if configs[v]['climate']:
                for value in [None,0,-1]:
                    assert not paper.watch('G',v,dict(daily=['d',[['G',1,'k','']], '正常'],breadth=[.6,.6],median=value))[1]
    for _,v in keys:
        a=load('独立实验','G-'+v)['accounts']['G']
        for e in a['events']:
            if 'limits' in e:
                j=days.index(e['day'])
                nav=[1e6]+[x[2] for x in a['curve'][:j]]
                assert e['limits']==([8,24,.3] if nav[-1]<=.96*max(nav) else [16,48,.6])
        print(v,a['stats'])
if __name__=='__main__':check()
