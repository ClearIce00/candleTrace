"""与归档日线逐码核对，分开记录来源独有的成交日。"""
from market_sync import BASE,dates,load,write,path,END
import duckdb
from collections import Counter
from itertools import groupby

def check():
    db=duckdb.connect()
    result=db.execute("""select date::date,stock_code,round(open*100),round(high*100),round(low*100),round(close*100),volume
        from read_parquet(?) where date between ? and ? and volume>0 order by date""",[str(BASE/'base/daily.parquet'),dates[0],END])
    def batches():
        while True:
            chunk=result.fetchmany(20000)
            if not chunk:return
            yield from chunk
    count=Counter()
    gaps={}
    done=set()
    def verify(d,other):
        main={k:v for k,v in load('沪深京',d).items() if v[5] and not k.startswith('92')}
        delta=[k for k in main.keys()&other.keys() if main[k][:4]!=other[k][:4]]
        rows={'日线包独有':sorted(main.keys()-other.keys()),'归档独有':sorted(other.keys()-main.keys()),'价格不同':sorted(delta)}
        count.update({k:len(v) for k,v in rows.items()})
        count['同价']+=len(main.keys()&other.keys())-len(delta)
        gaps[d]=rows
        done.add(d)
    for day,group in groupby(batches(),lambda r:str(r[0])):
        verify(day,{k:v for _,k,*v in group})
    for d in dates:
        if d not in done:
            verify(d,{r[1][3:]:[round(float(v)*100) for v in r[2:6]] for r in load('日线',d)['data'] if r[11]=='1' and float(r[7] or 0)>0})
    assert set(dates)==done
    write('统计','行情差异',gaps)
    write('统计','交叉验证',count)
    print(count)
if __name__=='__main__':check()
