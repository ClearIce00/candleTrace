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


def candles(tag,wanted,charts,full=False):
    import duckdb,snapshot
    if tag>=EXTRA_DAY:
        from live_feed import Tape,get
        tape=Tape(get('行情'+tag))
        for d,k in wanted:charts[d+k]=[r[:6 if full else 4] if r[4] else None for r in tape[k]]
        return
    source=snapshot.extension() if tag>TAGS[-2] else ROOT
    path=source/'5min_clean'/('year='+tag[:4])/'part-0.parquet'
    with duckdb.connect(config={'threads':2,'memory_limit':'1GB'}) as db:
        db.execute('create table needed(d date,k varchar)')
        db.executemany('insert into needed values (?,?)',list(wanted))
        cur=db.execute("""select d,k,strftime(datetime,'%H%M'),open,high,low,close,volume,amount from read_parquet(?)
             join needed on d=date and k=stock_code where volume>0""",[str(path)])
        while rows:=cur.fetchmany(20000):
            for d,k,t,*ohlc in rows:
                key=str(d)+k
                if key not in charts:charts[key]=[None]*48
                charts[key][TIMES.index(t)]=ohlc if full else [round(v,3) for v in ohlc[:4]]


def groups(end):
    import edge,life,timing
    folders=FOLDERS.copy()
    if (life.DEST/(end+'.gz')).exists():folders['生命周期']=life.DEST
    if (edge.DEST/(end+'.gz')).exists():folders['入场交叉']=edge.DEST
    if (timing.DEST/(end+'.gz')).exists():folders['加仓研究']=timing.DEST
    return folders


def build(source=None,end=END):
    import life,edge,timing
    folders=groups(end)
    titles=json.loads((HERE.parent/'docs'/'cap.json').read_text('utf8'))['titles']
    paths=defaultdict(lambda:([],[]))
    charts={}
    for tag in TAGS+[d for d in (EXTRA_DAY,END) if d<=end]:
        wanted=set()
        for group,folder in folders.items():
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
        if source is not None:
            for day,k in sorted(wanted):
                charts[day+k]=[[round(v,3) for v in b[:4]] if b else None for b in source[day+k]]
        elif wanted:
            candles(tag,wanted,charts)
        if tag[:4]!='2026' or tag==end:
            save(tag[:4],charts)
            charts={}
    rows={}
    for (group,k),(c,f) in paths.items():
        nodes=[[d,t,code,side,qty,price,'成交柱 '+t,why,None,route] for _,d,t,code,side,route,qty,price,fee,why,slip in f]
        title=titles.get(k,k) if group=='三股' else k
        if group=='生命周期':title=life.OPTIONS[k[4:]][1]
        if group=='加仓研究':
            title=timing.note(k)
            for node in nodes:
                if node[7]=='趋势加仓':
                    node[7]=str(5*timing.PLANS['S78'][k[4:]].get('add_bars',3))+'分钟确认，下一柱盈利加仓'
                elif node[7]=='首次确认' and 'Entry' in k:node[7]='首次确认，信号涨幅超过行业'
        if group=='入场交叉':
            title=edge.note(k)
            for node in nodes:
                if node[7]=='趋势加仓' and k.endswith('Add15'):
                    node[7]='买后15分钟站上成本与当日均价，次柱盈利加仓'
                elif node[7]=='趋势加仓' and k.endswith('Confirm'):
                    node[7]='买后15分钟通过确认，后续盈利上穿五日线加仓'
                elif node[7]=='首次确认' and 'Entry' in k:
                    node[7]='首次确认，信号柱涨幅超过行业'
                elif node[7]=='趋势破坏' and k.endswith('Double'):
                    node[7]='连续两柱跌破二十日线的98%'
        rows[group+'/'+k]=dict(title=title,metrics=metrics(c,f),
                               nodes=nodes,end=c[-1][1])
    save('catalog',rows)
    print(len(rows),flush=True)


if __name__=='__main__':build()
