"""按证券建索引，逐日保留行情、封板及公告原件。"""
from market_sync import BASE,ASOF,END,dates,save,load,write,path,CACHE
import re,sqlite3,json
from collections import defaultdict,Counter
from bisect import bisect_right

def forecasts():
    result={}
    for r in load('披露','预告'):
        lo,base=r['PREDICT_AMT_LOWER'],r['PREYEAR_SAME_PERIOD']
        if not lo or not base or base<=0 or lo<1.3*base:continue
        day=r['NOTICE_DATE'][:10]
        i=bisect_right(dates,day)
        if i<len(dates):
            result[dates[i],r['SECURITY_CODE']]=[day,round((lo/base-1)*100,4)]
    return result

def index():
    import duckdb
    names=dict(duckdb.sql("select stock_code,stock_name from read_parquet(?)",params=[str(BASE/'base/stock_basic.parquet')]).fetchall())
    for r in load('披露','财报2025-09-30'):names.setdefault(r['SECURITY_CODE'],r['SECURITY_NAME_ABBR'])
    missing=defaultdict(dict)
    for k,d,first,price,name,again in duckdb.sql("select 代码,日期,首次封板时间,收盘价,名称,是否回封 from read_parquet(?)",params=[str(BASE/'base/limit_up/*/*.parquet')]).fetchall():
        day=str(d.date())
        if day in dates:missing[day][k]=[first.replace(':',''),None,name,None,price,again]
    quotes=defaultdict(list)
    counts=Counter()
    for d in dates:
        raw=save('涨停'+d) if (CACHE/('涨停'+d+'.json')).exists() else {}
        boards=missing[d].copy()
        for k,r in raw.items():
            boards[k]=r+[boards.get(k,[None])[-1]]
        for k,r in boards.items():
            if r[1] is None and r[-1] is False:
                counts['无回封标记']+=1
        if boards:
            counts['覆盖日']+=1
            write('涨停',d,boards)
        for k,bar in load('沪深京',d).items():
            seal=boards.get(k)
            if seal and abs(bar[3]-round(100*seal[4]))>1:
                counts['封板价差异']+=1
                seal=None
            if seal:
                counts['匹配记录']+=1
                names.setdefault(k,seal[2])
            if d>ASOF:quotes[k].append([d,*bar[:6],seal])
    nodes=defaultdict(list)
    for key,(k,d,avail,title,url) in load('统计','公告索引').items():
        if k in quotes:nodes[k].append([d,avail,title,url])
    for (avail,k),(day,rate) in forecasts().items():
        if k in quotes:
            nodes[k].append([day,avail,f'预增下限 {rate:.2f}% · 待量价确认',''])
            counts['预增可用']+=1
    tmp=BASE/'索引.tmp'
    with sqlite3.connect(tmp) as con:
        con.execute('drop table if exists quotes')
        con.execute('create table quotes(code text primary key,payload text)')
        con.executemany('insert into quotes values(?,?)',((k,json.dumps(dict(bars=bars,news=sorted(nodes[k],key=lambda x:x[0],reverse=True)),ensure_ascii=False,separators=(',',':'))) for k,bars in quotes.items()))
    con.close()
    tmp.replace(BASE/'索引.db')
    write('统计','代码',{k:names.get(k,'') for k in sorted(quotes)})
    write('统计','索引',counts)
    print(counts,len(quotes))

def status():
    def get(key):
        return load('统计',key) if path('统计',key).exists() else {}
    return dict(meta=get('行情'),verified=get('核对'),boards=get('涨停'),index=get('索引'),names=get('代码'),
                daily=sum(path('日线',d).exists() for d in dates),notices=len(get('公告索引')),
                earnings=len(list((BASE/'披露').glob('财报*.json.gz'))),
                bj=len(list((BASE/'data/1m').glob('*/BJ/*.parquet'))),
                minute=[y for y in (2025,2026) if (BASE/f'base/5min_clean/year={y}/part-0.parquet').exists()],
                trial=get('发布'),quality=get('筛选质量'),picks=get('筛选'),coverage=get('分时核验'))

def stock(k):
    if not re.fullmatch('[0-9]{6}',k):raise ValueError('代码格式错误')
    db=BASE/'索引.db'
    if not db.exists():raise ValueError('行情索引构建中')
    con=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
    try:
        row=con.execute('select payload from quotes where code=?',(k,)).fetchone()
        if not row:raise ValueError('区间内未找到该股票')
        return row[0]
    finally:con.close()

if __name__=='__main__':index()
