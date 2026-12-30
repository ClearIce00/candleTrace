"""成交现金流与市场路径分离。未来行情只在所有账户回放结束后读取。"""
from collections import defaultdict
from functools import lru_cache
import json
from duo import TAGS,EXTRA_DAY,ROOT,HERE,read,TIMES
from core_run import END
from duo_report import actions,metrics,CASH
from advance_report import walk
from life import OPTIONS
import catalog

BASE='S78-Base'


def pairs(curve,fills,divs):
    """以首次买入到股数归零为一笔，逐日核对现金和持股数。"""
    daily=defaultdict(list)
    for f in fills:daily[f[1]].append(f)
    held={}
    cash=CASH
    for row in curve:
        day=row[1]
        for code,(qty,_) in held.items():
            div,ratio=divs[day].get(code,(0,1))
            cash+=qty*div
            held[code][0]=round(qty*ratio)
        for f in daily.get(day,()):
            _,_,_,k,side,_,q,p,fee,*_=f
            n,legs=held.setdefault(k,[0,[]])
            change=q if side=='买' else -q
            cash-=change*p+fee
            legs.append(f)
            held[k][0]=n+change
            if n+change<0:raise ValueError('超卖 '+day+k)
            if n+change==0:
                yield legs
                del held[k]
        if len(held)>3:raise ValueError("持仓超限")
        if len(row)>3 and (abs(row[3]-cash)>.015 or row[4]!=len(held)):
            raise ValueError(f'现金或股数不平 {day} {cash} {row}')
    if set(daily)-{r[1] for r in curve}:
        raise ValueError('成交超出区间')


def dataset(end,misses=None):
    from market_sync import load
    tags=TAGS+[d for d in (EXTRA_DAY,END) if d<=end]
    divs=actions(end>=EXTRA_DAY)
    if end==END:divs[end]=load('模拟','行情'+end)['actions']
    paths=defaultdict(lambda:([],[]))
    folders=catalog.groups(end)
    for tag in tags:
        for group,folder in folders.items():
            if not (folder/(tag+'.gz')).exists():
                if tag in TAGS or group in ('生命周期','入场交叉','加仓研究'):raise ValueError('缺分区 '+tag+group)
                continue
            for k,r in read(tag,folder).items():
                if group=='三股':r=r['arms'][1]
                if misses is not None and 'misses' in r:
                    misses[k].extend(r['misses'])
                c,f=paths[group+'/'+k]
                c.extend(r['curve'])
                f.extend(r['fills'])
    if paths['生命周期/'+BASE]!=paths['核心/S78-早退基线']:raise ValueError('早退基线不一致')
    dates=[r[1] for r in paths['生命周期/'+BASE][0]]
    if dates!=sorted(set(dates)) or dates[-1]!=end or len(dates)!=1207+len(tags)-len(TAGS):
        raise ValueError('交易日不连续')
    trials={}
    for k,(_,note) in OPTIONS.items():
        key='S78-'+k
        c,f=paths['生命周期/'+key]
        if [r[1] for r in c]!=dates or any(r[4]>3 for r in c):raise ValueError(key)
        trials[key]=dict(metrics=metrics(c,f),note=note)
    # ZD 档案按当时引擎的费率重算。
    from backtest import FEE
    zd=json.loads((HERE.parent/'docs/duo.json').read_text('utf8'))['zd']
    for k,r in zd['rows'].items():
        if 'nodes' not in r:continue
        fills=[]
        for d,t,code,side,q,p,_,why,_,route in r['nodes']:
            if d>end:continue
            v=q*p
            fee=round(max(5,v*FEE),2)+(round(v*(.001 if d<'2023-08-28' else .0005),2) if side=='卖' else 0)
            fills.append([k,d,t,code,side,route,q,p,round(fee,2),why])
        paths['ZD/'+k]=([[None,d] for d in dates],fills)
    books={k:list(pairs(c,f,divs)) for k,(c,f) in paths.items()}
    return dates,divs,books,trials,paths,{(f[1],f[3]) for _,fills in paths.values() for f in fills}


