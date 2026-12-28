"""分段独立起算，环境仍取上一交易日。"""
from research import *
with (out/'环境日历.csv').open(encoding='utf-8-sig') as f:
    state={r['选股日']:r['分组'] for r in csv.DictReader(f)}
cut=days.index('2026-07-01')
result=[]
for s in ALL:
    for segment in (daily[:cut+1],daily[cut:]):
        for r in ('全部','上涨'):
            seq=[(d,[x for x in p if x[0]==s and (r=='全部' or state.get(d)==r)],phase) for d,p,phase in segment]
            result.append([s,segment[1][0],segment[-1][0],r,*replay(s,seq)])
    save('分段','策略 起日 末日 环境 成交 收益 回撤 期末持仓',result)
    print(s)
