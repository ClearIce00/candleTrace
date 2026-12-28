"""比较同股同日同柱买点的退出变化，并区分组合仓位变化。"""
from research import save,load
from collections import defaultdict
import random
def deals(key):
    a=load('扩年',key)['accounts']['G']
    out={}
    for t in a['deals']:
        b=a['events'][t['buy']]
        key=t['code'],t['day'],b['index']
        assert key not in out
        out[key]=(b['qty'],t['pnl'],t['exit'],a['events'][b['signal']].get('prior_dd'))
    return out
pairs=[]
for y in range(2022,2027):
    b=deals(str(y)+'-swbase')
    for v in ['cyfail','cyhold']:
        a=deals(str(y)+'-'+v)
        for k in sorted(set(a)|set(b)):
            old=b.get(k,(0,0,'未匹配',None))
            new=a.get(k,(0,0,'未匹配',None))
            if old[:3]!=new[:3]:pairs.append([y,v,*k,*old,*new,new[1]-old[1]])
save('退出路径对照','年度 版本 证券 日期 柱 基准数量 基准盈亏 基准退出 基准前日回撤 实验数量 实验盈亏 实验退出 实验前日回撤 损益差',pairs)
for v,why in [('cyfail','早期失效'),('cyhold','续持结束')]:
    same=[p for p in pairs if p[1]==v and p[11]==why and p[5]==p[9]]
    print(v,len(same),sum(x[-1]>0 for x in same),sum(x[-1] for x in same))
trades=[r for y in range(2022,2027) for r in load('申万','早期'+str(y))]
blocks=defaultdict(list)
for r in trades:blocks[r[1][:7]].append(r)
rng=random.Random(202212)
rows=[]
for i in (7,8,9):
    data=[]
    for s in blocks.values():
        data.append([sum(1 for t in s if t[i]==x and t[4]<0) for x in (0,1)]+[sum(1 for t in s if t[i]==x) for x in (0,1)])
    def delta(s):
        a,b,c,d=map(sum,zip(*s))
        return 100*(b/d-a/c)
    z=sorted(delta(rng.choices(data,k=len(data))) for _ in range(2000))
    a,b,c,d=map(sum,zip(*data))
    rows.append([['破均价','跑输行业','双弱'][i-7],d,b,100*b/d,c,a,100*a/c,delta(data),z[49],z[1949]])
print(rows)
save('失败率对照','特征 命中数 命中亏损 命中亏损率 对照数 对照亏损 对照亏损率 差值 月重抽下界 月重抽上界',rows)
