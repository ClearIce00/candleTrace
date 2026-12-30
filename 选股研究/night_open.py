"""收盘因子仅使用选股日五分钟行情。主力口径与方向成交额分列。"""
from market_sync import load,path,write
from night_flow import GROUP,published
from snapshot import ROOT

OPEN=['早五','早十','早十五','龙头','承接评分','方向流','回踩确认','主力验证']


def enrich(rows,quotes,d):
    for r in rows:
        k=r['k']
        seq=quotes.get(k,[])
        r['pressure']=None
        r['main']=published(d,k,r['c']).get('ratio')
        if path(GROUP,d+k).exists():
            r['main']=(load(GROUP,d+k).get('flow') or {}).get('ratio',r['main'])
        heat,strength,amount,close,trend,votes,wide=r['factors']
        r['leader']=round(heat+strength+votes+close,2)
        r['quality']=None
        if len(seq)!=48 or any(not all(b) or min(b)<=0 for b in seq):continue
        total=sum(b[3] for b in seq)
        r['pressure']=round(100*sum(a*((c>o)-(c<o)) for o,c,v,a in seq)/total,2)
        # 用收盘位置、流动性、相对均价和尾盘稳定度减去过度偏离。
        avg=total/sum(b[2] for b in seq)
        r['quality']=round(max(0,close*2+amount*2+20*(r['c']>=avg)+20*(r['c']>=seq[-6][1])
                                  -100*max(0,r['c']/r['line']-1)),1)


def history(days):
    import duckdb
    db=duckdb.connect(config={'threads':3,'memory_limit':'1GB'})
    db.execute('set enable_progress_bar=false')
    for year in range(2022,2027):
        for extra in ([False,True] if year==2026 else [False]):
            group=[r for r in days if int(r['day'][:4])==year and (r['day']>'2026-12-18')==extra and r['day']<='2026-12-25']
            key=str(year)+str(extra)
            if not path('晚选量价',key).exists():
                db.execute('create or replace temp table picks(d date,k varchar)')
                db.executemany('insert into picks values (?,?)',[(r['day'],x['k']) for r in group for x in r['rows']])
                root=ROOT/'新增' if extra else ROOT
                file=root/f'5min_clean/year={year}/part-0.parquet'
                book={}
                for d,k,*b in db.execute("""select d,k,open,close,volume,amount from read_parquet(?)
                    join picks on stock_code=k and date=d order by d,k,datetime""",[str(file)]).fetchall():
                    book.setdefault(str(d),{}).setdefault(k,[]).append(b)
                write('晚选量价',key,book)
            book=load('晚选量价',key)
            for r in group:enrich(r['rows'],book.get(r['day'],{}),r['day'])
    db.close()
    for r in days:
        if r['day']>'2026-12-25':live(r)


def live(report):
    d=report['day']
    meta=__import__('live_feed').get('行情'+d)
    if not meta:return
    from live_feed import Tape
    tape=Tape(meta)
    enrich(report['rows'],{r['k']:[[x[0],x[3],x[4],x[5]] for x in tape[r['k']]]
           for r in report['rows'] if r['k'] in meta['refs']},d)
