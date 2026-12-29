"""复核现金、逐笔费用与分红，按平仓路线归因。"""
import json
from collections import defaultdict
from duo import HERE,ROOT,OUT,TAGS,EXTRA_DAY,read,PLANS
from cap_run import read as reference
from cap_report import measure,verify_limit,CASH

YEARS=range(2022,2027)


def actions(extra):
    import duckdb
    from snapshot import extension
    result=defaultdict(dict)
    for folder,a,b in [(ROOT,'2022-01-01',TAGS[-2]),(extension(),'2026-12-19',TAGS[-1])]:
        rows=duckdb.sql("""select stock_code,ex_date,bonus_shares,transfer_shares,cash_dividend
            from read_parquet(?) where ex_date between ? and ? and progress='实施'
            and ann_date<=ex_date order by ann_date""",params=[str(folder/'dividends.parquet'),a,b])
        for k,d,x,y,c in rows.fetchall():
            result[str(d)][k]=((c or 0)/10,1+((x or 0)+(y or 0))/10)
    if extra:
        from market_sync import load
        result[EXTRA_DAY]=load('模拟','行情'+EXTRA_DAY)['actions']
    return result


def explain(curve,fills,divs):
    by_day=defaultdict(list)
    for f in fills:by_day[f[1]].append(f)
    book={}
    closed=[]
    cash=CASH
    for _,day,_,balance,n,*_ in curve:
        for k,p in book.items():
            div,ratio=divs[day].get(k,(0,1))
            cash+=div*p[0]
            p[1]+=div*p[0]
            p[0]=round(p[0]*ratio)
        for _,_,_,k,side,route,q,price,fee,why,_ in by_day[day]:
            delta=q*price*(-1 if side=='买' else 1)-fee
            cash+=delta
            if side=='买':
                p=book.setdefault(k,[0,0,False])
                p[2]=p[0]>0
                p[0]+=q
                p[1]+=delta
            else:
                qty,profit,added=book.pop(k)
                if qty!=q:raise ValueError('数量不平 '+day+k)
                closed.append((route,why,added,profit+delta))
            if len(book)>3:raise ValueError('超过三席')
        if abs(balance-cash)>.011 or n!=len(book):raise ValueError('余额或数量不平 '+day)
    groups=defaultdict(list)
    for route,why,added,p in closed:
        for label in ('全部',route+' · '+why,route+(' · 有加仓' if added else ' · 未加仓')):
            groups[label].append(p)
    out=[]
    for label,values in groups.items():
        wins=[p for p in values if p>0]
        losses=[p for p in values if p<0]
        out.append([label,len(values),100*len(wins)/len(values),sum(wins)/max(1,len(wins)),
                    sum(losses)/max(1,len(losses)),sum(values),sum(values)-sum(sorted(wins,reverse=True)[:5])])
    return out


def summarize(c,f,start):
    m=measure(c,f,start)
    return {k:round(m[k],6) for k in ('ret','dd','use','cost','count','peak','empty')}


def walk(rows):
    # 各固定规则分别保留测试结果。只在同一路线的三个固定预算中择一。
    tests=[]
    for y in range(2024,2027):
        for s in ('S7','S8','S78'):
            def score(k):
                return sum(rows[k]['metrics'][str(t)]['ret']-rows[k]['metrics'][str(t)]['dd']
                           for t in (y-2,y-1))/2
            key=max((s+'-'+n for n in ('10','20','30')),key=score)
            tests.append([y,key,score(key)])
    return tests


def metrics(c,f):
    result={'全期':summarize(c,f,CASH)}
    for period in ['2024起',*map(str,YEARS)]:
        start=int(period[:4])
        end=2026 if period.endswith('起') else start
        part=[x for x in c if start<=int(x[1][:4])<=end]
        initial=next((x[2] for x in reversed(c) if int(x[1][:4])<start),CASH)
        result[period]=summarize(part,[x for x in f if start<=int(x[1][:4])<=end],initial)
    return result


def build(extra=None):
    if extra is None:extra=(OUT/(EXTRA_DAY+'.gz')).exists()
    divs=actions(extra)
    paths=defaultdict(lambda:([],[]))
    for tag in TAGS+([EXTRA_DAY] if extra else []):
        data=read(tag)
        if set(data)!={s+'-'+v for s in ('S7','S8','S78') for v in PLANS}:raise ValueError('版本缺失')
        base=reference(tag)
        for s,key in [('S7','S7-regime'),('S8','S8-core')]:
            for field in ('curve','fills'):
                if data[s+'-原预算'][field]!=base[key]['arms'][1][field]:
                    raise ValueError('基线偏差 '+key+tag+field)
        del base
        for k,item in data.items():
            c,f=paths[k]
            c.extend(item['curve'])
            f.extend(item['fills'])
    rows={}
    days=[r[1] for r in paths['S7-原预算'][0]]
    if days!=sorted(set(days)) or len(days)!=1207+int(extra):raise ValueError('交易日异常')
    for k,(c,f) in paths.items():
        if [r[1] for r in c]!=days:raise ValueError('日历不齐')
        verify_limit(c,f)
        rows[k]=dict(metrics=metrics(c,f),groups=explain(c,f,divs))
    result=dict(rows=rows,tests=walk(rows),end=days[-1],days=len(days))
    dest=OUT/'研究.json'
    if dest.exists():
        prev=json.loads(dest.read_text('utf8'))
        for field in ('advance','follow','cross','core','runner','zd','transfer'):
            if field in prev:result[field]=prev[field]
    temp=dest.with_suffix('.tmp')
    temp.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),'utf8')
    temp.replace(dest)
    print(dest,len(days),result['tests'])
    for k,v in rows.items():print(k,*[round(x,2) for x in v['metrics']['全期'].values()])


if __name__=='__main__':build()
