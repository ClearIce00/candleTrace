"""指标按收盘权益和完整持仓计算。只有复盘页能访问后续收益。"""
from collections import Counter,defaultdict
from math import sqrt
from statistics import mean,stdev
from backtest import CASH

def performance(curve,events):
    pos={}
    deals=[]
    fees=0
    dates=[str(x[1]) for x in curve]
    ordinal={d:i for i,d in enumerate(dates)}
    for i,e in enumerate(events):
        if i and events[i-1].get('reset_after'):
            pos.clear()
        k=e['code']
        if e['kind']=='权益':
            pos[k]['credit']+=e['credit']
        if e['kind']!='成交':continue
        fees+=e['fee']
        v=e['qty']*e['price']
        if e['side']=='买':
            q=events[e['signal']]
            trade=pos.setdefault(k,dict(code=k,buy=i,day=e['day'],route=e['route'],cost=0,credit=0,note=q.get('note','')))
            trade['cost']+=v+e['fee']
        elif e.get('position',{}).get('qty',0)>0:
            pos[k]['credit']+=v-e['fee']
            pos[k].setdefault('partial',[]).append(i)
        else:
            trade=pos.pop(k)
            pnl=v-e['fee']+trade['credit']-trade['cost']
            trade.update(sell=i,pnl=round(pnl,2),ret=round(100*pnl/trade['cost'],4),
                         days=ordinal[e['day']]-ordinal[trade['day']]+1,exit=e['cause'])
            deals.append(trade)
    wins=[t['pnl'] for t in deals if t['pnl']>0]
    losses=[-t['pnl'] for t in deals if t['pnl']<0]
    nav=[CASH]+[r[2] for r in curve]
    returns=[b/a-1 for a,b in zip(nav,nav[1:])]
    ann=(nav[-1]/CASH)**(252/len(curve))-1 if len(curve)>=60 else None
    vol=stdev(returns)*sqrt(252) if len(returns)>=2 else None
    down=sqrt(mean(min(0,r)**2 for r in returns)*252)
    dd=max(r[5] for r in curve)
    exposure=[1-r[3]/r[2] for r in curve]
    monthly={}
    duration=longest=0
    for j,r in enumerate(curve):
        month=dates[j][:7]
        monthly[month]=((1+monthly.get(month,0))*(1+returns[j]))-1
        duration=duration+1 if r[5] else 0
        longest=max(longest,duration)
    signals=sum(e['kind']=='信号' and e['side']=='买' for e in events)
    entries=sum(e['kind']=='成交' and e['side']=='买' for e in events)
    stats=dict(count=len(deals),win=len(wins)/len(deals) if deals else None,
               payoff=mean(wins)/mean(losses) if losses and wins else None,
               factor=sum(wins)/sum(losses) if losses else None,fees=fees,
               expectancy=mean(t['pnl'] for t in deals) if deals else None,
               holding=mean(t['days'] for t in deals) if deals else None,
               longest=longest,ann=ann,vol=vol,sharpe=mean(returns)*252/vol if vol else None,
               sortino=mean(returns)*252/down if down else None,calmar=ann*100/dd if ann is not None and dd else None,
               exposure=mean(exposure),maxExposure=max(exposure),empty=exposure.count(0),
               fill=entries/signals if signals else None,monthly=monthly)
    return deals,stats

def enrich(accounts,daily,prices,config=None):
    top=(config or {}).get("top",0)
    dates=[str(r[0]) for r in daily]
    for name,acc in accounts.items():
        events=acc['events']
        acc['deals'],acc['perf']=performance(acc['curve'],events)
        day_events=defaultdict(list)
        for i,e in enumerate(events):
            e['id']=i
            day_events[e['day'],e['code']].append(e)
        for t in acc['deals']:
            # 完成交易后才使用后验信息。卖出按柱开盘成交，排除该柱后续高低价。
            k=t['code']
            entry,exit_=events[t['buy']],events[t['sell']]
            a=dates.index(t['day'])
            b=dates.index(exit_['day'])
            updates={(e['day'],e['index']):e for e in events[t['buy']:t['sell']] if e['code']==k and e['kind'] in ('成交','权益')}
            cost=credit=hi=lo=0
            for d in dates[a:b+1]:
                for i,bar in enumerate(prices[k][d]):
                    if d==entry['day'] and i<entry['index']:continue
                    if d==exit_['day'] and i>=exit_['index']:break
                    e=updates.get((d,i))
                    if e:
                        qty=e['position']['qty']
                        if e['kind']=='权益':credit+=e['credit']
                        else:cost+=e['qty']*e['price']+e['fee']
                    hi=max(hi,100*((bar[1]*qty+credit)/cost-1))
                    lo=min(lo,100*((bar[2]*qty+credit)/cost-1))
            post=None
            if b+2<len(dates) and all(d in prices[k] for d in dates[b:b+3]):
                growth=prices[k][dates[b]][-1][3]/exit_['price']
                for d in dates[b+1:b+3]:
                    growth*=prices[k][d][-1][3]/prices[k][d][-1][6]
                post=round(100*(growth-1),3)
            t.update(mfe=round(hi,3),mae=round(lo,3),post=post)
        picks=[]
        held=set()
        for j,(d,watch,phase) in enumerate(daily[:-1]):
            trade=dates[j+1]
            pause=j and acc['curve'][j-1][6]
            for s,rank,k,note in watch:
                if s!=name:continue
                seq=prices[k][trade]
                ev=day_events[trade,k]
                entry=next((e for e in ev if e['cause']=='首次确认' and e['kind']=='成交'),None)
                blocked=next((e for e in ev if e['cause']=='首次确认' and e['kind']=='受阻'),None)
                status=('超出排名上限' if top and rank>top else '已开仓' if entry else '已有持仓' if k in held else '账户暂停' if pause else
                        blocked['detail'] if blocked else '全天无量' if not any(r[4] for r in seq) else '未满足盘中入口')
                after=[]
                price=1
                for n in range(1,11):
                    bars=prices[k].get(dates[j+n]) if j+n<len(dates) else None
                    price=price*bars[-1][3]/bars[-1][6] if bars and price else None
                    if n in (1,3,5,10):after.append(round((price-1)*100,3) if price else None)
                picks.append(dict(day=str(d),trade=trade,code=k,note=note,phase=phase,rank=rank,status=status,
                                  route=entry['route'] if entry else '',event=entry['id'] if entry else None,after=after))
            for e in events:
                if e['day']==trade and e['kind']=='成交':
                    if e['side']=='买':held.add(e['code'])
                    else:held.discard(e['code'])
        acc['picks']=picks
        acc['reasons']=Counter(p['status'] for p in picks)

