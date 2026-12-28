"""使用已披露涨停原因构建有限题材池。所有输出限于覆盖试算。"""
from market_sync import BASE,dates,ASOF,END,path,load,write
from market_catalog import forecasts
from collections import Counter,defaultdict,deque
from bisect import bisect_right
from datetime import date
from statistics import fmean
from decimal import Decimal,ROUND_HALF_UP
from screeners import BASE as FIELDS, EXTRA, read_row,select
import re,sys

def statements():
    import duckdb
    reports=defaultdict(list)
    # 独立来源仅在两期扣非、营收增速均与原表一致时用于校验报告可用日。
    data=duckdb.sql("select stock_code,stat_date,pub_date,revenue,deducted_net_profit from read_parquet(?) where stat_date>='2024-06-30'",params=[str(BASE/'base/fundamentals.parquet')])
    cross={(k,t):(d,rev,profit) for k,t,d,rev,profit in data.fetchall()}
    raw={}
    for file in sorted((BASE/'披露').glob('财报*.json.gz')):
        for r in load('披露',file.name.split('.')[0]):
            if r['SECURITY_CODE'].isdigit():raw[r['SECURITY_CODE'],r['REPORT_DATE']]=r
    for (k,t),r in raw.items():
        old=raw.get((k,str(int(t[:4])-1)+t[4:]))
        if not old or not r['NOTICE_DATE'] or not old['NOTICE_DATE']:continue
        day=max(x[:10] for x in (r['NOTICE_DATE'],r['UPDATE_DATE'],old['NOTICE_DATE'],old['UPDATE_DATE']) if x)
        i=bisect_right(dates,day)
        if i==len(dates):continue
        vals=[r['TOTALOPERATEREVETZ'],r['KCFJCXSYJLR'],old['KCFJCXSYJLR']]
        source='东财财报'
        a,b=cross.get((k,t[:10])),cross.get((k,old['REPORT_DATE'][:10]))
        if a and b and None not in (*a,*b,*vals) and b[1]>0:
            growth=100*(a[1]/b[1]-1)
            if abs(vals[0]-growth)<.01 and abs(vals[1]-a[2])<.01 and abs(vals[2]-b[2])<.01:
                disclosed=max(a[0],b[0],r['NOTICE_DATE'][:10],old['NOTICE_DATE'][:10])
                if disclosed<day:
                    day=disclosed
                    source='双源披露日复核'
                    vals=[growth,a[2],b[2]]
        reports[k].append((t,day,[day,*vals,source+t[:10]] if None not in vals else []))
    for v in reports.values():v.sort(reverse=True)
    return reports

def actions():
    return {(r['EX_DIVIDEND_DATE'][:10],r['SECURITY_CODE']):((r['PRETAX_BONUS_RMB'] or 0)/10,1+(r['BONUS_IT_RATIO'] or 0)/10)
            for r in load('披露','分红') if r['ASSIGN_PROGRESS']=='实施分配'}

def tags(reason):
    return {s.strip() for s in re.split(r'[+＋、]',reason or '') if 2<=len(s.strip())<=18
            and not re.search(r'业绩|预增|净利|增长|扭亏|公告|回购|增持|半年报|季报|年报|新股|次新|股权|重组|央企|国资|国企|摘帽|除权|订单|中标|合同|实控人|涨价|^ST|^其他$',s)}

def valuation():
    import duckdb
    file=BASE/'base/valuation.parquet'
    if not file.exists():return
    db=duckdb.connect()
    cur=db.execute("select cast(date as date),stock_code,turn,is_st from read_parquet(?) where date between ? and ? order by 1",[str(file),dates[0],END])
    latest=None
    for batch in iter(lambda:cur.fetchmany(30000),[]):
        for d,k,turn,st in batch:
            if latest!=d:
                if latest:write('状态',str(latest),snap)
                latest=d
                snap={}
            snap[k]=[turn,st]
    if latest:write('状态',str(latest),snap)
    db.close()