def prices(dates,books,nodes,misses=None):
    import duckdb,snapshot
    from live_feed import Tape,get
    needed=defaultdict(set)
    for d,k in nodes:
        needed[next(t for t in TAGS+[EXTRA_DAY,END] if d<=t)].add((d,k))
    bars={}
    daily={}
    first=dates[0]
    for tag,days in sorted(needed.items()):
        print('诊断行情',tag,len(days),flush=True)
        catalog.candles(tag,days,bars,full=True)
    # 仅保留持仓及前后观察区间所需日线。
    ix={d:i for i,d in enumerate(dates)}
    watch=defaultdict(set)
    for trades in books.values():
        for legs in trades:
            k=legs[0][3]
            for d in dates[max(0,ix[legs[0][1]]-6):ix[legs[-1][1]]+11]:watch[d].add(k)
    for rows in (misses or {}).values():
        for d,k,*_ in rows:
            for day in dates[ix[d]+1:ix[d]+6]:watch[day].add(k)
    for folder,last in [(ROOT,TAGS[-2]),(snapshot.extension(),TAGS[-1])]:
        with duckdb.connect(config={'threads':2,'memory_limit':'1GB'}) as db:
            cur=db.execute("""select date::date,stock_code,open,high,low,close,volume
                from read_parquet(?) where date between ? and ? and volume>0""",
                [str(folder/'daily.parquet'),first,last])
            while batch:=cur.fetchmany(50000):
                for d,k,*v in batch:
                    day=str(d)
                    if k in watch.get(day,()):daily[day,k]=v
        first='2026-12-19'
    for d in (EXTRA_DAY,END):
        if d not in dates:continue
        tape=Tape(get('行情'+d))
        for k in watch[d]:
            if k not in tape.keys():continue
            seq=[b for b in tape[k] if b[4]]
            if seq:daily[d,k]=[seq[0][0],max(b[1] for b in seq),min(b[2] for b in seq),seq[-1][3],sum(b[4] for b in seq)]
    return bars,daily


def pct(price,base):
    return round(100*(price/base-1),3) if price and base else None


