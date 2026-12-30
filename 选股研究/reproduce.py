"""沪深固定季度复现。预热期不交易，按信号时点使用历史行业。"""
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache
from datetime import date,timedelta
import gzip
import json
import math
import os
import duckdb
import numpy as np
import snapshot
from snapshot import ROOT
from bar_session import Session
from day_inputs import prepare
from dashboard import evaluate, ALL, RULE
from versions import variants, configs, screen, gtests, holds
from exit_trials import trials
from cycle_rules import labels, setup


class Market:
    @lru_cache(maxsize=260)
    def __getitem__(self, d):
        return Session(self, self.days.index(d))


def inputs(window=None,audit=False,observer=None,ranks=None):
    begin,end=window or ('2026-07-01','2026-09-30')
    year=int(begin[:4])
    announcements,sectors=snapshot.prepare([year] if window else None)
    print('核对沪深日线、分红、涨停和行业区间', flush=True)
    m = Market()
    source=snapshot.extension() if audit and begin>'2026-12-18' else ROOT
    m.source = source.as_posix().replace("'", "''")
    db = duckdb.connect(config={'threads':2, 'memory_limit':'1GB'})
    first=str(date.fromisoformat(begin)-timedelta(days=100)) if window else '2026-04-01'
    dates = [str(r[0]) for r in db.sql(f"""select distinct date::date from '{m.source}/daily.parquet'
        where date between '{first}' and '{end}' order by 1""").fetchall()]
    codes = [r[0] for r in db.sql(f"""select distinct stock_code from '{m.source}/daily.parquet'
        where date between '{first}' and '{end}' and regexp_full_match(stock_code,'(00|30|60|68)[0-9]{{4}}') order by 1""").fetchall()]
    idx = {k:i for i,k in enumerate(codes)}
    m.universe = set(codes)
    start = bisect_right(dates,begin)-int(begin in dates)-6
    if start+6>=len(dates):
        print('区间无交易日')
        raise SystemExit(42)
    board_years=sorted(set([year,int(first[:4])]))
    m.board_sql="read_parquet(["+','.join(f"'{m.source}/limit_up/{y}/limit_up.parquet'" for y in board_years)+"],union_by_name=true,hive_partitioning=false)"
    m.days = dates[start:]
    m.refs = np.zeros((len(m.days), len(idx), 8))
    Session.index, Session.dates = idx, m.days
    events = {(dates[i],k) for day,k in announcements if (i:=bisect_right(dates,day))<len(dates)}
    boards = {(str(d),k):(turn,closed) for d,k,turn,closed in db.sql(
        f"select 日期::date,代码,换手率,是否回封 from {m.board_sql}").fetchall()}

    confirmed_rows={}
    proxies=set()
    m.board_stats={}
    if audit and begin<='2026-12-18':
        from audit_run import recover,confirmed
        proxies,m.board_stats=recover(db,m,year,boards)
        confirmed_rows=confirmed(ROOT/'首板补录.csv',year,boards)
        if confirmed_rows:
            proxies.difference_update(confirmed_rows)
            m.board_stats.update(confirmed=len(confirmed_rows),inferred=len(proxies))
    @lru_cache(maxsize=150)
    def group(d):
        d=min(d,"2026-09-30")
        result = {}
        for k,a,b,g in sectors:
            if k in idx and a<=d<=b:
                result[k] = g if result.get(k,g)==g else None
        return {k:g for k,g in result.items() if g}

    def extra(d,k,x):
        if x['z'] and (d,k) in boards:
            turn,closed = boards[d,k]
            x.update(v=turn, o=0 if closed is False else None, inferred=(d,k) in proxies)
            if (d,k) in confirmed_rows:
                x['v'],x['o']=confirmed_rows[d,k]
        if (d,k) in events:
            x['event']='东财预增下限达到30%'

    daily,cash = prepare(db,year,first,end,dates,start,m.days,idx,m,group,extra,observer,ranks)
    print('加载真实五分钟分区',flush=True)
    shape = (len(m.days),len(idx),48)
    m.raw = np.zeros((*shape,6))
    m.themes = np.full(shape,np.nan,dtype='f')
    seen = np.zeros(shape,bool)
    db.execute('create table days(d date,j int)')
    db.executemany('insert into days values (?,?)',[(d,j) for j,d in enumerate(m.days)])
    db.execute('create table codes(k varchar,n int)')
    db.executemany('insert into codes values (?,?)',list(idx.items()))
    cur = db.execute(f"""select j,n,case when hour(datetime)<12 then (hour(datetime)*60+minute(datetime)-575)//5 else 24+(hour(datetime)*60+minute(datetime)-785)//5 end i,
        open o,high h,low l,close c,volume v,coalesce(amount,0) a from '{m.source}/5min_clean/year={year}/part-0.parquet'
        join days on d=date join codes on stock_code=k""")
    total = 0
    while True:
        frame = cur.fetch_df_chunk(100)
        if frame.empty:
            break
        j,n,i = [frame[k].to_numpy() for k in ('j','n','i')]
        vals = frame[['o','h','l','c','v','a']].to_numpy()
        if i.min()<0 or i.max()>47 or not np.isfinite(vals).all():
            raise ValueError('分钟柱异常')
        m.raw[j,n,i] = vals
        seen[j,n,i] = True
        total += len(i)
    db.close()
    if total!=seen.sum() or not seen[6:].any(axis=(1,2)).all():
        raise ValueError('重复柱或缺交易日')
    q = m.refs
    valid = (q[:,:,6]>0)&(q[:,:,7]>0)&(q[:,:,0]>0)
    m.raw[q[:,:,7]<=0] = 0
    up = (valid&(q[:,:,5]>q[:,:,0])).sum(1)/valid.sum(1)
    rates = np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
    factors = {}
    peers = {}
    for j,(d,p,state) in enumerate(daily[6:],5):
        r = 100*(rates[j-4:j+1].prod(0)-1)
        factors[d] = [up[j-1],up[j]],r,float(np.nanmedian(r))
        if j+1==len(m.days):
            break
        buckets = defaultdict(list)
        groups = group(d)
        for k,g in groups.items():
            if valid[j,idx[k]]:
                buckets[g].append(idx[k])
        for _,_,k,_ in p:
            peers[m.days[j+1],k] = buckets.get(groups.get(k),[])
        src = m.raw[j+1]
        ix = np.maximum.accumulate(np.where(src[:,:,4]>0,np.arange(48)+1,0),axis=1)
        last = np.take_along_axis(src[:,:,3],np.maximum(ix-1,0),axis=1)
        ref = q[j+1,:,0:1]
        ret = np.where((ix>0)&(ref>0),100*(last/np.maximum(ref,.01)-1),np.nan)
        for ns in buckets.values():
            vals = ret[ns]
            count = np.isfinite(vals).sum(0)
            m.themes[j+1,ns] = np.where(count>=2,np.nansum(vals,axis=0)/np.maximum(1,count),np.nan)
    from statistics import median
    seals = defaultdict(set)
    for d,k in boards:
        seals[d].add(k)
    m.moods = {}
    for j,d in enumerate(dates[5:-1],5):
        today,prior = seals[d],seals[dates[j-1]]
        low = len(today)<median(len(seals[a]) for a in dates[j-5:j])
        m.moods[dates[j+1]] = ['退潮' if low and len(today&prior)<.1*max(1,len(prior)) else '非退潮']
    stats = dict(stocks=len(idx),days=len(m.days)-6,bars=int(seen[6:].sum()),
                 missing=int(((q[6:,:,7]>0)&~seen[6:].any(2)).sum()),start=m.days[6],end=m.days[-1])
    stats['badAmount'] = int(((m.raw[6:,:,:,4]>0)&(m.raw[6:,:,:,5]<=0)).sum())
    stats['incomplete'] = int(((q[6:,:,7]>0)&(seen[6:].sum(2)<48)).sum())
    if window:
        if audit:stats['boards']=m.board_stats
        from observations import timeline
        weak,stats['topics']=timeline(dates,seals)
        for j,d in enumerate(dates[6:],6):
            m.moods[d].extend([weak[j-1],weak[j-5]])
    print(stats,flush=True)
    return m,idx,daily[6:],cash,factors,peers,stats


