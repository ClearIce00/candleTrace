"""只按同一账户的持仓配对，含税费、分红与股本变化。"""
from collections import defaultdict


def audit(nodes,fills,charts,dates,actions):
    held={}
    result=[]
    groups=defaultdict(list)
    for n,f in zip(nodes,fills,strict=True):
        d,t,k,side,q,price,stamp,why,stop,route=n
        if side=='买':
            if k in held:raise ValueError('不允许重复建仓')
            held[k]=(n,q*price+f[8])
            continue
        buy,cost=held.pop(k)
        day,time,_,_,qty,entry,_,_,line,_=buy
        div=0
        for date in dates[dates.index(day)+1:dates.index(d)+1]:
            cash,ratio=actions[date].get(k,(0,1))
            div+=cash*qty
            qty=round(qty*ratio)
        if qty!=q:raise ValueError('股数不平')
        net=round(q*price-f[8]+div-cost,2)
        early=stamp[:10]==day
        bar=next((x for x in reversed(charts[day+k]) if x),None)
        close=bar[3]
        gap=(entry-line)/entry*100
        tags=['全部','当日触发' if early else '其余交易']
        if early:
            tags.extend([route,'成交首柱' if time==stamp[-4:] else '后续柱',
                         '距线不足1%' if gap<1 else '距线至少1%',
                         '尾盘收复' if close>=line else '尾盘未收复'])
        row=[day,time,k,route,entry,line,stamp,close,d,t,price,net,tags]
        result.append(row)
        for tag in tags:groups[tag].append(row)
    table=[]
    for tag,rows in groups.items():
        avg=lambda fn:round(100*sum(fn(x) for x in rows)/len(rows),3)
        table.append([tag,len(rows),sum(x[11]<0 for x in rows),avg(lambda x:x[7]/x[4]-1),
                      avg(lambda x:x[10]/x[7]-1),round(sum(x[11] for x in rows),2)])
    return dict(rows=result,table=table)