def diagnose(legs,dates,ix,divs,bars,daily):
    _,start,t,k,_,route,_,entry,*_=legs[0]
    _,end,u,_,_,_,_,sell,_,why,*_=legs[-1]
    a,b=ix[start],ix[end]
    i,j=TIMES.index(t),TIMES.index(u)
    seq,tail=bars[start+k],bars[end+k]
    # 每次成交发生在柱开，先处理数量变化，再计入该柱高低。
    qty=cost=flow=best=worst=0
    events=defaultdict(list)
    for f in legs:events[f[1]].append(f)
    for day in dates[a:b+1]:
        div,ratio=divs[day].get(k,(0,1))
        flow+=div*qty
        qty=round(qty*ratio)
        def mark(h,l):
            nonlocal best,worst
            if cost:
                best=max(best,100*(flow+qty*h)/cost)
                worst=min(worst,100*(flow+qty*l)/cost)
        if day not in events:
            v=daily.get((day,k))
            if v:mark(v[1],v[2])
            continue
        bytime={f[2]:f for f in events[day]}
        if len(bytime)!=len(events[day]):raise ValueError('同柱多单')
        for time,bar in zip(TIMES,bars[day+k],strict=True):
            if time in bytime:
                _,_,_,_,side,_,q,p,fee,*_=bytime[time]
                if not bar or not bar[2]-.001<=p<=bar[1]+.001:raise ValueError('价格越界 '+day+k)
                if side=='买':
                    cost+=q*p+fee
                    flow-=q*p+fee
                    qty+=q
                else:
                    qty-=q
                    flow+=q*p-fee
                mark(p,p)
            if qty and bar:mark(bar[1],bar[2])
    if qty:raise ValueError('未平仓')
    net=100*flow/cost
    def at(s,n):
        return s[n][3] if 0<=n<len(s) and s[n] else None
    def offset(pos,n,field=3):
        if not 0<=pos+n<len(dates):return None
        r=daily.get((dates[pos+n],k))
        return r[field] if r else None
    def path(pos,n):
        # 一股起始，跨除权日计入现金与送转；观察窗不满时不补零。
        if pos+n>=len(dates):return []
        shares=1
        cash=0
        out=[]
        for d in dates[pos+1:pos+n+1]:
            div,ratio=divs[d].get(k,(0,1))
            cash+=div*shares
            shares*=ratio
            r=daily.get((d,k))
            out.append([v*shares+cash for v in r[:4]] if r else None)
        return out
    prev=seq[:i]
    volume=sum(x[4] for x in prev if x)
    amount=sum(x[5] or 0 for x in prev if x)
    if any(x and not x[5] for x in prev):amount=0
    prior_vol=[offset(a,-n,4) for n in range(1,7)]
    volume_change=pct(prior_vol[0],sum(prior_vol[1:])/5) if all(prior_vol) else None
    recent=seq[i-4:i]
    shrink=pct(recent[-1][4],sum(r[4] for r in recent[:3])/3) if len(recent)==4 and all(recent) else None
    prior=at(seq,i-1)
    pre=[pct(at(seq,i-1),at(seq,i-1-n)) for n in (3,6)]
    nextday=path(a,1)
    after=path(b,min(10,len(dates)-b-1))
    def future(n):
        return pct(after[n-1][3],sell) if len(after)>=n and after[n-1] else None
    highs=[x[1] for x in after if x]
    lows=[x[2] for x in after if x]
    before=[]
    for n in (1,5):
        h=path(a-1-n,n) if a>n else []
        before.append(pct(h[-1][3],offset(a,-1-n)) if h and h[-1] else None)
    # 压缩包列序与研究台一致。0—8 标识与净额，9—13 持仓质量，14—24 买入窗口，
    # 25—32 卖出窗口，33—37 持有日数、首末价格、相对成交量。
    return [k,start,t,end,u,route,why,len(legs),round(flow,2),round(net,3),
            round(best,3),round(worst,3),round(best-net,3),round(100*net/best,2) if best>0 else None,
            *before,*pre,pct(prior,amount/volume if volume else None),
            *[pct(at(seq,i+n-1),entry) for n in (1,3,6)],pct(offset(a,0),entry),
            *[pct(nextday[0][field],entry) if nextday and nextday[0] else None for field in (0,3)],
            pct(at(tail,j+5),sell),pct(offset(b,0),sell),*[future(n) for n in (1,3,5,10)],
            pct(max(highs),sell) if len(highs)==10 else None,pct(min(lows),sell) if len(lows)==10 else None,
            b-a+1,round(entry,3),round(sell,3),volume_change,shrink]


def seat_audit(misses,dates,ix,divs,bars,daily,paths,books):
    # 被拦信号只作事后价格诊断，不参与下单。每股每日只记首个拥堵信号。
    out={}
    for name,rows in misses.items():
        fills=paths['加仓研究/'+name][1]
        bought={(r[1],r[3]) for r in fills if r[4]=='买'}
        result=[]
        for d,k,i,why,held,pending in rows:
            seq=bars.get(d+k)
            if not seq or not 0<=i<47 or not seq[i+1]:continue
            price=seq[i+1][0]
            future=[]
            shares,cash=1,0
            for day in dates[ix[d]+1:ix[d]+6]:
                div,ratio=divs[day].get(k,(0,1))
                cash+=shares*div
                shares*=ratio
                bar=daily.get((day,k))
                future.append(pct(bar[3]*shares+cash,price) if bar else None)
            result.append([d,k,TIMES[i],why,held,pending,(d,k) in bought,price,
                           *[(future[n] if n<len(future) else None) for n in (0,2,4)]])
        out[name]=dict(signals=len(rows),rows=result)
    base='加仓研究/S78-EntryDouble'
    hold='加仓研究/S78-EntryNextHold'
    hold_fills=paths[hold][1]
    held_buys={(f[1],f[2],f[3]) for f in hold_fills if f[4]=='买'}
    cases=[]
    for legs in books[base]:
        _,d,t,k,*_=legs[0]
        if (d,t,k) in held_buys:continue
        evidence=next((r for r in out['S78-EntryNextHold']['rows'] if r[:3]==[d,k,TIMES[TIMES.index(t)-1]]),None)
        sales=[[f[3],f[2],f[9]] for f in hold_fills if f[1]==d and f[4]=='卖']
        cases.append([d,k,t,evidence,sales])
    return dict(groups=out,cases=cases)


