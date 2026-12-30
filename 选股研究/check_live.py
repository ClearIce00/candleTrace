"""在临时目录中用真实历史柱测试采样边界和全部个独立账户，不写盘中资金。"""
from functools import lru_cache
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import market_sync as cache
from live_feed import update,slot,sealbar,Tape,now,session,TZ
from live_screen import roll,financial_base
from paper import *
from datetime import datetime,timedelta
from live_feed import fresh

def check_gate():
    rise=[0,0,0,11,0,0,10]
    book=dict.fromkeys(range(2999),rise)
    assert not opening_gate(book,3000)[3]
    book[2999]=rise
    assert opening_gate(book,3000)[3]
    assert not opening_gate(book,4000)[3]
    print('大盘门槛与缺报保护通过')


def check_sampling():
    # 使用上个交易日的真实累计快照验证增量和断线；测试时间只在内存重标。
    q=load('模拟','快照')['quotes']
    k='600000'
    r=q[k].copy()
    r[2]='093401'
    t=datetime.strptime(r[1]+r[2],'%Y-%m-%d%H%M%S').replace(tzinfo=TZ)
    assert session(t) and fresh(r,t) and not fresh(r,t+timedelta(seconds=91))
    assert [slot(x) for x in ('093000','093500','113000','120000','130000','150000')]==[0,1,23,None,24,47]
    track=dict(ticks={},open={},count=0)
    update(track,{k:r},t)
    assert not track['open']
    r[2]='093418'
    r[8]+=100
    r[9]+=r[3]*100
    update(track,{k:r},t+timedelta(seconds=17))
    update(track,{k:r},t+timedelta(seconds=17))
    assert track['open']['0'][k][4]==100
    track['count']=1
    r[2]='093439'
    update(track,{k:r},t+timedelta(seconds=38))
    assert track['open']['0'][k][4]==100
    print('午休、开收盘、重复及迟到报价核对通过')

def check_roll():
    q=load('模拟','快照')['quotes']
    d=dates[-1]
    if load('模拟','快照')['info']['day']!=d:return
    seed=load('模拟','预热')
    seed['history'].pop()
    for k in load('沪深京',d):
        if seed['series'].get(k):seed['series'][k].pop()
    for g in seed['groups'].values():
        for tag in list(g):
            if g[tag]>=len(dates)-1:del g[tag]
    seed['number']=len(dates)-2
    extra=load('涨停',d),[],[],[]
    extra=({k:v[:5] for k,v in extra[0].items()},[],[],[])
    item=roll(d,q,seed,extra,{'breadth':[.5]})
    print('收盘预选',len(item['daily'][1]),len(candidates(item)))
    assert len(item['daily'][1])>500


@lru_cache(maxsize=1)
def real_fixture():
    if (cache.BASE/'五分钟.npy').exists():return Market(),idx,days
    # 新安装可直接读取同日期的沪深五分钟分区，避免要求旧版全年矩阵。
    from reproduce import inputs
    market,index,*_=inputs(('2026-10-16','2026-10-19'),True)
    return market,index,market.days


def fixture_picks(index):
    picks=load('统计','候选')
    if index is idx:return picks
    return [[d,[r for r in rows if r[2] in index],phase] for d,rows,phase in picks]


def check_tape():
    d='2026-10-16'
    j=days.index(d)
    market,index,calendar=real_fixture()
    position=calendar.index(d)
    q=market.refs[position]
    meta=dict(d=d,refs={k:q[n,:5].tolist() for k,n in index.items() if q[n,0]>0},count=8)
    picks=fixture_picks(index)
    items=[dict(daily=picks[i],breadth=[.7,.7],strong=list(index)) for i in (j,j+1)]
    # 只提取真实前八根柱，不把未来行情给盘中计算。
    books=[]
    for i in range(8):
        rows={k:[*market.raw[position,n,i].tolist(),*q[n,:3].tolist()] for k,n in index.items() if q[n,0]>0 and market.raw[position,n,i,4]>0 and market.raw[position,n,i,5]>0}
        books.append(sealbar(rows))
    corp=actions()
    with TemporaryDirectory() as folder,patch.object(cache,'BASE',Path(folder)):
        for t,book in zip(TIMES,books):write('模拟柱',d+'-'+t,book)
        results=[]
        for size in (4,8,8):
            meta['count']=size
            tape=Tape(meta)
            state=run('校验',items,{d:tape},corp,{d:size})
            assert len(state['rows'])==len(accounts)==len(set(accounts))
            events={}
            for s,v in accounts:
                key=s+'-'+v
                result=load('校验',key)
                a=result['accounts'][s]
                events[key]=a['events']
                ledger=result['ledger']
                nav=ledger['cash']+sum(x['mark']*x['qty'] for x in ledger['held'].values())
                assert abs(nav-a['curve'][-1][2])<.01
                for e in a['events']:
                    assert e['index']<size
                    if e.get('price'):
                        assert e['index']>a['events'][e['signal']]['index'] and tape[e['code']][e['index']][4]>0
            results.append(events)
        assert results[1]==results[2]
        for key,a in results[0].items():
            def fills(ev):return [e for e in ev if e.get('price') and e['index']<4]
            assert fills(a)==fills(results[1][key])
        print('全部账户前缀与重启一致，前八柱成交',sum(bool(e.get('price')) for a in results[1].values() for e in a))
def check_resume():
    market,index,_=real_fixture()
    picks=fixture_picks(index)
    j=days.index('2026-10-16')
    items=[dict(daily=picks[i],breadth=[.7,.7],strong=list(index)) for i in range(j,j+3)]
    corp=actions()
    with TemporaryDirectory() as folder,patch.object(cache,'BASE',Path(folder)):
        run('完整',items,market,corp,{})
        run('盘中模拟',items[:2],market,corp,{})
        run('分段',items[1:],market,corp,{},'日结'+days[j])
        for s,v in accounts:
            key=s+'-'+v
            a=load('完整',key)
            b=load('分段',key)
            for k in ('accounts','ledger'):assert a[k]==b[k],(key,k)
        print('跨日接续与连续回放全部组逐笔一致')
if __name__=='__main__':
    check_gate()
    check_sampling()
    check_roll()
    check_tape()
    check_resume()
