"""独立日频验证，不能拼接到包含盘中信号的账户。"""
import duckdb
from snapshot import ROOT,get_file


def daily_check():
    get_file('adj93.parquet',737338,'021a6c8ae9f044881f8ff0f70bad4a3f6464f23d04fc3df7aadae55963ef08b8','CryUshio/ashare-market-base/resolve/4a3308867936e6ee3b8ab7f92999906dbabc84b4/base/adj_factor.parquet')
    with duckdb.connect(config={'threads':2,'memory_limit':'2GB'}) as db:
        return db.execute(f"""
        with prices as (
          select a.stock_code k,a.date d,a.open*adj.back_factor o,a.close*adj.back_factor c,
                 a.amount amt,a.volume v,b.is_st st,dense_rank() over(order by a.date) n
          from '{ROOT}/daily.parquet' a join '{ROOT}/valuation.parquet' b using(stock_code,date)
          asof left join '{ROOT}/adj93.parquet' adj on a.stock_code=adj.stock_code and a.date>=adj.ex_date
          where a.date>='2017-10-01' and left(a.stock_code,1) in ('0','3','6')
        ), features as (
          select *,avg(c) over(w rows 9 preceding) ma10,avg(c) over(w rows 19 preceding) ma20,
            avg(c) over(w rows 29 preceding) ma30,avg(amt) over(w rows 19 preceding) liquidity,
            avg(c) over(w rows between 24 preceding and 5 preceding) prior_ma,
            min(v) over(w rows 29 preceding) minv,count(c) over(w rows 29 preceding) cnt,
            lag(n,29) over w prev,lead(n,5) over w next5,lead(o) over w entry,lead(c,5) over w exit_price,
            lead(v) over w buyvol,lead(v,5) over w sellvol
          from prices window w as (partition by k order by d)
        ), ranked as (
          select *,row_number() over(partition by d order by abs(c/ma10-1),k) r10,
                   row_number() over(partition by d order by abs(c/ma20-1),k) r20,
                   row_number() over(partition by d order by abs(c/ma30-1),k) r30,
                   case when next5=n+5 and entry>0 and buyvol>0 and sellvol>0 then 100*(exit_price/entry-1) end ret
          from features where n%5=0 and n-prev=29 and cnt=30 and minv>0 and not st
            and d>='2018-01-01' and ma20>prior_ma and c>=.95*ma20 and liquidity>=200000000
        ), periods as (
          select d,avg(ret) pool,avg(ret) filter(where r10<=3) t10,avg(ret) filter(where r20<=3) t20,
                 avg(ret) filter(where r30<=3) t30
          from ranked group by d having count(ret) filter(where r10<=3)=3
              and count(ret) filter(where r20<=3)=3 and count(ret) filter(where r30<=3)=3
        )
        select year(d),count(*),round(avg(pool),4),round(avg(t10),4),round(avg(t20),4),round(avg(t30),4),
               count(*) filter(where t20>pool)
        from periods group by year(d) order by 1
        """).fetchall()


def minute_check():
    # 只校验两只样本，不将其作为选股池。09:30 集合竞价并入第一根五分钟柱。
    result=[]
    for code,size,sha in [
        ('000001',12720825,'22fa729ce17cc040429a34ebc2e891c792e794063100dc26132a995d02bbd620'),
        ('600000',11988250,'4ced6f2745210b1937843b3c83cddc2f0173ff14bf7f583fd91fb4d0bf6fbff7')]:
        name=code+'.93.parquet'
        remote='neigezhu/china-a-share-1min-ohlcv/resolve/ba589a11534825044fe5a6b84838f50ba8d8d188/data/stock_1m/'
        get_file(name,size,sha,remote+('SH/' if code.startswith('6') else 'SZ/')+code+'.parquet')
        result.extend(duckdb.sql(f"""
        with raw as (
            select *,hour(timestamp)*60+minute(timestamp) m from '{ROOT}/{name}'
            where timestamp>='2018-01-01' and timestamp<'2022-01-01'
        ), bars as (
            select timestamp::date d,case when m<=690 then greatest(0,(m-571)//5) else 24+(m-781)//5 end slot,
                   arg_min(open,timestamp) o,max(high) h,min(low) l,arg_max(close,timestamp) c,sum(volume) v
            from raw where m between 570 and 690 or m between 781 and 900 group by 1,2
        ), days as (
            select d,count(*) n,arg_min(o,slot) o,max(h) h,min(l) l,arg_max(c,slot) c,sum(v) v
            from bars group by d
        )
        select '{code}',year(a.date),count(*),count(*) filter(where n=48),
               count(*) filter(where n=48 and greatest(abs(o-a.open),abs(h-a.high),abs(l-a.low),abs(c-a.close))<.005),
               count(*) filter(where n=48 and abs(v-a.volume)<=a.volume*.001)
        from '{ROOT}/daily.parquet' a left join days on a.date=d
        where a.stock_code='{code}' and a.date>='2018-01-01' and a.date<'2022-01-01' and a.volume>0
        group by 2 order by 2""").fetchall())
    return result


if __name__=='__main__':
    print(daily_check(),minute_check())