def winner_audit(accounts,records,books,dates,ix,divs,bars,daily):
    # 只在回放结束后提取。门槛按首买价和持有期复权价格计算，卖出柱只取实际卖价。
    name='加仓研究/S78-EntryPSize33'
    result=[]
    for idx,legs in zip(accounts[name],books[name],strict=True):
        r=records[idx]
        if r[9]<10:continue
        k,start,t,end,u=r[:5]
        buys=legs[:-1]
        assert all(f[4]=='买' and f[1]==start for f in buys)
        entry=buys[0][7]
        added=sum(f[6] for f in buys[1:])
        weight=added/sum(f[6] for f in buys)
        proceeds=r[8]+sum(f[6]*f[7]+f[8] for f in buys)
        add_net=round(weight*proceeds-sum(f[6]*f[7]+f[8] for f in buys[1:]),2)
        hits=[None]*3
        shares,div=1,0
        peak=entry
        pull=0
        missing=0
        for dayno,d in enumerate(dates[ix[start]:ix[end]+1],1):
            if d!=start:
                cash,ratio=divs[d].get(k,(0,1))
                div+=cash*shares
                shares*=ratio
            if d in (start,end):
                seq=bars[d+k]
                part=seq[TIMES.index(t):] if d==start else seq[:TIMES.index(u)]
                valid=[v for v in part if v]
                if d==end:valid.append([legs[-1][7]]*4)
                high=max(v[1] for v in valid)
                close=valid[-1][3]
            else:
                row=daily.get((d,k))
                if not row:
                    missing+=1
                    continue
                high,close=row[1],row[3]
            for j,line in enumerate((5,10,20)):
                if hits[j] is None and pct(high*shares+div,entry)>=line:hits[j]=dayno
            value=close*shares+div
            peak=max(peak,value)
            pull=min(pull,pct(value,peak))
        result.append([idx,add_net,*hits,pull,missing])
    return result


