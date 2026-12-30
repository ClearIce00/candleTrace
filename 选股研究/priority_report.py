"""同柱择优的半年度滚动对照、收益顺序压力与已平仓利润归因。"""
from collections import defaultdict
from random import Random
from statistics import median
from cap_report import CASH


def window(nav):
    peak=nav[0]
    dd=0
    for v in nav[1:]:
        peak=max(peak,v)
        dd=max(dd,1-v/peak)
    return 100*(nav[-1]/nav[0]-1),100*dd


def stability(curve):
    # 窗口以前一日净值为起点，逐半年向后推移。四个半年训练，一个半年观察。
    nav=[CASH]+[r[2] for r in curve]
    bounds=[0]+[i for i in range(1,len(curve)) if
                (curve[i][1][:4],curve[i][1][5:7]<'07')!=(curve[i-1][1][:4],curve[i-1][1][5:7]<'07')]+[len(curve)]
    if len(bounds)!=11:raise ValueError('半年度窗口不完整')
    out=[]
    for j in range(4,10):
        gain,dd=window(nav[bounds[j-4]:bounds[j]+1])
        ret,risk=window(nav[bounds[j]:bounds[j+1]+1])
        out.append([gain-dd,ret,risk])
    # 重排连续20日收益块，保留块内收益顺序，终值不变。仅诊断路径风险。
    rng=Random(900)
    returns=[v/u for u,v in zip(nav,nav[1:])]
    blocks=[returns[i:i+20] for i in range(0,len(returns),20)]
    risks=[]
    for _ in range(300):
        rng.shuffle(blocks)
        value=peak=1
        dd=0
        for block in blocks:
            for r in block:
                value*=r
                peak=max(value,peak)
                dd=max(dd,1-value/peak)
        risks.append(100*dd)
    months={}
    for j,r in enumerate(curve):
        m=r[1][:7]
        months[m]=months.get(m,1)*returns[j]
    return out,round(sorted(risks)[284],3),{k:round(100*(v-1),4) for k,v in months.items()}


def attribution(ids,records):
    ordered=sorted(ids,key=lambda i:records[i][8],reverse=True)
    rows=[records[i] for i in ordered]
    groups=defaultdict(list)
    stocks=defaultdict(float)
    for r in rows:
        stocks[r[0]]+=r[8]
        for label in (r[5],r[3][:4],'持有2日以内' if r[33]<=2 else '持有3至5日' if r[33]<=5 else '持有6日以上'):
            groups[label].append(r)
    def net(a):return round(sum(r[8] for r in a),2)
    win=sum(max(0,r[8]) for r in rows)
    top=sorted(stocks.items(),key=lambda x:-x[1])[:5]
    features=[]
    for sample in ([r for r in rows if r[9]>=10],[r for r in rows if r[8]<0]):
        values=[]
        for i in (15,18,36,20,22,33,10,9):
            v=[r[i] for r in sample if r[i] is not None]
            values.append([round(median(v),3) if v else None,len(v)])
        features.append([len(sample),net(sample),values])
    return dict(top=ordered[:50],net=net(rows),gross=round(win,2),features=features,
                stocks=[[k,round(v,2)] for k,v in top],
                sources=[[k,len(v),sum(r[8]>0 for r in v),net(v)] for k,v in sorted(groups.items())])


def audit_order(rows,paths):
    from timing import AUDIT,PLANS,DEST,FACTOR,MA93
    from core_run import END
    from duo import part,read
    from duo_report import summarize
    from market_sync import path,load
    keys=['S78-EntryP'+k for k in AUDIT]
    factors=["S78-EntryP"+k for k in FACTOR]
    ma=["S78-EntryP"+k for k in MA93]
    seeds=[k for k in keys if 'PRand' in k]
    base='S78-EntryDouble'
    distribution=[]
    for period in rows[base]['metrics']:
        for field in ('ret','dd'):
            original=rows[base]['metrics'][period][field]
            values=sorted(rows[k]['metrics'][period][field] for k in seeds)
            better=sum((v>original if field=='ret' else v<original) for v in values)
            distribution.append([period,field,original,values[0],values[4],median(values),values[94],values[-1],better])
    # 单独结转新增收盘日，避免改变已有归档的截止日和对照口径。
    day='2026-12-30'
    extra={}
    if paths['加仓研究/'+base][0][-1][1]==END and path('模拟','行情'+day).exists() and path('模拟','选股'+END).exists():
        meta=load('模拟','行情'+day)
        if meta['count']==48 and meta['prior']==END:
            targets=[base,'S78-EntryPSize33','S78-EntryPBreadth66','S78-EntrySeatBoth30',*keys,*factors,*ma]
            part(day,day,END,plans={'S78':{k[4:]:PLANS['S78'][k[4:]] for k in targets}},folder=DEST)
            for k,r in read(day,DEST).items():
                c,f=paths['加仓研究/'+k]
                extra[k]=dict(metrics=summarize(c+r['curve'],f+r['fills'],CASH),fills=r['fills'])
    return dict(ma=ma,factors=factors,distribution=distribution,experiments=[k for k in keys if k not in seeds],extra=extra,day=day)


def build(paths,accounts,records,rows):
    from timing import PRIORITY
    keys=['S78-EntryP'+k for k in PRIORITY]
    focus=sorted(set(keys)|{rows[k]['base'] for k in keys})
    stats={}
    tests=[]
    for k in focus:
        name='加仓研究/'+k
        half,risk,months=stability(paths[name][0])
        stats[k]=dict(half=half,risk=risk,months=months,profit=attribution(accounts[name],records))
    for k in keys:
        base=rows[k]['base']
        for j,(a,b) in enumerate(zip(stats[k]['half'],stats[base]['half'])):
            tests.append([k,str(2024+j//2)+('下' if j%2 else '上'),a[0]>b[0],a[1],b[1],a[2],b[2]])
    # 按首笔买入匹配，区分换掉的机会和仍持有的交易。资金路径会相互影响。
    def closed(k):
        return {tuple(records[i][:3]):records[i] for i in accounts['加仓研究/'+k]}
    base=closed('S78-EntryDouble')
    comparison=[]
    for k in keys:
        if rows[k]['base']!='S78-EntryDouble':continue
        alt=closed(k)
        gone=base.keys()-alt.keys()
        new=alt.keys()-base.keys()
        common=base.keys()&alt.keys()
        comparison.append([k,len(common),len(gone),round(sum(base[i][8] for i in gone),2),
                           len(new),round(sum(alt[i][8] for i in new),2),
                           round(sum(alt[i][8]-base[i][8] for i in common),2),
                           sum(base[i][9]>=10 for i in gone),sum(alt[i][9]>=10 for i in new)])
    return dict(stats=stats,tests=tests,comparison=comparison,audit=audit_order(rows,paths))
