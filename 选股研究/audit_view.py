"""逐笔复盘按代码加载分钟分区，避免把所有股票行情塞进账户文件。"""
import gzip
import json
from functools import lru_cache
from snapshot import ROOT,HERE
import csv


def report():
    parts=[]
    with (HERE.parent/'docs'/'annual.csv').open(encoding='utf-8-sig') as f:
        old={(r['起日'][:4],r['策略']):float(r['收益']) for r in csv.DictReader(f)
             if r['覆盖']!='首板字段缺失'}
    for year in range(2022,2027):
        for mode in (('reset','carry','latest','extend') if year==2026 else ('reset','carry')):
            key=mode+str(year)
            file=ROOT/('carry2022' if key=='reset2022' else key)/'汇总.json'
            if file.exists():
                meta=json.loads(file.read_text('utf8'))
                rows=meta['rows']
                if mode=='reset':
                    for row in rows:row.append(old.get((str(year),row[0])))
                parts.append(dict(key=key,rows=rows,boards=meta['stats']['boards'],end=meta['stats']['end']))
    return parts


def payload(key,version):
    with gzip.open(ROOT/('carry2022' if key=='reset2022' else key)/(version+'.json.gz'),'rt',encoding='utf8') as f:
        item=json.load(f)
    item.pop('ledger',None)
    item.pop('next_day',None)
    acc=next(iter(item['accounts'].values()))
    item['prices']={k:dict(lazy=True) for k in acc['pool']}
    if key=='final2026':
        for event in acc['events']:
            entry=event.get('entry')
            if entry:
                event['checks'].extend([
                    ['信号柱均价偏离',str(entry['premium'])+'%'],
                    ['两柱行业相对领涨','符合' if entry['leading'] else '不符合'],
                    ['三柱承接','符合' if entry['support'] else '不符合']])
    item['audit']=key
    return gzip.compress(json.dumps(item,ensure_ascii=False,separators=(',',':')).encode(),compresslevel=1)


@lru_cache(maxsize=8)
def chart(key,code):
    try:
        import duckdb
    except ImportError:
        # 数据中心安装研究依赖时，已启动的服务可能仍使用基础解释器。
        import os,sys,subprocess
        python=HERE.parent/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        if not python.exists() or str(python)==sys.executable:raise
        proc=subprocess.run([python,HERE/'audit_view.py',key,code],stdout=subprocess.PIPE,timeout=90)
        if proc.returncode:raise ValueError('行情加载失败，请检查研究环境和分钟分区')
        return proc.stdout
    last=int(key[-4:])
    start=last if key.startswith(('reset','extend')) else 2022
    source=ROOT/'新增' if key.startswith(('latest','extend','final')) else ROOT
    files=[str(ROOT/f'5min_clean/year={y}/part-0.parquet') for y in range(start,last+1)]
    result={}
    with duckdb.connect(config={'threads':2,'memory_limit':'512MB'}) as db:
        closes=db.execute("""select date::date,close from read_parquet(?) where stock_code=?
            and date between ?::date and ?::date and volume>0 order by 1""",
            [str(ROOT/'daily.parquet'),code,f'{start-1}-01-01',min(f'{last}-12-31','2026-12-18')]).fetchall()
        if source!=ROOT:
            closes.extend(db.execute("""select date::date,close from read_parquet(?) where stock_code=?
                and date>'2026-12-18' and volume>0 order by 1""",[str(source/'daily.parquet'),code]).fetchall())
        actions={str(d):(c or 0,1+(b or 0)+(t or 0)) for d,c,b,t in db.execute("""
            select ex_date,cash_dividend/10,bonus_shares/10,transfer_shares/10 from read_parquet(?)
            where stock_code=? and progress='实施' and ann_date<=ex_date order by ann_date""",
            [str(ROOT/'dividends.parquet'),code]).fetchall()}
        ticks={}
        minutes=db.execute("""select date,datetime,open,high,low,close,volume,amount
                from read_parquet(?) where stock_code=? and volume>0""",[files,code]).fetchall()
        if source!=ROOT:
            minutes.extend(db.execute("""select date,datetime,open,high,low,close,volume,amount
                from read_parquet(?) where stock_code=? and volume>0 and date>'2026-12-18'""",
                [str(source/'5min_clean/year=2026/part-0.parquet'),code]).fetchall())
        for d,dt,o,h,l,c,v,a in minutes:
            i=(dt.hour*60+dt.minute-575-(90 if dt.hour>=13 else 0))//5
            ticks[d,i]=[o,h,l,c,v,a or 0]
    prev=None
    for d,close in closes:
        div,ratio=actions.get(str(d),(0,1))
        p=round(((prev or close)-div)/ratio+1e-9,2)
        prev=close
        if d.year<start:continue
        seq=[]
        mark=p
        for i in range(48):
            bar=ticks.get((d,i),[mark]*4+[0,0])
            mark=bar[3]
            seq.append(bar+[p])
        seq[-1][3]=close
        seq[-1][1]=max(seq[-1][1],close)
        seq[-1][2]=min(seq[-1][2],close)
        result[str(d)]=seq
    if not result:raise ValueError('无有效行情')
    return gzip.compress(json.dumps(result,allow_nan=False,separators=(',',':')).encode(),compresslevel=1)


if __name__=='__main__':
    import sys
    sys.stdout.buffer.write(chart(sys.argv[1],sys.argv[2]))
