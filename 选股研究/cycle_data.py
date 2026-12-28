"""历史标签按观察日存档，题材分析与纯行情情绪分开。"""
from market_sync import load,write,path
from research import save
from collections import Counter
from statistics import median
import duckdb
from datetime import datetime,timezone,timedelta
def build():
    topics=load('申万','逐日涨停原因')
    dates=sorted(topics)
    boards={d:set() for d in dates}
    for d,k in duckdb.sql("select 日期::date,代码 from '全市场/base/limit_up/202[2-6]/*.parquet'").fetchall():
        if str(d) in boards:boards[str(d)].add(k)
    past={}
    counts=[]
    prev=Counter()
    rows=[] 
    timeline=[]
    audit=[]
    result={}
    for j,d in enumerate(dates):
        raw=load('历史涨停原因',d)
        other=load('涨停',d) if path('涨停',d).exists() else {}
        if not boards[d]:boards[d].update(other)
        assert boards[d] and set(topics[d])<=boards[d]
        match=agree=stamp=0
        for k,t in topics[d].items():
            ts=raw[k][1]
            if ts:
                assert str(datetime.fromtimestamp(int(ts),timezone(timedelta(hours=8))).date())==d
                stamp+=1
            if k in other and other[k][3]:
                match+=1
                agree+=int(t in other[k][3])
            past[k]=j,t
        audit.append([d,len(topics[d]),stamp,match,agree,0])
        n=len(boards[d])
        last=boards[dates[j-1]] if j else set()
        rate=len(last&boards[d])/max(1,len(last))
        base=median(counts[-5:]) if j>=5 else None
        phase='预热' if base is None else '退潮' if n<base and rate<.1 else '升温' if n>=base and rate>=.1 else '分歧'
        counts.append(n)
        now=Counter(topics[d].values())
        stages={}
        for t in sorted(set(now)|set(prev)):
            a,b=prev[t],now[t]
            state='启动' if a<3<=b else '扩散' if b>=a>=3 else '退潮' if a>=3 and b*2<=a else '分歧' if a>=3 else '零散'
            stages[t]=state
            rows.append([d,t,a,b,state])
        result[d]=[phase,{k:t for k,(i,t) in past.items() if j-i<20 and stages.get(t)=='退潮'}]
        timeline.append([d,n,base,100*rate,phase,*[sum(s==x for s in stages.values()) for x in ['启动','扩散','分歧','退潮']]])
        prev=now
    save('题材时点审计','日期 题材股日 封板时间同日 双源可比 原因字面包含 首发时间已证实',audit)
    save('题材生命周期','日期 题材 前日涨停 当日涨停 阶段',rows)
    save('市场情绪周期','日期 涨停数 前五日中位 晋级率 情绪 启动 扩散 分歧 退潮',timeline)
    write('申万','周期',result)
    print([sum(x[i] for x in audit) for i in range(1,6)],Counter(r[4] for r in timeline),len(rows))
if __name__=='__main__':build()
