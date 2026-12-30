"""只读追踪冻结样本。输出写入本机研究报告，不触碰实时账户。"""
import json
from duo import TIMES
DAY='2026-12-29'


def track():
    from live_feed import get_state,get
    from market_sync import load
    state=get_state()
    later=next((d for d in state['dates'] if d>DAY),None)
    bars=load('模拟柱',later+'-'+TIMES[0]) if later else {}
    close=load('模拟柱',DAY+'-'+TIMES[-1]) if get('行情'+DAY)['count']==48 else {}
    result=[]
    for row in state['rows']:
        key=row[0]
        events=next(iter(load('盘中模拟',key)['accounts'].values()))['events']
        for i,e in enumerate(events):
            if not (e['day']==DAY and e['index']<32 and e['kind']=='受阻' and
                    e['side']=='卖' and 'T+1' in e['detail']):continue
            k=e['code']
            buys=[x for x in events[:i] if x['day']==DAY and x['code']==k and x['kind']=='成交' and x['side']=='买']
            cost=sum(x['price']*x['qty']+x['fee'] for x in buys)
            bar=bars.get(k)
            opening=bar[0] if bar and bar[4] else None
            gap=round(100*(opening/bar[6]-1),3) if opening else None
            sell=next((x for x in events[i+1:] if x['day']>DAY and x['code']==k and x['kind']=='成交' and x['side']=='卖'),None)
            net=None
            if sell and sell['qty']==sum(x['qty'] for x in buys) and not get('行情'+sell['day'])['actions'].get(k):
                net=round(sell['price']*sell['qty']-sell['fee']-cost,2)
            final=close.get(k)
            mark=final[3] if final and final[4] else None
            result.append([key,k,e['route'],e['cause'],TIMES[events[e['signal']]['index']],e['position']['price'],
                           opening,gap,sell['day']+' '+TIMES[sell['index']] if sell else '待成交',
                           sell['price'] if sell else None,net,mark,
                           round(100*(mark/e['position']['price']-1),2) if mark else None])
    if len(result)!=29 or len({(r[0],r[1]) for r in result})!=29:raise ValueError('冻结样本不匹配')
    return dict(day=DAY,next=later,rows=result)


def publish():
    from advance import DEST
    from advance_report import publish as attach
    sample=track()
    attach(json.loads((DEST/'研究.json').read_text('utf8')),sample)
    return sample


def breakdown():
    # 按原股数拆分模拟损益。延迟卖出仅比柱开价，不假设一定能成交。
    from live_feed import get
    from market_sync import load
    sample=track()
    d=sample['next']
    if not d or get('行情'+d)['count']<13:
        raise ValueError('等待次日第十三根五分钟柱')
    bars=[load('模拟柱',d+'-'+TIMES[i]) for i in (3,6,12)]
    totals={}
    for key,k,_,_,_,_,opening,_,time,price,net,close,_ in sample['rows']:
        if time!=d+' '+TIMES[0] or None in (net,close,opening):
            raise ValueError('存在未完整匹配的次日首柱交易')
        events=next(iter(load('盘中模拟',key)['accounts'].values()))['events']
        sell,=[e for e in events if e['kind']=='成交' and e['side']=='卖' and
               e['code']==k and e['day']==d and e['index']==0]
        qty=sell['qty']
        fee=sell['fee']+sum(e['fee'] for e in events if e['day']==DAY and e['code']==k
                              and e['kind']=='成交' and e['side']=='买')
        if any(k not in b or not b[k][4] for b in bars):
            raise ValueError('延迟观察缺报价')
        row=[net+fee-(price-close)*qty,(opening-close)*qty,(price-opening)*qty,-fee,net,
             *[(b[k][0]-opening)*qty for b in bars]]
        totals[k]=[a+b for a,b in zip(totals.get(k,[0]*len(row)),row)]
    totals['合计']=[sum(col) for col in zip(*totals.values())]
    return {k:[round(v,2) for v in row] for k,row in totals.items()}


def quality():
    """按股票及入场柱合并重复信号，后验价格只用于诊断。"""
    from live_feed import Tape,get
    from market_sync import load
    tape=Tape(get('行情'+DAY))
    seen={}
    for key,k,*_ in track()['rows']:
        events=next(iter(load('盘中模拟',key)['accounts'].values()))['events']
        buy=next(e for e in events if e['day']==DAY and e['code']==k and e['kind']=='成交' and e['side']=='买')
        i=events[buy['signal']]['index']
        seq=tape[k]
        o,h,l,c,v,_,p,*_,sector=seq[i]
        avg=events[buy['signal']].get('avg')
        if not avg or not v or buy['index']!=i+1:raise ValueError('信号柱与成交柱不匹配')
        def move(j):
            return round(100*(seq[j][3]/buy['price']-1),2) if j<len(seq) and seq[j][4] else None
        row=[round(100*(c/avg-1),2),round(sector,2),round(100*(c/p-1)-sector,2),
             round(100*(c-l)/(h-l),1) if h>l else None,
             round(2*v/(seq[i-1][4]+seq[i-2][4]),2) if i>=2 and min(seq[i-1][4],seq[i-2][4]) else None,
             move(i+1),move(i+3),move(i+6),move(-1)]
        bucket=seen.setdefault((k,TIMES[i]),[])
        bucket.append(row)
    for (k,t),values in seen.items():
        if any(row!=values[0] for row in values):raise ValueError('同股同柱成交口径不同')
        print(k,t,len(values),*values[0])


if __name__=='__main__':
    import sys
    if '--quality' in sys.argv:
        print('股票 信号柱 账户数 距均价% 行业% 超额百分点 收盘位置% 相对量 买后5分% 15分% 30分% 收盘%')
        quality()
    elif '--gap' in sys.argv:
        print('股票 买入至收盘 隔夜 开盘至卖出 费用 净额 延后15分钟价差 延后30分钟价差 延后60分钟价差')
        for k,row in breakdown().items():print(k,*row)
    else:print(publish())
