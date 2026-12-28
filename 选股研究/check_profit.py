"""逐日核对模拟名单、实验信号与成本口径。"""
import focus_lab as lab
from paper import watch
from versions import layers
from research import load,save,idx,np,days,CASH,daily,m
import csv
from pathlib import Path

def read(name):
    with Path('归因研究',name+'.csv').open(encoding='utf-8-sig') as f:
        return {(s,v):row for s,v,*row in list(csv.reader(f))[1:]}

def run():
    fs=lab.factors_by_day=lab.factors()
    samples=[]
    for day in daily[:-1]:
        prev,up,r,mid=fs[day[0]]
        samples.append(dict(daily=day,breadth=[prev,up],strong=[k for k,n in idx.items() if r[n]>mid],
                            reverse=[k for k,n in idx.items() if r[n]<=mid]))
    metrics=read('收益优化')
    windows=read('独立起算')
    assert len(metrics)==len(windows)==18
    rows=[]
    signals=0
    for (s,v),row in metrics.items():
        seq=lab.sequence(s,v)
        for item,expected in zip(samples,seq):
            assert watch(s,v,item)==expected
        account=load('独立实验',s+'-'+v)['accounts'][s]
        assert list(map(float,row[:3]))==account['stats'][1:4]
        assert float(windows[s,v][3])==next(t[8] for t in load('独立实验','清单') if t[:2]==[s,v])
        for e in account['events']:
            if e['kind']!='信号' or e['cause']!='首次确认' or v not in layers:continue
            j,n,i=days.index(e['day']),idx[e['code']],e['index']
            d,p,state=seq[j]
            prev,up,r,mid=fs[d]
            assert d==e['selected']<e['day'] and prev>.5 and up>.5 and state!='退潮'
            assert any(x[2]==e['code'] for x in p)
            if v=='leader':assert r[n]>mid
            if v=='reverse':assert r[n]<=mid
            if v=='industry':assert m.themes[j,n,i]>=1
            if v=='retest':
                q=m.raw[j,n]
                assert i>0 and q[i-1,3]>e['avg'] and q[i,2]<=e['avg']<=q[i,3]
            signals+=1
        deals=account['deals']
        ranked=sorted(deals,key=lambda t:t['pnl'],reverse=True)
        pnl=[t['pnl'] for t in ranked]
        top=[t for t in ranked[:3] if t['pnl']>0]
        gain=sum(t['pnl'] for t in top)
        ret=account['stats'][2]
        rows.append([s,v,len(pnl),sum(p>0 for p in pnl)/len(pnl)*100 if pnl else None,account['perf']['fees'],
                     ret,gain,ret-100*gain/CASH,*[f"{t['code']} {t['buy']} {t['pnl']:.2f}" for t in top],*['']*(3-len(top))])
    save('盈利集中度','账户 版本 平仓笔数 胜率 税费 净收益 前三盈利金额 扣除前三后收益 第一 第二 第三',rows)
    print('复核通过',len(samples)*len(metrics),'个日名单，首次确认信号',signals)
if __name__=='__main__':run()
