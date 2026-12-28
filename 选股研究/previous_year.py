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
    from day_inputs import prepare as build
    market.source="全市场/base"
    return build(db,year,begin,end,calendar,start,test,idx,market,industry)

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

