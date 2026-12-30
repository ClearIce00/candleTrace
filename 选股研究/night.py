"""晚间观察名单。收盘冻结，下一交易日独立记分。"""
from collections import defaultdict
from statistics import mean,median
from math import ceil
from live_feed import get,prior_seed
from market_sync import load,path,write

BOOK='晚选一期'


def build(d):
    a=get('选股'+d)
    s=prior_seed(d)
    q=get('收盘'+d)
    return select_close(d,a,s,q)


def select_close(d,a,s,q):
    hist=[x for _,x in s['history']]
    if s['history'][-1][0]!=d or len(hist)<20:
        raise ValueError('晚选预热日期或长度不足')
    today=hist[-1]
    moves={k:100*(q[k][3]/q[k][4]-1) for k in today}
    groups=defaultdict(list)
    gains={}
    for k in today:
        if k not in hist[-6]:continue
        gains[k]=100*(today[k]['c']/hist[-6][k]['c']-1)
        for g,j in s['groups'].get(k,{}).items():
            if 0<=s['number']-j<20:groups[g].append(k)
    groups={g:v for g,v in groups.items() if len(v)>=10}
    strength={g:mean(gains[k] for k in v) for g,v in groups.items()}
    order=sorted(groups,key=lambda g:(-strength[g],g))
    rows=[]
    used=set()

    def add(k,route,why,kind):
        name,_,_,c,p,o,h,l,v,amt,*_=q[k]
        seq=list(s['series'][k])
        line=mean(seq[-5:])*c/seq[-1]
        rows.append(dict(k=k,name=name,route=route,why=why,kind=kind,c=c,h=h,
                         line=round(line,2),change=round(moves[k],2),amt=round(amt/1e8,1)))
        used.add(k)

    zd=[]
    for i,g in enumerate(order):
        v=groups[g]
        hits=sum(today[k]['z'] for k in v)
        if i>=ceil(len(order)/5) and (hits<3 or hits<=sum(hist[-2].get(k,{}).get('z',0) for k in v)):continue
        for rank,k in enumerate(sorted(v,key=lambda x:(-gains[x],x))[:3],1):
            if not today[k]['main'] or not all(k in day for day in hist):continue
            seq=[day[k]['c'] for day in hist]
            if seq[-1]<=mean(seq[-20:]):continue
            z=[day[k]['z'] for day in hist[-5:]]
            cross=any(z) and not all(z[-3:])
            touch=any(seq[j]>max(seq[j-19:j]) for j in range(19,len(seq))) and seq[-1]>mean(seq[-5:])
            if cross or touch:
                why=f'{g} · 组内{len(v)}只近5日平均{strength[g]:+.1f}%，个股{gains[k]:+.1f}% 排第{rank}，站上20日线。'
                zd.append((rank,i,k,g,why+('近5日有板且非连续3板' if cross else '近期创20日收盘新高'),'突破' if cross else '回踩'))
    themes=set()
    for _,_,k,g,why,kind in sorted(zd):
        if k in used or g in themes:continue
        add(k,'ZD',why,kind)
        themes.add(g)
        if len(used)==3:break
    votes=defaultdict(dict)
    for strategy,rank,k,note in a['daily'][1]:
        if strategy in ('S1','S2','S4','S6','S8') and k in today:
            votes[k][strategy]=note
    short=[]
    for k,v in votes.items():
        c,p,o,h,l,vol,amt=q[k][3:10]
        if k in used or moves[k]<2 or amt<3e8 or h<=l or c<l+.7*(h-l) or c<amt/vol:continue
        short.append((-len(v),-amt,k))
    for _,_,k in sorted(short)[:3]:
        add(k,'短线',' · '.join(t+' '+n for t,n in votes[k].items()),'承接')
    for r in rows:
        k=r['k']
        c,p,o,h,l,vol,amt=q[k][3:10]
        heat=max((strength[g] for g in groups if k in groups[g]),default=0)
        trend=gains.get(k,0)
        r['factors']=[round(25*min(1,max(0,heat/15)),1),round(20*min(1,max(0,trend/30)),1),
                      round(15*min(1,amt/2e9),1),round(15*(c-l)/(h-l),1) if h>l else 0,
                      10 if c>r['line'] else 0,min(10,len(votes.get(k,{}))*3),round(5*sum(x>0 for x in moves.values())/len(today),1)]
        r['score']=round(sum(r['factors']),1)
    return dict(day=d,phase=a['daily'][2],warnings=a['warnings'],up=sum(x>0 for x in moves.values()),
                down=sum(x<0 for x in moves.values()),n=len(today),mid=round(median(moves.values()),2),
                boards=sum(r['z'] for r in today.values()),rows=rows)


