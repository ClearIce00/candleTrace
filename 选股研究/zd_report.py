"""按交易日独立回放，保存成交节点和配对检验。"""
from collections import defaultdict
from zd import TRIALS,Account,PLANS,entries,TIMES
from zd_cache import DEST,read,TAGS
from duo import read as reference,HERE,EXTRA_DAY
from core_run import DEST as CORE,END
from advance_report import walk,metrics,actions,verify_limit,explain
from advance_report import publish

BASE='ZD-Base'
PEER='S78-早退基线'


def admitted(m,benchmark):
    o=m['2024起']
    ref=benchmark['2024起']
    return (m['全期']['ret']>0 and m['全期']['dd']<=12 and o['ret']>0 and
            sum(m[str(y)]['ret']>0 for y in range(2024,2027))>=2 and
            o['ret']-o['dd']>ref['ret']-ref['dd'])


def build():
    from market_sync import path,load
    from live_feed import Tape
    extra=[]
    for d in (EXTRA_DAY,END):
        if not path('模拟','行情'+d).exists() or not (CORE/(d+'.gz')).exists():break
        meta=load('模拟','行情'+d)
        if meta['count']!=48:break
        extra.append(d)
    divs=actions(bool(extra))
    books=[Account(k) for k in PLANS]
    paths=defaultdict(lambda:([],[]))
    charts={}
    missing=set()
    coverage=0
    def process(d,pool,top,bars):
        nonlocal coverage
        coverage+=bool(pool)
        signals={v:entries(pool,bars,v) for v in (True,False)}
        for book in books:
            start=len(book.nodes)
            book.day(d,pool,top,bars,divs[d],signals['动态线' in book.options])
            for _,t,k,*_ in book.nodes[start:]:
                charts[d+k]=[r[:4] if r[4] else None for r in bars[k][1]]
    for tag in TAGS+extra:
        core=reference(tag,CORE)
        for k in (PEER,'S78-早退高开等待','S78-动态高开等待'):
            paths[k][0].extend(core[k]['curve'])
            paths[k][1].extend(core[k]['fills'])
        if tag in TAGS:
            cache=read(tag)
            missing.update(cache['missing'])
            for day in cache['days']:process(*day)
            tail=cache['tail']
            del cache,day
        else:
            meta=load('模拟','行情'+tag)
            if meta['prior']!=tail['day']:raise ValueError('增量断档')
            tape=Tape(meta)
            divs[tag]=meta['actions']
            pool,top=tail['pool']
            codes={k for book in books for k in book.book}|set(pool)
            codes.update(k for x in pool.values() for k in x[1])
            codes.update(k for book in books for p in book.book.values() for k in p['peers'])
            bars={k:[tape[k][0][6:9],[r[:6] for r in tape[k]]] for k in codes if k in tape.keys()}
            process(tag,pool,top,bars)
            tail=dict(day=tag,pool=({},[]))
            missing.add(tag)
        print(tag,'累计成交',[len(b.nodes) for b in books],flush=True)
    for k,s in [('S7-regime','S7'),('S8-Core','S8')]:
        for tag in TAGS+extra:
            if tag==END:
                from cap_run import Rows
                from backtest import simulate
                from core_live import pool as watch
                c,f=Rows(),Rows()
                simulate(s,[watch(load('模拟','选股'+EXTRA_DAY),s),(END,[],'')],[],f,c,markets={END:tape},
                         actions={(END,x):v for x,v in divs[END].items()},
                         config=dict(three_only=True,audit=True,resume=item['ledger'],cooldown=5 if s=='S8' else 0))
                for r in f:
                    _,day,t,x,side,_,qty,price,*_=r
                    r.append(round(abs(price-tape[x][TIMES.index(t)][0])*qty,6))
                item=dict(curve=c,fills=f)
            else:item=reference(tag)[s+'-原预算']
            paths[k][0].extend(item['curve'])
            paths[k][1].extend(item['fills'])
    for b in books:paths[b.name]=b.curve,b.fills
    dates=[r[1] for r in books[0].curve]
    if len(dates)!=1207+len(extra) or dates!=sorted(set(dates)):raise ValueError('交易日异常')
    rows={}
    for k,(c,f) in paths.items():
        if dates!=[r[1] for r in c]:raise ValueError('基准错期')
        verify_limit(c,f)
        rows[k]=dict(metrics=metrics(c,f),groups=explain(c,f,divs),base=PEER if k==BASE else BASE)
    for b in books:
        r=rows[b.name]
        r.update(nodes=b.nodes,passed=admitted(r['metrics'],rows[PEER]['metrics']))
        print(b.name,r['passed'],r['metrics']['全期'])
    for label in TRIALS:rows['ZD-'+label]['base']='ZD-统一'
    tests=walk({k:r for k,r in rows.items() if k.startswith('ZD') or k==PEER},
               lambda k:PEER if k==PEER else rows[k]['base'])
    result=dict(rows=rows,tests=tests,end=dates[-1],days=len(dates),coverage=coverage,
                missing=sorted(missing.intersection(dates)),charts=charts,times=TIMES)
    from zd_audit import audit
    unified=next(b for b in books if b.name=='ZD-统一')
    result['audit']=audit(unified.nodes,unified.fills,charts,dates,divs)
    publish(result,field='zd')


if __name__=='__main__':
    if any(not (DEST/(tag+'.gz')).exists() for tag in TAGS):
        import subprocess,sys
        subprocess.run([sys.executable,HERE/'zd_cache.py'],check=True)
    build()
