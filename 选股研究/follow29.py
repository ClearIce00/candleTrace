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


if __name__=='__main__':print(publish())
