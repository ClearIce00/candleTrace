"""沪深历史留出期。仅使用不依赖行业涨幅的两个账户。"""
from research import save,out,idx,Rows,simulate,np
from market_run import BASE,Session
from screeners import select
from collections import deque,defaultdict
from datetime import date
from functools import lru_cache
from statistics import fmean
import duckdb,os
year=int(os.getenv('G_ARCHIVE_YEAR','2025'))
assert 2022<=year<=2026
begin=f'{year-1}-11-01'
end='2026-12-18' if year==2026 else '2025-12-25' if year==2025 else f'{year}-12-31'

db=duckdb.connect(config={'threads':4,'memory_limit':'2GB'})
src="全市场/base/"
calendar=[str(x[0]) for x in db.sql(f"select distinct date::date from '全市场/base/daily.parquet' where date between '{begin}' and '{end}' order by 1").fetchall()]
start=next(i for i,d in enumerate(calendar) if d.startswith(str(year)))
test=calendar[start:]
assert 230<len(test)<=250
class PriorSession(Session):
    def __missing__(self,k):
        q=self.owner.refs[self.j,idx[k]]
        if q[7]<=0:
            p,u,b,a,f=q[:5]
            assert p>0
            self[k]=[(p,p,p,p,0,0,p,u,b,a,f,np.nan)]*48
            return self[k]
        return super().__missing__(k)
class Prior:
    universe=set(idx)
    themes=np.broadcast_to(np.nan,(len(test),len(idx),48))
    refs=np.zeros((len(test),len(idx),8))
    @lru_cache(maxsize=2)
    def __getitem__(self,d):return PriorSession(self,test.index(d))
market=Prior()

def bars():
    dest=BASE/('历史留出.npy' if year==2025 else f'历史留出{year}.npy')
    if dest.exists():return np.load(dest,mmap_mode='r')
    tmp=dest.with_suffix('.part')
    arr=np.lib.format.open_memmap(tmp,'w+',dtype=np.float64,shape=(len(test),len(idx),48,6))
    db.execute("create table days(d date,j int)")
    db.executemany('insert into days values (?,?)',[(d,j) for j,d in enumerate(test)])
    db.execute('create table codes(k varchar,n int)')
    db.executemany('insert into codes values (?,?)',list(idx.items()))
    cur=db.execute(f"""select j,n,case when hour(datetime)<12 then (hour(datetime)*60+minute(datetime)-575)//5 else 24+(hour(datetime)*60+minute(datetime)-785)//5 end i,
        open o,high h,low l,close c,volume v,coalesce(amount,0) a from '全市场/base/5min_clean/year={year}/*.parquet'
        join days on d=date join codes on stock_code=k""")
    seen=np.zeros(arr.shape[:3],bool)
    total=0
    while True:
        df=cur.fetch_df_chunk(128)
        if df.empty:break
        j,n,i=[df[k].to_numpy() for k in ('j','n','i')]
        values=df[['o','h','l','c','v','a']].to_numpy()
        assert i.min()>=0 and i.max()<48 and np.isfinite(values).all()
        arr[j,n,i]=values
        seen[j,n,i]=True
        total+=len(i)
    assert seen.sum()==total and seen.any(axis=(1,2)).all()
    print('分钟柱',total,flush=True)
    arr.flush()
    arr._mmap.close()
    del arr
    tmp.replace(dest)
    return np.load(dest,mmap_mode='r')

def prepare(industry=None):
    seals={}
    if industry:
        for d,k,t in db.sql(f"select 日期::date,代码,首次封板时间 from '全市场/base/limit_up/{year}/*.parquet'").fetchall():
            text=str(t).replace(':','')
            if text.isdigit() and len(text)==6:seals[str(d),k]=int(text)
    dividends={}
    for k,d,b,t,c in db.sql(f"""select stock_code,ex_date,bonus_shares,transfer_shares,cash_dividend from '全市场/base/dividends.parquet'
        where ex_date between '{begin}' and '{end}' and progress='实施' and ann_date<=ex_date order by ann_date""").fetchall():
        dividends[d,k]=((c or 0)/10,1+((b or 0)+(t or 0))/10)
    reports=defaultdict(list)
    data={(k,t):(day,r,p) for k,day,t,r,p in db.sql(f"select stock_code,pub_date,stat_date,revenue,deducted_net_profit from '全市场/base/fundamentals.parquet' where stat_date>='{year-2}-01-01' and pub_date<'{end}'").fetchall()}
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
        from '全市场/base/daily.parquet' a left join '全市场/base/valuation.parquet' b using(stock_code,date)
        where a.date between '{begin}' and '{end}' order by 1,2""")
    from itertools import groupby,chain
    stream=chain.from_iterable(iter(lambda:cur.fetchmany(20000),[]))
    for i,(current,rows) in enumerate(groupby(stream,lambda x:x[0])):
        d=str(current)
        assert d==calendar[i]
        groups=industry(d) if callable(industry) else industry
        entries={}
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
            proof=[]
            for t,stamp,ok in reports[k]:
                if stamp<d:
                    if ok and (current-date.fromisoformat(stamp)).days<=150:proof=['业绩']
                    break
            entries[k]=dict(c=c*f,h=h*f,a=a,z=int(c==u),g=[],v=None,o=None,t=None,main=pct==10,event=None,evidence=proof)
            if groups and k in groups:
                entries[k].update(g=[groups[k]],t=seals.get((d,k)) if c==u else None)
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
        if j>=-1:
            p,state=select(hist)
            seq.append((d,[x for x in p if x[0] in (('G',) if industry else ('S3','S7'))],state))
        if i%50==0:print(d,len(entries),flush=True)
    assert len(seq)==len(test)+1
    return seq,dividends

if __name__=='__main__':
    market.raw=bars()
    seq,actions=prepare()
    result=[]
    for s in ('S3','S7'):
        sub=[(d,[x for x in p if x[0]==s],state) for d,p,state in seq]
        missing=sum(not market.raw[j,idx[x[2]],:,4].any() for j,(_,p,_) in enumerate(sub[:-1]) for x in p)
        curve=Rows()
        stats=simulate(s,sub,[],Rows(),curve,markets=market,actions=actions)
        result.append([s,test[0],test[-1],len(test),sum(len(p) for _,p,_ in sub[:-1]),missing,*stats[1:]])
        save('历史'+s,'策略 日期 净值 现金 持仓 回撤 暂停 订单',curve)
        print(result[-1],flush=True)
        save('历史留出','策略 起日 末日 天数 候选 无分钟 成交 收益 回撤 期末持仓',result)

