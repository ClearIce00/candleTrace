"""仅从封存的日结、采样柱和选股快照生成本机日报，不修改账户。"""
import json
from backtest import CASH, RULE, TIMES
from snapshot import ROOT


def baseline():
    result={}
    for mode in ('carry','study'):
        folders=[mode+str(y) for y in range(2022,2027)]
        folders.append('latest2026' if mode=='carry' else 'final2026')
        files=[ROOT/f/'汇总.json' for f in folders]
        if not all(f.exists() for f in files):
            continue
        stats=[json.loads(f.read_text('utf8')) for f in files]
        days=sum(s['stats']['days'] for s in stats)
        if not days or stats[-1]['stats']['end']!='2026-12-25':
            continue
        for key,_,_,_,ret,dd,_ in stats[-1]['rows']:
            result[key]=[ret,dd,days,geometric(ret,days)]
    return result


def geometric(ret,n):
    return 100*((1+ret/100)**(1/n)-1)


def movement(price,code,books,start):
    # 成交发生于执行柱开盘，第三根柱末为十五分钟。跨午休按交易分钟计。
    def change(i):
        if i>=len(books) or code not in books[i]:
            return None
        return round(100*(books[i][code][3]/price-1),4)
    return [change(start+2),change(start+5),change(47)]


def summarize(key,d,books,ref):
    from market_sync import load
    book=load('日结'+d,key)
    ledger=book['ledger']
    acc=book['accounts'][key.split('-')[0]]
    curve=acc['curve']
    if curve[-1][1]!=d or book['completed']!=48:
        raise ValueError('日结不完整 '+key)
    nav=curve[-1][2]
    prev=curve[-2][2] if len(curve)>1 else CASH
    ret=100*(nav/CASH-1)
    daily=100*(nav/prev-1)
    records=[]
    fills=[]
    fees=0
    for i,e in enumerate(acc['events']):
        if e['day']!=d:continue
        code=e['code']
        records.append([i,TIMES[e['index']],code,e['side'],e['kind'],e['cause'],e.get('price'),e.get('qty'),e.get('detail','')])
        if e['kind']=='成交':
            fees+=e['fee']
            fills.append([i,TIMES[e['index']],code,e['side'],e['price'],*movement(e['price'],code,books,e['index'])])
    risks=[]
    for code,h in ledger['held'].items():
        stop=h['price']*(1-RULE[h['s']][3]/100)
        flags=[]
        pending=ledger['pending'].get(code)
        if pending:flags.append('待'+pending[0]+' · '+pending[2])
        if h['locked']==d:flags.append('当日冻结')
        if code not in books[-1]:flags.append('末柱缺报')
        if h['mark']<=stop:flags.append('触及成本止损')
        risks.append([code,h['qty'],h['price'],h['mark'],100*(h['mark']/h['price']-1),
                      100*h['qty']*h['mark']/nav,stop,' / '.join(flags)])
    daily_mean=geometric(ret,len(curve))
    return dict(key=key,nav=nav,profit=nav-prev,daily=daily,total=ret,dd=acc['stats'][3],
                days=len(curve),fees=fees,cash=ledger['cash'],pause=ledger['pause'],
                pending=len(ledger['pending']),risk=risks,records=records,fills=fills,
                mean=daily_mean,ref=ref,gap=daily_mean-ref[3] if ref else None)


def build(d):
    from market_sync import load, path, write
    from paper import candidates, live_accounts
    state=load('日结'+d,'账户')
    if state['bars']!=48 or state['last']!=d or not path('模拟','收盘'+d).exists():
        raise ValueError('缺少完整收盘快照')
    keys=[r[0] for r in state['rows']]
    if sorted(keys)!=sorted(s+'-'+v for s,v in live_accounts):
        raise ValueError('日结账户不全')
    meta=load('模拟','行情'+d)
    close=load('模拟','选股'+d)
    tomorrow=candidates(close)
    books=[load('模拟柱',d+'-'+t) for t in TIMES]
    base=baseline()
    prior=meta['prior']
    yesterday=load('日报',prior)['rows'] if path('日报',prior).exists() else []
    last={r['key']:r for r in yesterday}
    rows=[]
    for key in keys:
        row=summarize(key,d,books,base.get(key))
        row.update(watch=state['watch'][key],picks=tomorrow[key],follow=[])
        for _,time,k,side,price,*_ in last.get(key,{}).get('fills',[]):
            change=None
            if k in books[-1] and k not in meta['actions']:
                change=100*(books[-1][k][3]/price-1)
            row['follow'].append([time,k,side,price,change])
        rows.append(row)
    rows.sort(key=lambda r:(-r['daily'],r['key']))
    report=dict(day=d,prior=prior,phase=close['daily'][2],pulse=state.get('pulse'),
                warnings=meta['warnings']+close.get('warnings',[]),rows=rows,
                empty=sum(not b for b in books))
    json.dumps(report,allow_nan=False)
    write('日报',d,report)
    return report


def dates():
    from market_sync import path
    return sorted((p.name[:10] for p in path('日报','').parent.glob('????-??-??.json.gz')),reverse=True)


def catch_up():
    from market_sync import load,path
    if not path('模拟','交易日').exists():return
    for d in load('模拟','交易日'):
        if not path('日报',d).exists() and path('模拟','选股'+d).exists() and path('日结'+d,'账户').exists():
            build(d)
        if path('日报',d).exists() and not path('周期报告',d).exists():
            from paper_period import publish
            publish(d)


if __name__=='__main__':
    catch_up()
    print('已生成日报',dates())
