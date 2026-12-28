"""核对九账户原始结果，检查图表信号和成交之间的对应关系。"""
from dashboard import ALL, ROOT, SOURCE, TIMES, build, read

base=build(SOURCE)
example=build(SOURCE,True)
for data in (base,example):
    assert tuple(data["accounts"])==ALL
    for s,account in data["accounts"].items():
        events=account["events"]
        assert account["stats"][1]==sum(e["kind"]=="成交" for e in events)>0
        for j,e in enumerate(events):
            q=events[e["signal"]]
            assert q["checks"] and q["code"]==e["code"] and q["route"]==e["route"]
            if e["kind"]!="信号":
                assert j>e["signal"] and (e["day"],e["index"])>(q["day"],q["index"])
            if e["kind"]=="成交" and e["side"]=="卖":
                assert e["day"]>str(q["position"]["locked"])
assert any(e["cause"]=="趋势加仓" and e["kind"]=="成交" for e in example["accounts"]["G"]["events"])
assert [e["detail"] for e in base["accounts"]["S1"]["events"] if e["kind"]=="受阻"]==["T+1 当日仓位冻结","跌停无法卖出"]
fills=[]
curve=[]
stats=[]
for s,a in base["accounts"].items():
    for e in a["events"]:
        if e["kind"]=="成交":
            fills.append([s,e["day"],TIMES[e["index"]],e["code"],e["side"],e["route"],e["qty"],e["price"],e["fee"],e["cause"]])
    curve.extend(a["curve"])
    stats.append(a["stats"])
for name,items in [("成交",fills),("净值",curve),("汇总",stats)]:
    assert [list(map(str,row)) for row in items]==[list(row.values()) for row in read(ROOT/"完整演示",name)],name
    print(name,len(items),"条记录完全一致")