def save(folder,key,data):
    with gzip.open(folder/(key+'.json.gz'),'wt',encoding='utf8',compresslevel=3) as f:
        f.write(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')))


def run(window=None,mode=None,prior=None):
    m,idx,daily,cash,factors,peers,stats = inputs(window,bool(mode))
    folder = ROOT/('_'.join(window) if window else '结果-'+str(os.getpid()))
    if mode:folder=ROOT/(mode+window[0][:4])
    folder.mkdir(exist_ok=True)
    if window:
        (folder/'汇总.json').unlink(missing_ok=True)
    sw = dict(swbar='阳线收强',swtrend='行业持续',swbreadth='行业广度',swlead='量价领涨')
    cycle = {k:v for k,v in labels.items() if window or k not in ('cytag','cylag')}
    periods = m.moods

    def check(d,k,i,bars,avg):
        if v=='swbar':
            o,h,l,c = bars[i][:4]
            return c>o and c>=(h+l)/2
        if v=='swtrend':
            g = [x[11] for x in bars[i-2:i+1]]
            return len(g)==3 and min(g)>0 and g[-1]>=g[0]
        ns = peers[d,k]
        if idx[k] not in ns:
            return False
        j = m.days.index(d)
        src = m.raw[j,ns,:i+1]
        last = np.where(src[:,:,4]>0,np.arange(i+1),-1).max(1)
        good = last>=0
        ret = src[np.arange(len(ns)),last,3]/m.refs[j,ns,0]-1
        if v=='swbreadth':
            return (ret[good]>0).mean()>.5
        amount = src[:,:,5].sum(1)
        n,pos = int(good.sum()),ns.index(idx[k])
        return n>=10 and sum(ret[good]>ret[pos])<math.ceil(n*.1) and sum(amount[good]>amount[pos])<math.ceil(n*.2)

    rows = []
    saved = {}
    jobs = [(s,'base','原始规则') for s in ALL]
    jobs += [(s,k,title) for s in ('G','S7','S8') for k,title in variants.items() if k not in ('base','order')]
    jobs += [('G',k,t) for k,t in {**gtests,**sw,**cycle}.items()]
    jobs += [(s,k,t) for s in ('G','S7','S8') for k,t in holds.items()]
    jobs.append(('S8','order',variants['order']))
    experiments={}
    if mode in ('study','final'):
        from quality import plans
        experiments={(s,v):(gate,cfg) for s,v,_,gate,cfg in plans()}
        jobs=[(s,v,title) for s,v,title,_,_ in plans()]
    for s,v,title in jobs:
        if v=='base':
            m.__getitem__.cache_clear()
        key = s+'-'+v
        cfg = dict(configs.get(v,{}))
        gate = v
        if experiments:
            gate,options=experiments[s,v]
            cfg=dict(options,diagnose=True)
        if v in sw or v in cycle:
            gate = 'sizeclimate'
            cfg = dict(configs[gate],**(setup(v,periods) if v in cycle else dict(entry_check=check)))
        if cfg.get('bear'):
            cfg['medians'] = {d:r[-1] for d,r in factors.items()}
        seq = []
        for d,p,state in daily:
            breadth,r,median = factors[d]
            pool = screen([x for x in p if x[0]==s],gate,breadth,state,r,median,idx)
            if v=='order' and d=='2026-08-26' and not any(x[2]=='300757' for x in pool):
                pool.append([s,len(pool)+1,'300757','订单单例 · 8月20日可用'])
            seq.append((d,pool,state))
        rules = RULE if v!='trail' else {k:(*a[:5],a[5]*.75,a[6]) for k,a in RULE.items()}
        history={}
        ledger={}
        if mode:
            cfg.update(audit=True,ledger=ledger)
            if prior:
                with gzip.open(ROOT/prior/(key+'.json.gz'),'rt',encoding='utf8') as file:
                    old=json.load(file)
                history=old['accounts'][s]
                cfg.update(history=history,resume=old['ledger'])
                if seq[0][0]!=old['next_day'][0]:raise ValueError('跨年日历断裂')
                seq[0]=old['next_day']
                del old
        result = evaluate(seq,m,cash,rules=rules,using=[s],config=cfg,compact=True)
        acc = result['accounts'][s]
        if mode:
            result.update(ledger=ledger,next_day=seq[-1])
        for e in acc['events'][len(history.get('events',[])):]:
            if e['kind']=='信号':
                e['checks'].insert(0,['复现版本',key+' · '+title])
        prices = {}
        for k in ([] if window else sorted(set(e['code'] for e in acc['events']))):
            if k not in saved:
                chart = {d:[b[:7] for b in Session(m,j)[k]] for j,d in enumerate(m.days) if j>=6 and m.refs[j,idx[k],0]>0}
                save(folder,k,chart)
                saved[k] = dict(last=list(chart.values())[-1][-1])
            prices[k] = saved[k]
        result.update(annual=True,gonly=True,prices=prices,names={},replica=key+' '+title)
        if window:
            result.pop('prices')
        save(folder,key,result)
        rows.append([key,title,sum(len(x[1]) for x in seq[:-1]),*acc['stats'][1:]])
        print(key,acc['stats'],flush=True)
    if window:
        tmp=folder/'汇总.tmp'
        tmp.write_text(json.dumps(dict(rows=rows,stats=stats),ensure_ascii=False),encoding='utf8')
        tmp.replace(folder/'汇总.json')
        return
    tmp = ROOT/'完成.tmp'
    tmp.write_text(json.dumps(dict(folder=folder.name,stats=stats,rows=rows),ensure_ascii=False),encoding='utf8')
    tmp.replace(ROOT/'完成.json')


if __name__=='__main__':
    import sys
    args=sys.argv[1:]
    if args and args[-1]=='--refresh':
        run(args[:-1])
    elif len(args)==2 and (ROOT/'_'.join(args)/'汇总.json').exists():
        print('区间已有完整档案，使用 --refresh 强制重算')
    else:
        run(args or None)
