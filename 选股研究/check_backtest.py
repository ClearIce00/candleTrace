"""合成行情，验证撮合与账户隔离。运行时可指定新目录输出示例。"""
import csv
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
import sys
from backtest import ALL, TIMES, FIELDS, simulate, signal
from check_screeners import sample
from screeners import BASE, EXTRA, replay


def quotes(d,k,prev,kind):
    for i,t in enumerate(TIMES):
        c=round(prev*1.085,2) if kind=="冲高" and i==0 else prev
        hi,lo=round(prev*1.1,2),round(prev*.9,2)
        if kind=="跌停":
            c=lo
        if kind=="涨停":
            c=hi
        o=prev if kind=="冲高" and i==0 else c
        if kind=="冲高" and i==1:
            o=round(prev*1.085,2)
        if kind=="回收" and i<2:
            o,c=[(10,9.6),(9.6,9.9)][i]
        if kind=="强势" and i<3:
            o,c=[(10,10.1),(10.1,10),(10,10.4)][i]
        yield dict(zip(FIELDS,[str(d),k,t,o,max(c,o),min(c,o),c,1000000,
                              1000000*(o+c)/2,prev,hi,lo,prev,prev,2]))


def fixture():
    rows=list(sample())
    d=date.fromisoformat(rows[-1]["日期"])
    tail=rows[-10:]
    for n in (1,2):
        for r in tail:
            rows.append(dict(r,日期=str(d+timedelta(days=n))))
    daily=list(replay(rows))
    minutes=[]
    for j,(d,_,_) in enumerate(daily[1:]):
        for k in range(1,11):
            kind={1:"强势",7:"回收"}.get(k,"冲高") if j==0 else ("跌停" if j==1 else "正常")
            minutes.extend(quotes(d,f"{k:06d}",10 if j<2 else 9,kind))
    return rows,daily,minutes


def run(name,daily,minutes):
    f,c=StringIO(),StringIO()
    stat=simulate(name,daily,minutes,csv.writer(f),csv.writer(c))
    return stat,list(csv.reader(StringIO(f.getvalue()))),list(csv.reader(StringIO(c.getvalue())))


if __name__=="__main__":
    rows,daily,minutes=fixture()
    for name in ALL:
        stat,trades,curve=run(name,daily,minutes)
        assert trades and len(curve)==3 and all(float(r[3])>=0 for r in curve)
        if name in ("S1","G"):
            assert trades and trades[0][2]=="0940"
            assert all(r[1]==str(daily[3][0]) for r in trades if r[4]=="卖")
            assert stat[-1]==0 and stat[3]>0 and curve[0][-1] and curve[1][-1]
            assert len({r[3] for r in trades if r[4]=="买"})==len(trades)//2
    k="000006"
    locked=list(quotes(daily[1][0],k,10,"涨停"))
    locked[0]=next(quotes(daily[1][0],k,10,"冲高"))
    assert not run("S1",daily[:2],locked)[1]
    bar=(10,10.3,9.6,10.2,100,1000,10,11,9,10,10,1)
    test=[bar,bar[:3]+(10,)+bar[4:],bar]
    assert signal("S7",2,test,10)
    assert signal("S8",2,[bar]*3,10)
    assert signal("S6",2,test,10)
    assert signal("S3",1,[bar[:3]+(9.7,)+bar[4:],bar[:3]+(9.9,)+bar[4:]],9.8)
    if len(sys.argv)>1:
        target=Path(sys.argv[1])
        target.mkdir()
        for fname,fields,values in [("日线",BASE+EXTRA,rows),("五分钟",FIELDS,minutes)]:
            with (target/(fname+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
                w=csv.DictWriter(f,fieldnames=fields)
                w.writeheader()
                w.writerows(values)
    print("九组账户、信号延迟、涨停拒单、当日冻结、跌停顺延和去重检查通过")
