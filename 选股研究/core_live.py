"""独立观察账户。从首次启动时最近的完整收盘起算，不写入原模拟目录。"""
from backtest import simulate,CASH,TIMES
from cap_run import Rows
from versions import market_ok

GROUP='核心观察'
ACCOUNTS={'S78-早退':('S78',{}),'S78-动态早退':('S78',dict(allocation=20,reduce=True)),
          'S78-早退高开等待':('S78',dict(gap_wait='高开')),
          'S78-动态高开等待':('S78',dict(gap_wait='高开',allocation=20,reduce=True)),
          'S78-早退不加仓':('S78',dict(no_add=True)),
          'S78-动态不加仓':('S78',dict(no_add=True,allocation=20,reduce=True)),
          'S7-早退不加仓':('S7',dict(no_add=True))}


def pool(item,s):
    d,p,phase=item['daily']
    ok=market_ok('regime',item['breadth'],phase)
    return d,[r for r in p if ok and (r[0]==s or s=='S78' and r[0] in ('S7','S8'))],phase


def start(item,accounts=ACCOUNTS):
    day=item['daily'][0]
    return dict(start=day,day=day,count=0,warnings=item.get('warnings',[]),rows={
        k:dict(nav=CASH,cash=CASH,ret=0,dd=0,ledger={},events=[],picks=pool(item,s)[1])
        for k,(s,_) in accounts.items()})


def advance(prev,item,meta,tape,accounts=ACCOUNTS):
    day=meta['d']
    if prev['day']!=meta['prior'] or item['daily'][0]!=prev['day']:raise ValueError('核心行情断档')
    rows={}
    for k,(s,opt) in accounts.items():
        ledger={}
        cfg=dict(opt,three_only=True,fragile=True,audit=True,bars={day:meta['count']},
                 ledger=ledger,resume=prev['rows'][k]['ledger'])
        if opt.get('breadth_cap'):
            cfg['breadth_cap']={prev['day']:item['breadth']}
        fills,curve,events,nodes=Rows(),Rows(),[],[]
        def record(**e):
            if e['kind'] in ('信号','成交','受阻'):
                if e['kind']=='成交' and accounts is not ACCOUNTS:
                    nodes.append([day,TIMES[e['index']],e['code'],e['side'],e['qty'],e['price'],'',
                                  '买入满15分钟，高于成本与均价后下一柱加仓' if e['cause']=='趋势加仓' else e['cause'],
                                  None,e['route']])
                events.append([TIMES[e['index']],e['code'],e['side'],e['kind'],e['cause'],
                               e.get('price',tape[e['code']][e['index']][3]),e['detail']])
        watch=pool(item,s)
        simulate(s,[watch,(day,[],'')],[],fills,curve,record,markets={day:tape},
                 actions={(day,c):v for c,v in meta['actions'].items()},config=cfg)
        _,_,nav,cash,n,dd,*_=curve[-1]
        if n>3 or cash<0:raise ValueError('账户越界')
        rows[k]=dict(nav=nav,cash=cash,ret=100*(nav/CASH-1),dd=dd,ledger=ledger,events=events,picks=watch[1])
        if accounts is not ACCOUNTS:rows[k]['nodes']=nodes
    return dict(start=prev['start'],day=day,count=meta['count'],rows=rows,
                warnings=item.get('warnings',[])+meta.get('warnings',[]))


def sync(group=GROUP,accounts=ACCOUNTS):
    from live_feed import Tape,get
    from market_sync import load,path,write
    timeline=get('交易日',[])
    if not path(group,'当前').exists():
        if not timeline:return
        d=timeline[-1]
        if group in ('双柱观察','恢复观察','双重恢复','仓位33','广度66') and get('行情'+d)['count']<48:
            d=get('行情'+d)['prior']
        item=get('选股'+d)
        if not item or get('行情'+d)['count']!=48:return
        initial=start(item,accounts)
        write(group,d,initial)
        write(group,'当前',initial)
    state=load(group,'当前')
    for day in timeline:
        if day<state['day'] or day==state['start'] or day==state['day'] and state['count']==48:continue
        meta=get('行情'+day)
        if not meta or not meta['count']:continue
        if day==state['day'] and meta['count']<=state['count']:continue
        prior=meta['prior']
        state=advance(load(group,prior),get('选股'+prior),meta,Tape(meta),accounts)
        if meta['count']==48:write(group,day,state)
        write(group,'当前',state)


def sync_timing():
    from timing import LIVE
    sync('加仓观察',LIVE)


def sync_double():
    from timing import OBSERVE
    sync('双柱观察',OBSERVE)


def sync_recovery():
    from timing import RECOVERY_LIVE
    sync('恢复观察',RECOVERY_LIVE)


def sync_wide():
    from timing import WIDE_LIVE
    sync('广度66',WIDE_LIVE)


def sync_size():
    from timing import SIZE_LIVE
    sync('仓位33',SIZE_LIVE)


def sync_both():
    from timing import BOTH_LIVE
    sync('双重恢复',BOTH_LIVE)


if __name__=='__main__':sync()
