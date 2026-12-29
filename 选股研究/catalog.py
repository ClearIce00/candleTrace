"""导出研究台共享的策略索引、历史成交及按年分片的五分钟图。"""
import gzip,json
from collections import defaultdict
from duo import HERE,ROOT,OUT,TAGS,EXTRA_DAY,read,TIMES
from core_run import END
import cap_run,advance,cross,core_run,runner,transfer
from duo_report import metrics

FOLDERS={'三股':cap_run.DEST,'组合':OUT,'进阶':advance.DEST,'交叉':cross.DEST,
         '核心':core_run.DEST,'续持':runner.DEST,'迁移':transfer.DEST}
DEST=ROOT/'策略中心'


def save(name,data):
    DEST.mkdir(exist_ok=True)
    dest=DEST/(name+'.gz')
    tmp=dest.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode(),compresslevel=3,mtime=0))
    tmp.replace(dest)


def candles(tag,wanted,charts):
    import duckdb,snapshot
    if tag>=EXTRA_DAY:
        from live_feed import Tape,get
        tape=Tape(get('行情'+tag))
        for d,k in wanted:charts[d+k]=[r[:4] if r[4] else None for r in tape[k]]
        return
    source=snapshot.extension() if tag>TAGS[-2] else ROOT
    path=source/'5min_clean'/('year='+tag[:4])/'part-0.parquet'
    with duckdb.connect(config={'threads':2,'memory_limit':'1GB'}) as db:
        db.execute('create table needed(d date,k varchar)')
        db.executemany('insert into needed values (?,?)',list(wanted))
        cur=db.execute("""select d,k,strftime(datetime,'%H%M'),open,high,low,close from read_parquet(?)
             join needed on d=date and k=stock_code where volume>0""",[str(path)])
        while rows:=cur.fetchmany(20000):
            for d,k,t,*ohlc in rows:
                key=str(d)+k
                if key not in charts:charts[key]=[None]*48
                charts[key][TIMES.index(t)]=[round(v,3) for v in ohlc]


def build():
    titles=json.loads((HERE.parent/'docs'/'cap.json').read_text('utf8'))['titles']
    paths=defaultdict(lambda:([],[]))
    charts={}
    for tag in TAGS+[EXTRA_DAY,END]:
        wanted=set()
        for group,folder in FOLDERS.items():
            if not (folder/(tag+'.gz')).exists():
                if tag in TAGS:raise ValueError(f'缺分区 {group} {tag}')
                continue
            for k,r in read(tag,folder).items():
                if group=='三股':r=r['arms'][1]
                c,f=paths[group,k]
                c.extend(r['curve'])
                f.extend(r['fills'])
                wanted.update((x[1],x[3]) for x in r['fills'])
        print(tag,len(wanted),flush=True)
        if wanted:candles(tag,wanted,charts)
        if tag[:4]!='2026' or tag==END:
            save(tag[:4],charts)
            charts={}
    rows={}
    for (group,k),(c,f) in paths.items():
        nodes=[[d,t,code,side,qty,price,'成交柱 '+t,why,None,route] for _,d,t,code,side,route,qty,price,fee,why,slip in f]
        rows[group+'/'+k]=dict(title=titles.get(k,k) if group=='三股' else k,metrics=metrics(c,f),
                               nodes=nodes,end=c[-1][1])
    save('catalog',rows)
    print(len(rows),flush=True)


if __name__=='__main__':build()