def compare93(audit,dates,ix,accounts,records,paths):
    from timing import DEST
    from daily93 import daily_check,minute_check
    from statistics import median
    ranks={}
    for day in TAGS:
        if day<=dates[-1]:
            for d,p in read(day,DEST)['S78-EntryPSize33']['ma93'].items():
                ranks.setdefault(d,p)
    name='加仓研究/S78-EntryPSize33'
    cohort=[]
    for i in accounts[name]:
        r=records[i]
        prev=dates[ix[r[1]]-1] if ix[r[1]] else max(d for d in ranks if d<r[1])
        ma=ranks.get(prev,{}).get(r[0]) if r[5]=='S7' else None
        cohort.append([i,*(ma or [None]*4)])
    def group(row):
        r=records[row[0]]
        return '亏损' if r[8]<0 else '大盈利' if r[9]>=10 else '其他'
    groups=[]
    for label in ('亏损','大盈利','其他','卖后十日上涨','卖后十日未涨'):
        sample=[]
        for row in cohort:
            r=records[row[0]]
            if group(row)==label or (label.startswith('卖后') and group(row)=='大盈利' and r[30]!=None and (r[30]>0)==label.endswith('上涨')):
                sample.append([*row[1:],*[r[j] for j in (19,20,21,22,11,33,30)]])
        groups.append([label,len(sample),*[round(median(vals),4) if (vals:=[v for v in col if v!=None]) else None for col in zip(*sample)]])
    def closed(k):
        return {tuple(records[i][:3]):records[i] for i in accounts[k]}
    base=closed(name)
    paired=[]
    retry=[]
    for key in audit['ma']:
        k='加仓研究/'+key
        alt=closed(k)
        common=base.keys()&alt.keys()
        added={(f[3],f[1],f[2]) for f in paths[k][1] if f[9]=='二次确认加仓'}
        if added:
            # 以上次首买为索引，避免将同一股票不同轮次的加仓混在一起。
            first={}
            chosen=set()
            for f in paths[k][1]:
                code=f[3]
                if f[4]=='买' and f[9]=='首次确认':first[code]=(code,f[1],f[2])
                if (code,f[1],f[2]) in added:chosen.add(first[code])
            done=chosen&alt.keys()
            matched=done&common
            retry.append([key,len(added),len(done),sum(alt[j][8]<0 for j in done),
                          round(sum(alt[j][8] for j in done),2),len(matched),
                          round(sum(alt[j][8]-base[j][8] for j in matched),2)])
        ran=[j for j in common if base[j][9]>=10 and base[j][30]!=None and base[j][30]>0]
        paired.append([key,sum(f[9]=='二次确认加仓' for f in paths[k][1]),len(common),
                       sum(base[j][9]>=10 for j in common),len(ran),
                       round(sum(alt[j][8]-base[j][8] for j in ran),2),sum(alt[j][3:5]!=base[j][3:5] for j in ran)])
    bands=[]
    for year in ['全期',*sorted({records[v[0]][1][:4] for v in cohort})]:
        for low,high in [(-5,-2),(-2,0),(0,2),(2,float('inf'))]:
            sample=[records[i] for i,g,*_ in cohort if g is not None and low<=g<high and
                    (year=='全期' or records[i][1].startswith(year))]
            bands.append([year,f'{low}至{high}%' if high<100 else '2%以上',len(sample),
                          sum(r[8]<0 for r in sample),sum(r[9]>=10 for r in sample),
                          round(sum(r[8] for r in sample),2)])
    audit.update(retry93=retry,bands93=bands,cohort=cohort,groups93=groups,paired93=paired,daily93=[],minute93=[])
    try:
        audit['daily93']=daily_check()
        audit['minute93']=minute_check()
    except (OSError,ValueError) as exc:
        print('早期扩展文件暂不可用',exc)


def build(end=END):
    misses=defaultdict(list)
    dates,divs,books,trials,paths,nodes=dataset(end,misses)
    nodes.update((d,k) for rows in misses.values() for d,k,*_ in rows)
    bars,daily=prices(dates,books,nodes,misses)
    ix={d:i for i,d in enumerate(dates)}
    records=[]
    @lru_cache(None)
    def record(key):
        records.append(diagnose([(None,*f) for f in key],dates,ix,divs,bars,daily))
        return len(records)-1
    accounts={k:[record(tuple(tuple(f[1:10]) for f in legs)) for legs in trades] for k,trades in books.items()}
    extra={}
    if '入场交叉/'+BASE in paths:
        from edge_report import audit
        extra['edge']=audit(paths,accounts,records,dates,divs,daily,books)
    if '加仓研究/S78-Add15' in paths:
        from timing import compare
        extra['timing']=compare(paths,dates)
        if 'S78-EntryPFlow' in extra['timing']['rows']:
            from priority_report import build as priority
            extra['timing']['priority']=priority(paths,accounts,records,extra['timing']['rows'])
            extra['timing']['priority']['audit']['winners']=winner_audit(accounts,records,books,dates,ix,divs,bars,daily)
            compare93(extra['timing']['priority']['audit'],dates,ix,accounts,records,paths)
        if misses:
            extra['timing']['seats']=seat_audit(misses,dates,ix,divs,bars,daily,paths,books)
    catalog.build(bars,end)
    catalog.save('life',dict(end=end,accounts=accounts,records=records,trials=trials,
                             tests=walk(trials,lambda k:BASE),**extra))
    print('账户、平仓、去重路径',len(accounts),sum(map(len,accounts.values())),len(records))


if __name__=='__main__':build()
