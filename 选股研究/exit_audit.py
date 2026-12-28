"""对照实际触发 ATR 的已平仓交易，剔除跨权益日，不改变模拟成交。"""
from research import load,save,days,corp
from statistics import mean,median
from collections import Counter
def account(v):return load('独立实验','G-'+v)['accounts']['G']
base=account('sizeclimate')
a=account('atrstop')
def key(acc,t):return (t['code'],t['day'],acc['events'][t['buy']]['index'])
old={key(base,t):t for t in base['deals']}
rows=[]
print(Counter(t['exit'] for t in a['deals']))
for t in a['deals']:
    if t['exit']!='ATR移动止盈':continue
    k,d,i=key(a,t)
    ref=old.get((k,d,i))
    if not ref:continue
    z=a['events'][t['sell']]
    y=base['events'][ref['sell']]
    if any((dt,k) in corp for dt in days if d<dt<=max(y['day'],z['day'])):continue
    x=a['events'][z['signal']]['position']
    rows.append([k,d,i,z['day'],z['price'],y['day'],y['price'],y['cause'],100*(z['price']/y['price']-1),300*x['atr']/x['peak'],t['sell'],ref['sell']])
save('ATR同买点归因','证券 买日 买柱 ATR卖日 ATR卖价 基准卖日 基准卖价 基准原因 卖价变化 三倍波幅占峰值 ATR节点 基准节点',rows)
if rows:print(len(rows),sum(r[8]>0 for r in rows),mean(r[8] for r in rows),median(r[8] for r in rows),median(r[9] for r in rows),Counter(r[7] for r in rows))
