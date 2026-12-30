"""固定历史区间的分红、财报和逐日候选池。"""
from screeners import select
from collections import deque,defaultdict
from statistics import fmean
from datetime import date

def prepare(db,year,begin,end,calendar,start,test,idx,market,industry=None,extra=None,observer=None,ranks=None):
    seals={}
    if industry:
        for d,k,t in db.sql(f"select 日期::date,代码,首次封板时间 from {getattr(market,'board_sql',repr(market.source+'/limit_up/'+str(year)+'/*.parquet'))}").fetchall():
            text=str(t).replace(':','')
            if text.isdigit() and len(text)==6:seals[str(d),k]=int(text)
    dividends={}
    for k,d,b,t,c in db.sql(f"""select stock_code,ex_date,bonus_shares,transfer_shares,cash_dividend from '{market.source}/dividends.parquet'
        where ex_date between '{begin}' and '{end}' and progress='实施' and ann_date<=ex_date order by ann_date""").fetchall():
        dividends[d,k]=((c or 0)/10,1+((b or 0)+(t or 0))/10)
    reports=defaultdict(list)
    data={(k,t):(day,r,p) for k,day,t,r,p in db.sql(f"select stock_code,pub_date,stat_date,revenue,deducted_net_profit from '{market.source}/fundamentals.parquet' where stat_date>='{year-2}-01-01' and pub_date<'{end}'").fetchall()}
    for (k,t),(d,r,p) in data.items():
        old=data.get((k,str(int(t[:4])-1)+t[4:]))
        if old:
            stamp,y,q=old
            reports[k].append((t,max(d,stamp),None not in (r,p,y,q) and y>0 and r>=1.2*y and p>max(0,q)))
    for v in reports.values():v.sort(reverse=True)
    hist=deque(maxlen=25)
    series=defaultdict(lambda:deque(maxlen=20))
    last={}
    seq=[]
    cur=db.execute(f"""select a.date::date,a.stock_code,round(a.high,2),round(a.low,2),round(a.close,2),a.volume,a.amount,b.is_st
        from '{market.source}/daily.parquet' a left join '{market.source}/valuation.parquet' b using(stock_code,date)
        where a.date between '{begin}' and '{end}' order by 1,2""")
    from itertools import groupby,chain
    stream=chain.from_iterable(iter(lambda:cur.fetchmany(20000),[]))
    for i,(current,rows) in enumerate(groupby(stream,lambda x:x[0])):
        d=str(current)
        assert d==calendar[i]
        groups=industry(d) if callable(industry) else industry
        entries={}
        quotes={} if hasattr(observer,'finish') else None
        j=i-start
        for _,k,h,l,c,v,a,st in rows:
            if k not in idx or not c or not v or not a:continue
            div,ratio=dividends.get((d,k),(0,1))
            ref=round((last.get(k,c)-div)/ratio+1e-9,2)
            last[k]=c
            pct=20 if k.startswith(('68','30')) else 10
            u,b=[(round(ref*100)*(100+x)+50)//100/100 for x in (pct,-pct)]
            prices=series[k]
            f=prices[-1]/ref if prices else 1
            valid=len(prices)>=5 and st==False and h<=u and l>=b
            if j>=0:market.refs[j,idx[k]]=[ref,u,b,fmean(list(prices)[-5:])/f if prices else ref,fmean(prices)/f if prices else ref,c,valid,v]
            prices.append(c*f)
            if not valid:continue
            if quotes is not None:quotes[k]=[k,d,'',c,ref,None,h,l,v,a]
            proof=[]
            for t,stamp,ok in reports[k]:
                if stamp<d:
                    if ok and (current-date.fromisoformat(stamp)).days<=150:proof=['业绩']
                    break
            entries[k]=dict(c=c*f,h=h*f,a=a,z=int(c==u),g=[],v=None,o=None,t=None,main=pct==10,event=None,evidence=proof)
            if groups and k in groups:
                entries[k].update(g=[groups[k]],t=seals.get((d,k)) if c==u else None)
            if extra:
                extra(d,k,entries[k])
        if j>=0:
            empty=market.refs[j,:,0]==0
            # 停牌用前价估值，不允许有缺失日线的分钟成交。
            for k in last.keys()-entries.keys():
                n=idx[k]
                if empty[n]:
                    div,ratio=dividends.get((d,k),(0,1))
                    last[k]=(last[k]-div)/ratio
                    p=last[k]
                    market.refs[j,n]=[p,p*1.1,p*.9,p,p,p,0,0]
        hist.append((current,entries))
        if observer:observer(hist)
        if j>=-1:
            p,state=select(hist,ranks=ranks.setdefault(d,{}) if ranks is not None else None)
            if quotes is not None and j>=1:observer.finish(d,hist,series,quotes,p,state)
            seq.append((d,[x for x in p if (extra and x[0]!='S1原池') or x[0] in (('G',) if industry else ('S3','S7'))],state))
        if i%50==0:print(d,len(entries),flush=True)
    assert len(seq)==len(test)+1
    return seq,dividends