def score(report,d):
    quotes=get('收盘'+d)
    out=[]
    for row in report['rows']:
        r=quotes.get(row['k'])
        if not r or r[1]!=d or min(r[3],r[4],r[6],r[8])<=0:continue
        out.append(dict(k=row['k'],route=row['route'],peak=round(100*(r[6]/r[4]-1),4),
                        close=round(100*(r[3]/r[4]-1),4),hit=r[6]>=round(r[4]*1.05,8)))
    chosen={r['k'] for r in report['rows']}
    missed=[]
    for k,r in quotes.items():
        if k in chosen or len(r)<10 or r[1]!=d or not k.startswith(('00','30','60','68')):continue
        if 'ST' in r[0].upper() or min(r[3],r[4])<=0 or r[9]<3e8:continue
        gain=100*(r[3]/r[4]-1)
        if gain>=5:missed.append([k,r[0],round(gain,2)])
    return dict(day=d,rows=out,missed=sorted(missed,key=lambda x:-x[2])[:5])


def sync():
    days=get('交易日',[])
    if not days:return
    d=days[-1]
    pending=len(days)>1 and path(BOOK,days[-2]).exists() and not path(BOOK+'验证',days[-2]).exists()
    if not path('模拟','收盘'+d).exists() or get('行情'+d,{}).get('count')!=48:return
    if not path(BOOK,d).exists():write(BOOK,d,build(d))
    if pending:
        write(BOOK+'验证',days[-2],score(load(BOOK,days[-2]),d))
    from night_flow import schedule
    schedule(d,load(BOOK,d)['rows'])


def reports():
    from night_trade import ACCOUNT,decorate
    out=[]
    days=get('交易日',[])
    for i in reversed(range(len(days))):
        d=days[i]
        if path(BOOK,d).exists():
            item=decorate(load(BOOK,d))
            if i+1<len(days) and path(ACCOUNT,days[i+1]).exists():
                item['paper']=load(ACCOUNT,days[i+1])
            if path(BOOK+'验证',d).exists():item['result']=load(BOOK+'验证',d)
            from night_open import OPEN
            from night_trade import ordered
            if path('晚选因子',d).exists():
                item['rows']=load('晚选因子',d)['rows']
            item['experiments']={}
            for m in OPEN:
                state={}
                if i+1<len(days) and path(ACCOUNT+m,days[i+1]).exists():
                    state=load(ACCOUNT+m,days[i+1])
                item['experiments'][m]=dict(picks=[r['k'] for r in ordered(item['rows'],m)[:3]],state=state)
            out.append(item)
            if len(out)==31:break
    return out


if __name__=='__main__':
    sync()
    print(reports()[:1])


def chart(k,d):
    from snapshot import ROOT
    from night_trade import ACCOUNT,TIMES
    import duckdb
    data={}
    for folder,end in [(ROOT,'2026-12-18'),(ROOT/'新增','2026-12-25')]:
        file=folder/'daily.parquet'
        if not file.exists() or (folder!=ROOT and d<='2026-12-18'):continue
        db=duckdb.connect()
        try:
            rows=db.execute("""select date::date,open,high,low,close,amount,volume
                from read_parquet(?) where stock_code=? and date::date<=? and volume>0
                order by date desc limit 120""",[str(file),k,min(d,end)]).fetchall()
            for day,o,h,l,c,a,v in rows:
                data[str(day)]=[str(day),*[round(x*100) for x in (o,h,l,c)],a,v]
        finally:db.close()
    events=[]
    minute=[]
    for day in get('交易日',[]):
        if day>d:continue
        if path(ACCOUNT,day).exists():
            events.extend(x for x in load(ACCOUNT,day)['events'] if x[2]==k)
        q=get('收盘'+day,{}).get(k)
        if q and q[8]>0:data[day]=[day,*[round(q[j]*100) for j in (5,6,7,3)],q[9],q[8]]
        if day==d:
            meta=get('行情'+day)
            for t in TIMES[:meta['count']]:
                r=load('模拟柱',day+'-'+t).get(k)
                if r and r[4]:minute.append([day+' '+t,*[round(x*100) for x in r[:4]],r[5],r[4]])
    if not minute and d<='2026-12-25':
        root=ROOT if d<='2026-12-18' else ROOT/'新增'
        file=root/('5min_clean/year='+d[:4]+'/part-0.parquet')
        if file.exists():
            db=duckdb.connect(config={'threads':2})
            try:
                for t,o,h,l,c,a,v in db.execute("""select strftime(datetime,'%H%M'),open,high,low,close,amount,volume
                    from read_parquet(?) where stock_code=? and date::date=? and volume>0 order by datetime""",
                    [str(file),k,d]).fetchall():
                    minute.append([d+' '+t,*[round(x*100) for x in (o,h,l,c)],a,v])
            finally:db.close()
    from night_flow import GROUP,study,published
    extra=load(GROUP,d+k) if path(GROUP,d+k).exists() else {}
    bars=[data[t] for t in sorted(data)[-120:]]
    limit=get('行情'+d,{}).get('refs',{}).get(k,[None,None])[1]
    if bars and bars[-1][0]==d and not extra.get('flow'):
        extra['flow']=published(d,k,bars[-1][4]/100) or None
    return dict(bars=bars,minute=minute,events=events,**study(bars,minute,extra,d,limit))
