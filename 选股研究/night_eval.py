"""固定排序与前两年选型的滚动检验。逐日账户不重置。"""
from statistics import mean
from collections import defaultdict
from night_trade import account,advance,ordered,live_day
from night import build,get,path,load,write
from snapshot import ROOT,HERE
from windows_run import windows,FIRST,LAST
import duckdb,json

from night_open import OPEN,history
MODES=['原序','热度','控偏离','突破复核']+OPEN


def breadth(root,year,end):
    # 09:45 只和前一交易日收盘比较，不以当天收盘是否入池过滤。
    key='广度'+end
    if path('晚选回放',key).exists():return load('晚选回放',key)
    db=duckdb.connect(config={'threads':3,'memory_limit':'1500MB'})
    db.execute("set enable_progress_bar=false")
    sql=f"""
    with prices as (select stock_code,date::date d,
        lag(close) over(partition by stock_code order by date) p
        from '{root}/daily.parquet' where date between '{year-1}-11-01' and '{end}'
        and regexp_full_match(stock_code,'(00|30|60|68)[0-9]{{4}}')),
    bars as (select date::date d,stock_code,close c from '{root}/5min_clean/year={year}/part-0.parquet'
        where datetime::time='09:45:00' and volume>0)
    select d,avg((c>p)::int) from bars join prices using(d,stock_code)
    where p>0 group by d having count(*)>=2000"""
    data={str(d):v for d,v in db.sql(sql).fetchall()}
    db.close()
    if not data:raise ValueError('缺少09:45全市场快照')
    write('晚选回放',key,data)
    return data


def source():
    days=[]
    for _,end in [*windows(FIRST,LAST),('2026-12-19','2026-12-25')]:
        values=breadth(ROOT if end<='2026-12-18' else ROOT/'新增',int(end[:4]),end)
        for r in load('晚选回放',end):
            r['wide']=values.get(r['day'])
            days.append(r)
    actions=defaultdict(dict)
    for root,a,b in [(ROOT,'2022-01-01','2026-12-18'),(ROOT/'新增','2026-12-19','2026-12-25')]:
        for k,d,c,f in duckdb.sql(f"""select stock_code,ex_date,coalesce(cash_dividend,0)/10,
            1+(coalesce(bonus_shares,0)+coalesce(transfer_shares,0))/10 from '{root}/dividends.parquet'
            where ex_date between '{a}' and '{b}' and progress='实施' and ann_date<=ex_date order by ann_date""").fetchall():
            actions[str(d)][k]=(c,f)
    for r in days:r['actions']=actions[r['day']]
    for d in get('交易日',[]):
        m=get('行情'+d)
        if m['count']!=48 or not get('选股'+d):break
        if m['prior']!=days[-1]['day']:raise ValueError('实采交易日不连续')
        keys={x['k'] for day in days[-5:] for x in day['rows']}
        r=build(d)
        r.update(live_day(m,keys),gap=bool(r['warnings']))
        days.append(r)
    assert all(a['day']<b['day'] for a,b in zip(days,days[1:]))
    return days


def labels(day):
    out={}
    for k,((ref,u,b),seq) in day['bars'].items():
        if ref<=0 or not seq[-1][4] or any(x[4]<=0 for x in seq):continue
        out[k]=(100*(max(x[1] for x in seq)/ref-1),100*(seq[-1][3]/ref-1))
    return out


def metrics(log):
    start=peak=log[0]['start']
    dd=0
    for row in log:
        peak=max(peak,row['nav'])
        dd=max(dd,1-row['nav']/peak)
    events=[x for row in log for x in row['events']]
    wins=[x[-1] for x in events if x[3]=='卖']
    stats=[]
    for n in (1,3,5):
        v=[x for row in log for x in row['test'][:n] if x is not None]
        stats.append([len(v),round(100*mean(x[0]>=5-1e-8 for x in v),2) if v else None,
                      round(mean(x[1] for x in v),2) if v else None])
    return dict(ret=round(100*(log[-1]['nav']/start-1),2),dd=round(dd*100,2),stats=stats,
                sells=len(wins),win=round(100*mean(x>0 for x in wins),2) if wins else None,
                missing=sum(row['missing'] for row in log),days=len(log))


