"""按信号月份整块重抽，避免把同日多只股票视为完全独立。"""
import csv,random
from collections import defaultdict
from statistics import mean
from pathlib import Path
p=Path('归因研究')
with (p/'S6信号特征.csv').open(encoding='utf-8-sig') as f:
    head,*rows=csv.reader(f)
blocks=defaultdict(list)
for r in rows:blocks[r[2][:7]].append(r)
rng=random.Random(202212)
out=[]
for j in range(7,17):
    data=[]
    for m,rs in sorted(blocks.items()):
        win=[float(r[j]) for r in rs if float(r[4])>0]
        loss=[float(r[j]) for r in rs if float(r[4])<0]
        data.append((sum(win),len(win),sum(loss),len(loss)))
    def diff(values):
        a,b,c,d=map(sum,zip(*values))
        return (a/b-c/d)*(100 if j>=13 else 1)
    scale=len(data)
    vals=sorted(diff(rng.choices(data,k=scale)) for _ in range(2000))
    drop=[diff(data[:i]+data[i+1:]) for i in range(scale)]
    out.append([head[j],scale,*[round(x,4) for x in (diff(data),vals[49],vals[1949],min(drop),max(drop))]])
with (p/'月度稳定性.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow('特征 有交易月份 组间差 重抽下界 重抽上界 删除单月最小差 删除单月最大差'.split())
    w.writerows(out)
print(*out,sep='\n')
