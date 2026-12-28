"""按日和证券映射五分钟原始柱。缺行保持为空，绝不跨日补成交量。"""
from market_sync import BASE,dates,path,load,write,bs,rows,socket,time,END
from backtest import TIMES
import duckdb,numpy as np,sys
from collections import Counter
days=dates[25:]
codes=sorted(load('统计','代码'))
idx={k:i for i,k in enumerate(codes)}
dest=BASE/'五分钟.npy'
def matrix(mode='r'):
    return np.lib.format.open_memmap(dest,mode=mode,dtype=np.float64,shape=(len(days),len(codes),48,6))

def build(year):
    if year=='BJ':
        sql="""select right(symbol,6) k,date d,case when minute<=690 then greatest(0,(minute-571)//5) else 24+(minute-781)//5 end i,
        first(open order by minute)/100 o,max(high)/100 h,min(low)/100 l,last(close order by minute)/100 c,sum(shares)::double v,case when count(value_fen)=count(*) then sum(value_fen)::double/100 else 0 end a
        from read_parquet('全市场/data/1m/*/BJ/*.parquet') where date between '2025-12-26' and '2026-12-25'
        and (minute between 570 and 690 or minute between 781 and 900) and shares>0 group by 1,2,3"""
    else:
        sql=f"""select stock_code k,date d,case when hour(datetime)<12 then (hour(datetime)*60+minute(datetime)-575)//5 else 24+(hour(datetime)*60+minute(datetime)-785)//5 end i,
        open o,high h,low l,close c,volume v,coalesce(amount,0) a from read_parquet('全市场/base/5min_clean/year={year}/part-0.parquet')
        where date between '2025-12-26' and '2026-12-25'"""
    db=duckdb.connect(config={'threads':4,'memory_limit':'3GB'})
    db.execute('create table days(d date,j int)')
    db.executemany('insert into days values (?,?)',[(d,j) for j,d in enumerate(days)])
    db.execute('create table codes(k varchar,n int)')
    db.executemany('insert into codes values (?,?)',list(idx.items()))
    cur=db.execute('select j,n,i,o,h,l,c,v,a from ('+sql+') t join days using(d) join codes using(k)')
    arr=matrix('r+' if dest.exists() else 'w+')
    counts=Counter()
    seen=np.zeros(arr.shape[:3],dtype=bool)
    while True:
        df=cur.fetch_df_chunk(128)
        if df.empty:break
        j,n,i=[df[k].to_numpy() for k in ('j','n','i')]
        if i.min()<0 or i.max()>=48:raise ValueError('时刻非法')
        values=df[['o','h','l','c','v','a']].to_numpy()
        if not np.isfinite(values).all():raise ValueError('非有限值')
        arr[j,n,i]=values
        seen[j,n,i]=True
        counts.update(dict(zip(*[x.tolist() for x in np.unique(j,return_counts=True)])))
    arr.flush()
    if seen.sum()!=sum(counts.values()):raise ValueError('柱重复')
    write('统计','分时'+year,{days[j]:c for j,c in counts.items()})
    print(year,len(counts),sum(counts.values()),flush=True)
    db.close()

def tail(part,total,full=False):
    picks=load('统计','候选')
    todo=Counter(k for d,watch,phase in picks[-7:-1] for s,r,k,t in watch if not k.startswith('92'))
    if full:
        todo=Counter({k:1 for d in days[-5:] for k,q in load('参考',d).items() if not k.startswith('92') and q[-1]>0})
    socket.setdefaulttimeout(45)
    if bs.login().error_code!='0':raise ValueError('登录失败')
    for k in sorted(todo,key=lambda k:(-todo[k],k))[part::total]:
        if path('末周',k).exists():continue
        try:
            src=('sh.' if k.startswith('6') else 'sz.')+k
            data=rows(bs.query_history_k_data_plus(src,'date,time,open,high,low,close,volume,amount',start_date='2026-12-21',end_date=END,frequency='5',adjustflag='3'))
            if not data:raise ValueError('无数据')
            write('末周',k,data)
            print(k,len(data),flush=True)
        except Exception as e:
            if '黑名单' in str(e) or '权限' in str(e):raise
            print(k,e,flush=True)
            time.sleep(2)
            if bs.login().error_code!='0':raise RuntimeError('行情登录失败')
    bs.logout()

def merge():
    arr=matrix('r+')
    for file in (BASE/'末周').glob('*.json.gz'):
        k=file.name[:6]
        for d,t,*vals in load('末周',k):
            if d not in days[-5:] or t[:8]!=d.replace('-',''):raise ValueError(k)
            arr[days.index(d),idx[k],TIMES.index(t[8:12])]=list(map(float,vals))
    arr.flush()

if __name__=='__main__':
    if sys.argv[1]=='tail':tail(*map(int,sys.argv[2:]))
    elif sys.argv[1]=='all':tail(*map(int,sys.argv[2:]),full=True)
    elif sys.argv[1]=='merge':merge()
    else:
        for year in sys.argv[1:]:build(year)


