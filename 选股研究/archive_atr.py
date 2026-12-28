"""五年同买点配对，只比较已平仓且无跨权益的卖价。"""
from research import load,save
from market_sync import write
from statistics import median,mean

def key(a,t):
    e=a['events'][t['buy']]
    return e['code'],e['day'],e['index'],e['price']

details=[]
summary=[]
for year in map(str,range(2022,2027)):
    base,atr=[load('扩年',year+'-'+v)['accounts']['G'] for v in ('sizeclimate','atrstop')]
    actions={(d,k) for d,k,*_ in load('扩年',year)[1]}
    old={key(base,t):t for t in base['deals']}
    diff=[]
    total=0
    for t in atr['deals']:
        if t['exit']!='ATR移动止盈':continue
        total+=1
        k,d,i,p=entry=key(atr,t)
        if entry not in old:continue
        x=atr['events'][t['sell']]
        y=base['events'][old[entry]['sell']]
        if any(code==k and d<dt<=max(x['day'],y['day']) for dt,code in actions):continue
        delta=100*(x['price']/y['price']-1)
        diff.append(delta)
        details.append([year,k,d,i,p,x['day'],x['price'],y['day'],y['price'],y['cause'],delta,t['sell'],old[entry]['sell']])
    summary.append([year,total,len(diff),sum(x>0 for x in diff),sum(x==0 for x in diff),mean(diff) if diff else None,median(diff) if diff else None])
    print(summary[-1])
save('多年ATR配对','年 代码 买日 柱 买价 ATR卖日 ATR卖价 基准卖日 基准卖价 基准原因 卖价变化 ATR节点 基准节点',details)
write('扩年','配对',summary)
save('多年ATR统计','年 ATR退出 匹配 更高 持平 平均变化 中位变化',summary)
