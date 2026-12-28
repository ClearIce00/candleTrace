"""只追加独立退出实验，基准缓存只读。"""
import focus_lab as lab
import sys
from research import *
from market_run import write,path
lab.factors_by_day=lab.factors()
rows=[]
for s in ['S8','G','S7']:
    base=accounts[s]
    def entries(a):
        return {(e['day'],e['code'],e['index']) for e in a['events'] if e.get('price') and e['cause']=='首次确认'}
    for v in ['base',*lab.holds]:
        key=s+'-'+v
        a=base if v=='base' else load('独立实验',key)['accounts'][s] if path('独立实验',key).exists() and '--fresh' not in sys.argv else lab.build(s,v)
        net=1e6
        parts=[]
        for end in ('2026-03-31','2026-06-30','2026-09-30',days[-1]):
            new=next(x[2] for x in reversed(a['curve']) if x[1]<=end)
            parts.append(round(100*(new/net-1),4))
            net=new
        rows.append([s,v,lab.holds.get(v,'原版'),*a['stats'][1:4],sum(e['kind']=='续持' for e in a['events']),
                     round(100*np.mean([1-x[3]/x[2] for x in a['curve']]),3),len(entries(base)-entries(a)),*parts])
        save('续持对照','策略 版本 说明 成交 收益 回撤 续持 日均仓位 原买点未重现 一段 二段 三段 四段',rows)
        write('独立实验','续持',rows)
        print(rows[-1],flush=True)
