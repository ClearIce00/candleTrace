"""只用截至报告日的模拟记录。按自然周、自然月和最近二十个交易日聚合。"""
from datetime import date
from statistics import mean
from collections import defaultdict
from paper_daily import geometric


def period(day):
    y,w,_=date.fromisoformat(day).isocalendar()
    return f'{y}-W{w:02}',day[:7]


def compact(report):
    rows={}
    for r in report['rows']:
        rows[r['key']]=dict(ret=r['daily'],ref=r['ref'],fees=r['fees'],
                           fills=[[f[3],*f[5:]] for f in r['fills']])
    return dict(day=report['day'],phase=report['phase'],rows=rows,
                missing=report['empty'],warnings=report['warnings'])


def sample(values):
    valid=[x for x in values if x is not None]
    return [mean(valid) if valid else None,len(valid)]


def metrics(items):
    equity=peak=1
    draw=0
    for r in items:
        equity*=1+r['ret']/100
        peak=max(peak,equity)
        draw=max(draw,100*(1-equity/peak))
    ret=100*(equity-1)
    ref=items[-1]['ref']
    avg=geometric(ret,len(items))
    trades=[f for r in items for f in r['fills']]
    timing={side:[sample(f[i] for f in trades if f[0]==side) for i in (1,2,3)]
            for side in ('买','卖')}
    return dict(n=len(items),ret=ret,dd=draw,avg=avg,fees=sum(r['fees'] for r in items),
                count=len(trades),timing=timing,up=sum(r['ret']>0 for r in items),
                base=ref[3] if ref else None,gap=avg-ref[3] if ref else None)


def diagnose(m,incomplete):
    reasons=[]
    if m['dd']>=8:reasons.append('回撤达到8%')
    if m['ret']<=-5:reasons.append('区间亏损至少5%')
    if incomplete or m['n']<20 or min(m['timing'][s][1][1] for s in ('买','卖'))<10:
        return None,reasons+['行情缺口' if incomplete else '样本不足']
    buy,sell=(m['timing'][s][1][0] for s in ('买','卖'))
    if buy<=-.5:reasons.append('买后30分钟走弱')
    if sell>=.5:reasons.append('卖后30分钟上涨')
    gap=m['gap']
    if gap is not None and gap<=-.2:reasons.append('落后历史日均至少0.2个百分点')
    def clamp(v):return max(0,min(1,v))
    score=35*clamp(.5+m['ret']/20)+30*clamp(1-m['dd']/10)
    score+=10*clamp(.5+buy/2)+10*clamp(.5-sell/2)
    if gap is not None:score+=15*clamp(.5+gap)
    score=round(score*100/(100 if gap is not None else 85),1)
    if score<40:reasons.append('低分待复核')
    return score,reasons


def aggregate(days):
    grouped=defaultdict(list)
    for d in days:
        grouped[d['phase']].append(d)
    def table(block):
        return {k:metrics([d['rows'][k] for d in block]) for k in block[-1]['rows']}
    return dict(start=days[0]['day'],end=days[-1]['day'],rows=table(days),
                phases={p:table(block) for p,block in grouped.items()})


def generate(days,reset=None):
    week,month=period(days[-1]['day'])
    recent=days[-20:]
    gap=any(d['missing'] for d in recent)
    rolling=aggregate(recent)
    for m in rolling['rows'].values():
        m['score'],m['alerts']=diagnose(m,gap)
        if reset and recent[0]['day']<=reset:
            m['score']=None
            m['alerts']=[a for a in m['alerts'] if a in ('行情缺口','样本不足','回撤达到8%','区间亏损至少5%')]
            if '样本不足' not in m['alerts']:m['alerts'].append('限仓后样本不足')
    return dict(reset=reset,week=aggregate([d for d in days if period(d['day'])[0]==week]),
                month=aggregate([d for d in days if d['day'].startswith(month)]),
                rolling=rolling,weekName=week,monthName=month,
                warnings=sorted({w for d in days for w in d['warnings']}))


def publish(day):
    from market_sync import load,write,path
    from paper_daily import dates
    if path('周期报告',day).exists():return
    eligible=[d for d in dates() if d<=day]
    selected=sorted(set(eligible[:20])|{d for d in eligible if d[:7]==day[:7] or period(d)[0]==period(day)[0]})
    data=[]
    for d in selected:
        if not path('日报摘要',d).exists():
            write('日报摘要',d,compact(load('日报',d)))
        data.append(load('日报摘要',d))
    reset=load('模拟','空仓基准') if path('模拟','空仓基准').exists() else None
    write('周期报告',day,generate(data,reset))
