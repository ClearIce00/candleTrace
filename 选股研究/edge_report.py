"""回放结束后审计三组交易。对照仅匹配同股、同首笔日期和成交柱。"""
from statistics import mean
from math import prod
from advance_report import walk
from duo_report import metrics,CASH
from edge import PLANS

GROUP='入场交叉/'
BASE='S78-Base'


def labels(r):
    return [g for g,yes in [
        ('趋势破坏',r[6]=='趋势破坏'),
        ('浮盈至少5%转亏',r[10]>=5 and r[8]<0),
        ('10日内涨≥10%',r[31] is not None and r[31]>=10)] if yes]


def control(k):
    return 'S78-EntryBase' if k.startswith('S78-Entry') and k!='S78-EntryBase' else BASE


def stats(rs):
    def avg(i):
        a=[r[i] for r in rs if r[i] is not None]
        return round(mean(a),3) if a else None
    return dict(n=len(rs),loss=sum(r[8]<0 for r in rs),net=round(sum(r[8] for r in rs),2),
                avg=[avg(i) for i in (9,10,11,20,22,23,29,30,33)],
                early=sum(r[20] is not None and r[20]<0 for r in rs),
                gap=sum(r[23] is not None and r[23]<0 for r in rs))


def close_peak(r,legs,dates,divs,daily):
    # 仅统计仍然持仓的收盘时点，避免把日内最高视为可以按收盘止盈。
    k=r[0]
    qty=spent=credit=0
    best=None
    for d in dates[dates.index(r[1]):dates.index(r[3])]:
        div,ratio=divs[d].get(k,(0,1))
        credit+=qty*div
        qty=round(qty*ratio)
        for f in legs:
            if f[1]==d:
                if f[4]!='买':raise ValueError('基线不应部分卖出')
                qty+=f[6]
                spent+=f[6]*f[7]+f[8]
        bar=daily.get((d,k))
        if bar and spent>0:
            v=100*((qty*bar[3]+credit)/spent-1)
            best=v if best is None else max(best,v)
    return round(best,3) if best is not None else None


def audit(paths,accounts,records,dates,divs,daily,books):
    for name,ref in [('Base','生命周期/S78-Base'),('EntryBase','生命周期/S78-Entry'),
                     ('Double','迁移/S78-迁移双柱'),('Pyramid','生命周期/S78-Pyramid'),
                     ('Runner','生命周期/S78-Runner')]:
        if paths[GROUP+'S78-'+name]!=paths[ref]:raise ValueError('历史对照漂移 '+name)
    base=accounts[GROUP+BASE]
    groups={'趋势破坏':[],'浮盈至少5%转亏':[],'10日内涨≥10%':[]}
    detail={}
    for idx,legs in zip(base,books[GROUP+BASE],strict=True):
        r=records[idx]
        tags=labels(r)
        if not tags:continue
        for g in tags:groups[g].append(idx)
        # 观察卖后十个交易日首次触及 +10% 的日期及此前完整交易日的最低收益。
        path=[]
        shares=1
        cash=0
        k=r[0]
        j=dates.index(r[3])
        hit=None
        for n,d in enumerate(dates[j+1:j+11],1):
            div,ratio=divs[d].get(k,(0,1))
            cash+=div*shares
            shares*=ratio
            bar=daily.get((d,k))
            if not bar:break
            change=lambda v:round(100*((v*shares+cash)/r[35]-1),3)
            if hit is None and change(bar[1])>=10:hit=n
            path.append(change(bar[2]))
        detail[idx]=[tags,hit,min([0]+path[:hit-1]) if hit else None,
                     close_peak(r,legs,dates,divs,daily)]
    groups['其余交易']=[i for i in base if i not in detail]
    summary={g:stats([records[i] for i in ids]) for g,ids in groups.items()}
    rows={}
    for name in PLANS['S78']:
        k='S78-'+name
        key=GROUP+k
        c,f=paths[key]
        if [r[1] for r in c]!=dates or any(r[4]>3 for r in c):raise ValueError(key)
        matched={tuple(records[i][:3]):i for i in accounts[key]}
        if len(matched)!=len(accounts[key]):raise ValueError('重复首笔')
        pairs={}
        for g,ids in groups.items():
            both=[(records[i],records[matched[tuple(records[i][:3])]]) for i in ids
                  if tuple(records[i][:3]) in matched]
            pairs[g]=[len(both),sum(x[9]>y[9] for y,x in both),
                      round(mean(x[9]-y[9] for y,x in both),3) if both else None,
                      sum(x[3:5]!=y[3:5] for y,x in both)]
        # 只做净值序列敏感性分析，不从实际回放中删单或重排仓位。
        returns=sorted((r[2]/(c[i-1][2] if i else CASH) for i,r in enumerate(c)),reverse=True)
        stress=[round(100*(prod(returns[n:])-1),3) for n in (1,3,5)]
        rows[k]=dict(metrics=metrics(c,f),base=control(k),pairs=pairs,stress=stress,
                     adds=sum(r[9]=='趋势加仓' for r in f),exits=sum(r[9]=='次日低于成本' for r in f))
    # 以已归档收盘净值近似复核次日分档，原引擎以未舍入净值计算。
    tiers={}
    for prefix in ('S78-','S78-Entry'):
        curve,fills=paths[GROUP+prefix+'Dynamic']
        dd={d:0 if i==0 else curve[i-1][5] for i,d in enumerate(dates)}
        for cap in (20,15,10):
            days={d for d,v in dd.items() if (10 if v>=5 else 15 if v>=2.5 else 20)==cap}
            exposure=[100*(1-r[3]/r[2]) for r in curve if r[1] in days]
            buys=[r for r in fills if r[1] in days and r[4]=='买']
            tiers[prefix+str(cap)]=[prefix+'Dynamic',cap,len(days),len(buys),
                                   round(mean(exposure),2) if exposure else None]
    tests=[[*t,control(t[0])] for t in walk(rows,control)]
    # 单独比较等预算与动态预算，分离资金上限变化造成的差异。
    for prefix in ('S78-','S78-Entry'):
        fixed=prefix+'Budget'
        tests.extend([*t,fixed] for t in walk({k:rows[k] for k in (fixed,prefix+'Dynamic')},lambda k:fixed))
    return dict(summary=summary,detail=detail,rows=rows,tests=tests,tiers=list(tiers.values()))
