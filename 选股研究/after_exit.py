"""未来行情仅在成交结果落盘后读取。"""
from research import *
from market_run import write,path
from collections import defaultdict
import csv

extrema=np.zeros((len(days),len(idx),2))
for j,d in enumerate(days):
    for k,x in load('沪深京',d).items():
        if k in idx:extrema[j,idx[k]]=[x[1]/100,x[2]/100]

def follow(e):
    j=days.index(e['day'])
    n=idx[e['code']]
    scale=m.refs[j,n,5]/e['price']
    seq=[]
    for l in range(j+1,min(j+11,len(days))):
        ref,u,_,_,_,c,_,v=m.refs[l,n]
        h,b=extrema[l,n]
        if min(ref,c,v,h,b)<=0:break
        seq.append([days[l],*[round(100*(scale*x/ref-1),3) for x in (c,h,b)],int(c==u)])
        scale*=c/ref
    return seq

def metrics(seq):
    high=max(r[2] for r in seq)
    low=min(r[3] for r in seq)
    a=next((i for i,r in enumerate(seq) if r[3]<=-3),99)
    b=next((i for i,r in enumerate(seq) if r[2]>=5),99)
    label='未涨五点' if b==99 else '先跌后涨' if a<b else '同日顺序未知' if a==b else '先涨'
    return [seq[-1][1],high,low,label,int(any(r[4] for r in seq))]
rows=[]
summary=[]
versions=[(s,'base') for s in ALL]+[(r[0],r[1]) for name in ('清单','续持') for r in load('独立实验',name) if r[1]!='base']
from versions import gtests
versions.extend(('G',v) for v in gtests if path('独立实验','G-'+v).exists())
for s,v in versions:
    key=s+'-'+v
    acc=accounts[s] if v=='base' else load('独立实验',key)['accounts'][s]
    groups=defaultdict(list)
    records=[]
    originals={(t['code'],t['day'],accounts[s]['events'][t['buy']]['index']):accounts[s]['events'][t['sell']] for t in accounts[s]['deals']}
    entries={}
    for i,z in enumerate(acc['events']):
        if z['kind']!='成交':continue
        if z['side']=='买':
            entries.setdefault(z['code'],z)
            continue
        b=entries[z['code']]
        if not z['position']:entries.pop(z['code'])
        t=dict(code=z['code'],day=b['day'],sell=i,exit=z['cause'])
        old=originals.get((t['code'],t['day'],b['index']))
        seq=follow(z)
        records.append([t['code'],t['day'],t['sell'],z['day'],z['price'],t['exit'],seq,old and [old['day'],old['index'],old['price']]])
        for h in (1,3,5,10):
            if len(seq)<h:continue
            x=metrics(seq[:h])
            rows.append([s,v,t['code'],t['day'],z['day'],z['index'],t['exit'],h,*x])
            for why in ('全部',t['exit']):groups[why,h].append(x)
    write('卖后',key,records)
    for (why,h),a in groups.items():
        summary.append([s,v,why,h,len(a),*[round(float(np.mean([r[i] for r in a])),4) for i in (0,1,2)],sum(r[3]=='先跌后涨' for r in a),sum(int(r[1]>=5) for r in a),sum(r[4] for r in a)])
save('卖后逐笔','策略 版本 代码 买入日 卖出日 柱序 原因 观察日 收益 最高 最低 先后 涨停',rows)
save('卖后分组','策略 版本 原因 观察日 样本 均值 平均最高 平均最低 先跌后涨 触五点 涨停',summary)
write('卖后','清单',summary)
print(len(versions),len(rows),len(summary))