def recover(day,k,p):
    d=day['day']
    if d>'2026-12-25':
        day['bars'].update(live_day(get('行情'+d),{k})['bars'])
        return
    file=(ROOT if d<='2026-12-18' else ROOT/'新增')/f'5min_clean/year={d[:4]}/part-0.parquet'
    db=duckdb.connect(config={'threads':2})
    try:
        rows=db.execute("""select strftime(datetime,'%H%M'),open,high,low,close,volume,amount
            from read_parquet(?) where stock_code=? and date::date=? order by datetime""",[str(file),k,d]).fetchall()
    finally:db.close()
    if not rows:return
    from backtest import TIMES
    div,scale=day['actions'].get(k,(0,1))
    ref=round((p['last']-div)/scale+1e-9,2)
    pct=20 if k.startswith(('30','68')) else 10
    limits=[(round(ref*100)*(100+x)+50)//100/100 for x in (pct,-pct)]
    seq={t:[v or 0 for v in vals] for t,*vals in rows}
    day['bars'][k]=[[ref,*limits],[seq.get(t,[0]*6) for t in TIMES]]


def run(days):
    history(days)
    accounts={m:account() for m in MODES+['滚动','早盘滚动']}
    logs={m:[] for m in accounts}
    folds={}
    early={}
    audit={m:dict(hits=0,open=0,early=0,fade=0,bought=0) for m in accounts}
    for j,(prior,day) in enumerate(zip(days,days[1:]),1):
        year=int(day['day'][:4])
        if year>=2024 and year not in folds:
            train={m:metrics([r for r in logs[m] if year-2<=int(r['d'][:4])<year]) for m in MODES[:3]}
            folds[year]=max(train,key=lambda m:train[m]['ret']-train[m]['dd'])
            candidates={m:metrics([r for r in logs[m] if year-2<=int(r['d'][:4])<year]) for m in OPEN[:-1]}
            early[year]=max(candidates,key=lambda m:candidates[m]['ret']-candidates[m]['dd'])
        observed=labels(day)
        for key,state in accounts.items():
            if key.endswith('滚动') and year<2024:continue
            mode=folds[year] if key=='滚动' else early[year] if key=='早盘滚动' else key
            start=state['nav']
            miss=sum(k not in day['bars'] for k in state['book'])
            for k,p in state['book'].items():
                if k not in day['bars'] and p['entry']<days[max(0,j-5)]['day']:
                    recover(day,k,p)
            advance(state,prior,day,mode)
            picks=ordered(prior['rows'],mode)[:5]
            test=[observed.get(x['k']) for x in picks]
            for x in picks[:3]:
                k=x['k']
                if k not in observed or observed[k][0]<5-1e-8:continue
                (ref,_,_),seq=day['bars'][k]
                stat=audit[key]
                stat['hits']+=1
                stat['open']+=int(seq[0][0]>ref*1.05)
                stat['early']+=int(max(b[1] for b in seq[:3])>=round(ref*1.05,8))
                stat['fade']+=int(observed[k][1]<0)
                stat['bought']+=int(any(e[2]==k and e[3]=='买' for e in state['events']))
            logs[key].append(dict(d=day['day'],start=start,nav=state['nav'],events=state['events'],test=test,missing=miss))
    result=dict(begin=days[0]['day'],end=days[-1]['day'],days=len(days),gaps=sum(r['gap'] for r in days),
                wideMissing=sum(r['wide'] is None for r in days),empty=sum(not r['rows'] for r in days),folds=folds,early=early,coverage={k:sum(x.get(k) is not None for r in days[:-1] for x in r['rows']) for k in ('main','pressure','quality','leader')},models={})
    for key,log in logs.items():
        annual={y:metrics([r for r in log if r['d'].startswith(y)]) for y in sorted({r['d'][:4] for r in log})}
        result['models'][key]=dict(total=metrics(log),annual=annual,audit=audit[key],
            comparable=metrics([r for r in log if r['d']>='2024']),events=[x for row in log for x in row['events']])
        write('晚选验证',key,log)
    return result


if __name__=='__main__':
    result=run(source())
    print(result['folds'])
    for k,x in result['models'].items():print(k,x['total'],x['comparable'])
    (HERE.parent/'docs/night.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1),'utf8')
