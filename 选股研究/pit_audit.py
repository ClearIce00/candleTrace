"""按收盘日落盘，后续交易日可用，不用当下成分填补旧日期。"""
from research import load,save,np
from market_sync import path,write,dates as recent
from market_screen import tags
from archive_api import archive
from collections import defaultdict
coverage=[]
groups={}
stamp=''
cases=[]
for year in map(str,range(2022,2027)):
    dates,m=archive(year)
    q=m.refs
    valid=(q[:,:,6]>0)&(q[:,:,7]>0)&(q[:,:,0]>0)
    rates=np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
    med={dates[i+1]:np.nanmedian(100*(rates[i-4:i+1].prod(0)-1)) for i in range(4,len(dates)-1)}
    for d in sorted(set(dates)|{d for d in recent if d.startswith(year)}):
        if path("主行业",d).exists():stamp=d
        groups={r[1][3:]:r[3] for r in load('主行业',d) if r[3] and r[0]<=d} if path('主行业',d).exists() else groups
        boards=load('涨停',d) if path('涨停',d).exists() else {}
        topics={k:sorted(tags(r[3])) for k,r in boards.items() if tags(r[3])}
        if groups or topics:write('时点数据',d,[groups,topics,stamp])
        coverage.append([d,len(groups),len(boards),len(topics),stamp or '缺失','涨停原因子集' if topics else '缺失'])
    print(year,sum(bool(r[1]) for r in coverage if r[0][:4]==year),sum(bool(r[3]) for r in coverage if r[0][:4]==year))
    a=load('扩年',year+'-sizeclimate')['accounts']['G']
    for t in a['deals']:
        v=med[t['day']]
        cases.append([year,t['day'],t['code'],v,'震荡' if abs(v)<1 else '上涨' if v>=1 else '下跌',t['route'],t['exit'],t['pnl'],t['days'],t['buy'],t['sell']])
save('行业题材逐日覆盖','日期 行业股数 涨停记录 题材股数 主行业 题材',coverage)
save('入场环境逐笔','年度 买日 代码 前五日中位数 环境 路线 退出 损益 天数 买节点 卖节点',cases)
rows=[]
for i in (0,4,5,6):
    g=defaultdict(list)
    for row in cases:
        if i==4 or row[4]=='震荡':g[row[i]].append(row[7])
    for k,p in sorted(g.items()):
        rows.append([i,k,len(p),100*sum(x>0 for x in p)/len(p),sum(p),sum(x for x in p if x<0),sum(p)/len(p)])
        print(k,len(p),round(rows[-1][3],1),round(sum(p)))
summary=[]
for year in map(str,range(2022,2027)):
    days=[r for r in coverage if r[0].startswith(year)]
    p=[r for r in cases if r[0]==year and r[4]=='震荡']
    summary.append([year,len(days),sum(bool(r[1]) for r in days),sum(bool(r[3]) for r in days),len(p),sum(r[7]>0 for r in p),sum(r[7] for r in p),*[sum(r[7] for r in p if r[6]==why) for why in ('弱于下跌题材','成本止损','止盈')]])
write('扩年','2026-context',summary)
save('震荡归因','分组序号 类别 笔数 胜率 净损益 亏损合计 每笔',rows)