def screen(seed=False):
    reports,events,cash=statements(),forecasts(),actions()
    if not path('统计','日线版本').exists():
        write('统计','日线版本',[d for d in dates if path('日线',d).exists()])
    snapshot=set(load('统计','日线版本'))
    series=defaultdict(lambda:deque(maxlen=20))
    groups=defaultdict(dict)
    history=deque(maxlen=25)
    stats=Counter()
    count=Counter()
    daily=[]
    for j,d in enumerate(dates):
        current=date.fromisoformat(d)
        board=load('涨停',d)
        stocks=load('沪深京',d)
        basic=load('状态',d) if path('状态',d).exists() else {}
        source={r[1][3:]:r for r in load('日线',d)['data']} if d in snapshot else {}
        for k,r in source.items():
            if k not in stocks and r[11]=='1' and float(r[7] or 0)>0:
                stocks[k]=[*(round(100*float(x)) for x in r[2:6]),float(r[8]),float(r[7]),round(100*float(r[6])),6]
                stats['补入证券宝']+=1
        quote={}
        entries={}
        for k,(o,h,l,c,a,v,prev,age) in stocks.items():
            row=source.get(k)
            div,ratio=cash.get((d,k),(0,1))
            ref=float(row[6]) if row and row[6] else round((prev/100-div)/ratio+1e-9,2)
            seq=series[k]
            if ref<=0:ref=c/100
            factor=seq[-1]/ref if seq else 1
            m=fmean(list(seq)[-5:])/factor if seq else ref
            f=fmean(seq)/factor if seq else ref
            seq.append(c/100*factor)
            pct=30 if k.startswith('92') else 20 if k.startswith(('68','30')) else 10
            cents=round(ref*100)
            upper,lower=[(cents*(100+n)+50)//100/100 for n in (pct,-pct)]
            eligible=age>=(1 if pct==30 else 5) and a>0 and v>0
            turn,st=basic.get(k,('',None))
            if row:turn,st=row[10],row[-1]=='1'
            if st is None:stats['无风险警示字段']+=1
            valid=eligible and str(st).lower() not in ('true','1','1.0') and h<=round(upper*100) and l>=round(lower*100)
            quote[k]=[ref,upper,lower,m,f,c/100,valid,v]
            if not valid:continue
            z=c==round(upper*100)
            seal=board.get(k) if z else None
            first,opened='',''
            if seal and abs(seal[4]-c/100)<.011:
                first,opened=seal[:2]
                if opened is None and seal[5] is False:
                    opened=0
                    stats['由未回封推断零开板']+=1
                if first and '092500'<first<'093000':first='092500'
                for topic in tags(seal[3]):groups[k][topic]=j
            elif z:stats['涨停无匹配']+=1
            topics=sorted(g for g,last in groups[k].items() if j-last<60)
            if topics:stats['有标签股日']+=1
            if z and opened in ('',None):stats['开板缺报']+=1
            stats['入池基础股日']+=1
            r=dict(zip(FIELDS,[d,k,'1',str(int(pct==10)),seq[-1],h/100*factor,a,str(int(z)),turn if turn is not None else '',first or '',opened if opened is not None else '','|'.join(topics)]))
            for t,day,vals in reports.get(k,()):
                if day<d:
                    i=bisect_right(dates,day)
                    if vals and (i or (current-date.fromisoformat(day)).days<150):
                        r.update(zip(EXTRA[:5],[dates[i] if i else day,*vals[1:]]))
                    break
            if (d,k) in events:
                stamp,change=events[d,k]
                r.update(zip(EXTRA[8:],['预增',change,'东财预告'+stamp]))
            entries[k]=read_row(r,current)
        history.append((current,entries))
        if seed:
            if d==END:
                picks,phase=select(history)
                expect=load('统计','候选')[-1]
                assert [list(x) for x in picks if x[0]!='S1原池']==expect[1] and phase==expect[2]
                write('模拟','预热',dict(history=[[str(t),r] for t,r in history],series={k:list(v) for k,v in series.items()},groups=groups))
                return
            continue
        write('参考',d,quote)
        write('标签',d,{k:r['g'] for k,r in entries.items() if r['g']})
        if j>=24:
            picks,phase=select(history)
            picks=[p for p in picks if p[0]!='S1原池']
            if d<END:count.update(p[0] for p in picks)
            daily.append((d,picks,phase))
        if j%20==0:print(d,len(entries),len(source),len(basic),flush=True)
    write('统计','候选',daily)
    write('统计','筛选',count)
    write('统计','筛选质量',stats)
    print(count,stats)

if __name__=='__main__':
    if 'valuation' in sys.argv:valuation()
    screen()
