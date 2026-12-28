"""同股同入场柱匹配，分离资金路径变化与卖出价格变化。"""
from research import *
from market_run import write
from versions import holds
from collections import defaultdict
rows=[]
group=[]
for s in ('S7','S8','G'):
    for v in holds:
        a=load('独立实验',s+'-'+v)['accounts'][s]
        events=a['events']
        baseline=accounts[s]
        pairs={(t['code'],t['day'],baseline['events'][t['buy']]['index']):t for t in baseline['deals']}
        current={}
        examples=[]
        for i,e in enumerate(events):
            if e['kind']=='续持':current[e['code']]=i
            if e.get('price') and e['side']=='卖' and not e['position'] and e['code'] in current:
                start=current.pop(e['code'])
                t=next(x for x in a['deals'] if x['sell']==i)
                k=t['code']
                key=(k,t['day'],events[t['buy']]['index'])
                if key not in pairs:continue
                orig=pairs[key]
                old=baseline['events'][orig['sell']]
                j,l=days.index(old['day']),days.index(e['day'])
                if (j,old['index'])>(l,e['index']) or any((d,k) in corp for d in days[j+1:l+1]):continue
                peak=old['price']
                for day in range(j,l+1):
                    bars=m.raw[day,idx[k],old['index'] if day==j else 0:e['index'] if day==l else 48]
                    peak=max(peak,max(bars[:,1][bars[:,4]>0],default=0))
                delta=round(100*(e['price']/old['price']-1),4)
                giveback=round(float(100*(1-e['price']/max(e['price'],peak))),4)
                rows.append([s,v,k,t['day'],orig['exit'],events[start]['cause'],start,old['day'],old['index'],old['price'],e['day'],e['index'],e['price'],e['cause'],l-j,delta,giveback,i])
                examples.append(rows[-1])
        if examples:
            group.append([s,v,len(examples),sum(x[15]>0 for x in examples),float(np.mean([r[15] for r in examples])),float(np.mean([r[16] for r in examples])),float(np.median([r[15] for r in examples])),float(np.mean([r[14] for r in examples])),min(examples,key=lambda r:r[15]),max(examples,key=lambda r:r[15])])
save('续持配对','策略 版本 股票 买入日 原因 续持依据 续持节点 原卖日 原卖柱 原价 新卖日 新卖柱 新价 新原因 额外天数 卖价变化 最高回吐 新卖节点',rows)
save('配对汇总','策略 版本 匹配 卖价提高 平均变化 平均回吐 变化中位数 平均延长日数',[r[:8] for r in group])
write('卖后','配对',group)
print(len(rows))
