"""晚选独立账户。历史和盘中使用同一个逐柱决策函数。"""
from functools import lru_cache
from night_open import OPEN
from backtest import TIMES,audited_fill
from market_sync import load,write,path
from live_feed import get,Tape

ACCOUNT='晚选账户'
START=1000000


def account():
    return dict(cash=START,book={},nav=START,events=[],watch={},day='',count=0)


def ordered(rows,mode):
    if mode=='主力验证' and any(r.get('main') is None for r in rows):return []
    if mode in OPEN:
        field={'龙头':'leader','承接评分':'quality','方向流':'pressure','主力验证':'main'}.get(mode)
        if not field:return rows
        return sorted([r for r in rows if r.get(field) is not None],key=lambda r:-r[field])
    if mode=='原序':return rows
    if mode=='突破复核':return sorted(rows,key=lambda r:(r['kind']!='突破',-r['score']))
    if mode=='控偏离':return sorted(rows,key=lambda r:-(r['score']-100*max(0,r['c']/r['line']-1)))
    return sorted(rows,key=lambda r:-r['score'])


def valid(b):
    o,h,l,c,v,a=b
    return v>0 and a>0 and 0<l<=min(c,o)<=max(c,o)<=h


def opening(seq,i,ref,u,mode):
    part=seq[:i+1]
    if not all(valid(x) for x in part):return '采样不完整'
    o,h,l,c,v,a=part[-1]
    avg=sum(x[5] for x in part)/sum(x[4] for x in part)
    if not ref<c<=ref*1.05 or c>=u or c<=o or c<=avg:return '涨幅或均价未确认'
    if i and c<=part[-2][3]:return '未抬高'
    if mode=='回踩确认' and (l>avg or v<=(part[0][4]+part[1][4])/2):return '未放量回踩收回'
    return '确认，等待下一柱'


def sell_signal(rule,i,seq,ref):
    # 只读前面已结束的柱。首柱开价只是集合竞价的价格代理。
    if rule=='竞价代理':return '预设竞价退出 · 首柱开价代理'
    if rule=='开盘':return '开盘五分钟后退出' if i>=1 else ''
    if i<3:return ''
    if rule!='续持':return '次日09:45到时退出'
    if i>=24:return '续持至午后首柱'
    past=seq[:i]
    if not all(valid(b) for b in past):return '续持数据不全'
    avg=sum(b[5] for b in past)/sum(b[4] for b in past)
    if past[-1][3]<=max(ref,avg):return '失守昨收或均价'
    return ''


