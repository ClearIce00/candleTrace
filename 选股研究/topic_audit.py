"""核验历史涨停原因，只用于描述性统计。"""
from market_sync import load,write,path,dates
from research import save
from collections import defaultdict,Counter
import duckdb
days=sorted(set(dates)|{r[0] for y in range(2022,2027) for r in load('扩年',str(y))[0][1:]})
boards=defaultdict(set)
for d,k in duckdb.sql("select 日期::date,代码 from '全市场/base/limit_up/202[2-6]/*.parquet'").fetchall():boards[str(d)].add(k)
rows=[]
labels=[]
byday={}
for d in days:
    if not boards[d] and path('涨停',d).exists():boards[d].update(load('涨停',d))
    raw=load('历史涨停原因',d) if path('历史涨停原因',d).exists() else {}
    hit=set(raw)&boards[d]
    matched={k:raw[k][0].strip() for k in sorted(hit) if raw[k][0] and raw[k][0].strip() not in ('','其他','-','未知','无')}
    byday[d]=matched
    labels.extend([d,k,t] for k,t in matched.items())
    rows.append([d,len(boards[d]),len(raw),len(hit),len(matched)])
save('历史题材核验','交易日 本地涨停 来源股数 重合股数 有原因股数',rows)
save('历史涨停原因','日期 证券 原因',labels)
write('申万','逐日涨停原因',byday)
summary=[]
for y in range(2022,2027):
    r=[x for x in rows if x[0].startswith(str(y))]
    summary.append([y,len(r),sum(bool(x[2]) for x in r),sum(bool(x[4]) for x in r),sum(x[3] for x in r),sum(x[4] for x in r)])
print(summary)
print(Counter(x[2] for x in labels).most_common(8))
if all(n==m for _,n,m,*_ in summary):
    result=load('扩年','2026-swreport')
    result['topics']=summary
    write('扩年','2026-swreport',result)