def advance(state,report,day,mode='热度',*,tail=False,exit_rule='定时'):
    d=day['day']
    book=state['book']
    cash=state['cash']
    if state['day']!=d:
        state.update(day=d,count=0,watch={},events=[])
        for k,p in book.items():
            div,ratio=day.get('actions',{}).get(k,(0,1))
            cash+=p['qty']*div
            p['bonus']=p.get('bonus',0)+p['qty']*div
            p['qty']=round(p['qty']*ratio)
            p['last']=(p['last']-div)/ratio
    rows=ordered(report['rows'],mode)
    early=mode in OPEN
    times=({'早五':(0,),'早十五':(2,),'回踩确认':(2,)}.get(mode,(1,)) if early else (2,5))
    if tail:times=(43,)
    watch=state['watch']
    bars=day['bars']
    count=day.get('count',48)
    for i in range(state['count'],count):
        for k in list(book):
            p=book[k]
            if k not in bars:continue
            (ref,u,b),seq=bars[k]
            o,h,l,c,v,a=seq[i]
            if not valid(seq[i]):continue
            p['last']=c
            if p['entry']==d:continue
            if not p.get('exit'):p['exit']=sell_signal(exit_rule,i,seq,ref)
            if not p.get('exit') or o<=b or v*.05<p['qty']:continue
            price=audited_fill(o,h,l,u,b,False,.001)
            gross=price*p['qty']
            net=gross-max(5,gross*.0003)-gross*(.001 if d<'2023-08-28' else .0005)
            cash+=net
            state['events'].append([d,TIMES[i],k,'卖',price,p['qty'],p['exit'],round(net-p['cost']+p.get('bonus',0),2)])
            del book[k]
        for rank,r in enumerate(rows):
            k=r['k']
            if k not in bars:
                watch[k]='无有效行情'
                continue
            (ref,u,b),seq=bars[k]
            o,h,l,c,v,a=seq[i]
            if i==0:watch[k]='09:35 开盘偏离过大' if o>ref*1.05 else '等待'+TIMES[times[0]]+'确认'
            if early and i in times and not watch.get(k,'').startswith('09:35'):
                watch[k]=opening(seq,i,ref,u,mode)
            if not early and i in times and not watch.get(k,'').startswith(('已买','09:35','持仓')):
                reason=''
                if mode=='突破复核' and r['kind']!='突破':reason='只验证突破'
                elif mode=='突破复核' and i==2:reason='等待10:00复核'
                elif mode=='突破复核' and c<=max(x[1] for x in seq[:3]):reason='未越过前15分钟高点'
                elif day['wide'] is None or day['wide']<=.55:reason='09:45广度不足或缺报'
                elif not all(valid(x) for x in seq[:i+1]):reason='采样不完整'
                elif not ref<c<=ref*1.05 or c<=seq[i-1][3]:reason='未温和走强'
                elif c*sum(x[4] for x in seq[:i+1])<=sum(x[5] for x in seq[:i+1]):reason='未站上分时均价'
                elif r['kind']=='突破' and c<=r['h']*ref/r['c']:reason='未突破昨高'
                elif r['kind']!='突破' and min(x[2] for x in seq[:i+1])>(r['line']/r['c'] if r['kind']=='回踩' else 1)*ref*1.01:reason='未见回踩'
                watch[k]=reason or '确认，等待下一柱'
            if rank>=3 and watch.get(k)=='确认，等待下一柱':
                watch[k]='确认但排位在前三之外'
            if i-1 not in times or watch.get(k)!='确认，等待下一柱':continue
            if k in book or len(book)>=3:
                watch[k]='持仓限制'
                continue
            if not valid(seq[i]) or o>=u or o>ref*1.05 or o<=ref:
                watch[k]='跳空或涨停，跳过'
                continue
            price=audited_fill(o,h,l,u,b,True,.001)
            qty=int(min(v*.05,min(cash,state['nav']*.30)/(price*1.001))//100)*100
            gross=price*qty
            cost=gross+max(5,gross*.0003)
            if not qty or cost>cash:
                watch[k]='流动性或资金不足'
                continue
            cash-=cost
            book[k]=dict(qty=qty,entry=d,last=c,cost=cost)
            watch[k]='已买 · 当日锁定'
            state['events'].append([d,TIMES[i],k,'买',price,qty,TIMES[i-1]+' '+('量价' if early else r['kind'])+'确认 · '+mode,None])
    state.update(count=count,cash=cash,nav=cash+sum(x['qty']*x['last'] for x in book.values()))


def live_day(meta,keys):
    tape=Tape(meta)
    wide=None
    if len(tape.bars)>=3:
        votes=[x[3]>x[6] for x in tape.bars[2].values() if x[4]>0 and x[6]>0]
        if len(votes)>=.8*len(meta['refs']) and votes:wide=sum(votes)/len(votes)
    return dict(day=meta['d'],count=len(tape.bars),actions=meta['actions'],wide=wide,
                bars={k:[meta['refs'][k][:3],[x[:6] for x in tape[k]]] for k in keys if k in meta['refs']})


def monitor():
    from night import BOOK
    from night_open import live
    days=get('交易日',[])
    if not days:return
    d=days[-1]
    if path(BOOK,d).exists() and (not path('晚选因子',d).exists() or any(r.get('main') is None for r in load('晚选因子',d)['rows'])):
        report=decorate(load(BOOK,d))
        live(report)
        write('晚选因子',d,report)
    cache={}
    for mode in ['原序']+OPEN:
        follow(mode,ACCOUNT if mode=='原序' else ACCOUNT+mode,cache)


def follow(mode,folder,cache):
    from night import BOOK
    days=get('交易日',[])
    if not days:return
    if not path(folder,'当前').exists():write(folder,'当前',account())
    state=load(folder,'当前')
    for d in days:
        if d<state['day']:continue
        meta=get('行情'+d)
        prior=meta['prior']
        if not meta['count'] or (not path(BOOK,prior).exists() and not state['book']):continue
        if d==state['day'] and state['count']>=meta['count']:continue
        report=decorate(load(BOOK,prior)) if path(BOOK,prior).exists() else dict(rows=[])
        if mode in OPEN and report['rows']:
            if not path('晚选因子',prior).exists():
                from night_open import live
                live(report)
                write('晚选因子',prior,report)
            report=load('晚选因子',prior)
        keys=frozenset(state['book'])|{x['k'] for x in report['rows']}
        if (d,keys) not in cache:cache[d,keys]=live_day(meta,keys)
        day=cache[d,keys]
        advance(state,report,day,mode)
        state['wide']=day['wide']
        state['source']=prior
        write(folder,d,state)
        write(folder,'当前',state)


@lru_cache(maxsize=31)
def old_scores(d):
    from night import build
    return {r['k']:r for r in build(d)['rows']}


def decorate(item):
    if any('score' not in r for r in item['rows']):
        computed=old_scores(item['day'])
        for r in item['rows']:
            if r['k'] in computed:r.update({k:computed[r['k']][k] for k in ('score','factors')})
    return item
