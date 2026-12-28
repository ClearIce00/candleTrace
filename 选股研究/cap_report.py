"""从独立的分段成交和权益曲线汇总配对实验。"""
import csv
import json
from statistics import mean
from backtest import CASH
from cap_run import DEST,ROOT,read,jobs
from windows_run import FIRST,LAST,windows

TAGS=[b for _,b in windows(FIRST,LAST)]+['2026-12-25']
EXTRA_DAY='2026-12-28'


def measure(curve,fills,initial):
    peak=initial
    dd=0
    for r in curve:
        peak=max(peak,r[2])
        dd=max(dd,1-r[2]/peak)
    fee=sum(r[8] for r in fills)
    slip=sum(r[10] for r in fills)
    nav=mean(r[2] for r in curve)
    return dict(ret=100*(curve[-1][2]/initial-1),dd=100*dd,
                use=100*mean(1-r[3]/r[2] for r in curve),count=len(fills),
                cost=fee+slip,fees=fee,slip=slip,peak=max(r[4] for r in curve),
                turn=sum(r[6]*r[7] for r in fills)/nav,empty=sum(not r[4] for r in curve),
                drag=100*(fee+slip)/nav)


def verify_limit(curve,fills):
    # 盘中按成交顺序重建数量上界，分批卖出保守地视作未释放名额。
    from collections import defaultdict
    daily=defaultdict(list)
    for f in fills:
        daily[f[1]].append(f)
    n=0
    for r in curve:
        for trade in daily[r[1]]:
            if trade[4]=='买' and trade[9]!='趋势加仓':n+=1
            if trade[4]=='卖' and trade[9]!='分批止盈':n-=1
            if not 0<=n<=3:raise ValueError('盘中数量越界 '+r[1])
        if n<r[4]:raise ValueError('成交与持仓不一致 '+r[1])
        n=r[4]


def reference():
    out={}
    for name in ('latest2026','final2026'):
        f=ROOT/name/'汇总.json'
        if f.exists():
            for k,_,_,n,r,dd,h in json.loads(f.read_text('utf8'))['rows']:
                out[k]=[n,r,dd,h]
    return out


def build(extension=False):
    tags=TAGS+([EXTRA_DAY] if extension else [])
    expected=reference()
    matched=set()
    keys={s+'-'+v:t for s,v,t in jobs()}
    if len(keys)!=79:raise ValueError('账户不完整')
    periods={'全期':{},'截至12月25日':{},**{str(y):{} for y in range(2022,2027)}}
    calendar=None
    for k in keys:
        periods['全期'][k]=[]
    # 按分区累加各账户曲线与成交；只有 2026 年需要合并多个分区。
    all_rows={k:[([],[]),([],[])] for k in keys}
    for tag in tags:
        part=read(tag)
        if set(keys)!=set(part):raise ValueError('分区账户不匹配 '+tag)
        for k,item in part.items():
            for i,arm in enumerate(item['arms']):
                if tag=='2026-12-25' and i==0 and k in expected:
                    if arm['stats'][1:]!=expected[k]:raise ValueError(f'{k} 旧档案不一致 {expected[k]} {arm["stats"]}')
                    matched.add(k)
                c,f=all_rows[k][i]
                c.extend(arm['curve'])
                f.extend(arm['fills'])
                if len(f)!=arm['stats'][1]:raise ValueError('成交计数不连续 '+k)
        del part
    for k,pairs in all_rows.items():
        for i,(curve,fills) in enumerate(pairs):
            days=[x[1] for x in curve]
            if calendar is None:calendar=days
            if days!=calendar or days!=sorted(set(days)) or days[-1]!=tags[-1]:
                raise ValueError('交易日期断裂 '+k)
            if i:verify_limit(curve,fills)
            periods['全期'][k].append(measure(curve,fills,CASH))
            periods['截至12月25日'].setdefault(k,[]).append(measure(
                [r for r in curve if r[1]<=TAGS[-1]],[r for r in fills if r[1]<=TAGS[-1]],CASH))
            initial=CASH
            for year in range(2022,2027):
                y=str(year)
                c=[r for r in curve if r[1].startswith(y)]
                f=[r for r in fills if r[1].startswith(y)]
                periods[y].setdefault(k,[]).append(measure(c,f,initial))
                initial=c[-1][2]
    if len(calendar)!=1207+int(extension) or calendar[0]!='2022-01-04':
        raise ValueError('真实交易日覆盖不完整')
    result=dict(start=calendar[0],end=calendar[-1],days=len(calendar),matched=len(matched),
                titles=keys,periods=periods)
    fields=['ret','dd','use','count','cost','fees','slip','peak','turn','empty','drag']
    headers='收益率% 最大回撤% 利用率% 成交笔数 总成本元 费用元 滑点元 最多持仓 双边换手倍 空仓天数 成本占日均净值%'.split()
    with (DEST/'三股对照.csv').open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file)
        w.writerow(['期间','账户','策略条件']+[p+h for h in headers for p in ['原','限','差']])
        for period,group in periods.items():
            for key,(a,b) in group.items():
                w.writerow([period,key,keys[key]]+[round(v,5) for f in fields for v in (a[f],b[f],b[f]-a[f])])
    temp=DEST/'报告.tmp'
    temp.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
    temp.replace(DEST/'报告.json')
    print('对照完成',len(keys),len(calendar),'旧档案一致',len(matched))
    return result

def append_sample():
    """只读封存的 12 月 28 日采样柱，不读取实时资金和持仓。"""
    from cap_run import HERE,pair,store,EXTRA
    from versions import configs
    from exit_trials import trials
    d=EXTRA_DAY
    if not (HERE/'全市场'/'模拟'/('行情'+d+'.json.gz')).exists():
        print('无本机增量采样，报告截至 12 月 25 日')
        return False
    from live_feed import Tape
    from market_sync import load
    from paper import opening_gate
    meta=load('模拟','行情'+d)
    if meta['count']!=48 or meta['prior']!=TAGS[-1]:raise ValueError('增量行情不连续')
    tape=Tape(meta)
    pulse={(d,i):opening_gate(b,len(meta['refs'])) for i,b in enumerate(tape.bars)}
    if any(n[2]==0 for n in pulse.values()):raise ValueError('增量行情存在整柱缺报')
    cash={(d,k):v for k,v in meta['actions'].items()}
    old=read(TAGS[-1])
    result={}
    for key,item in old.items():
        v=key.split('-')[1]
        cfg=dict(EXTRA[v][3] if v in EXTRA else configs.get(v,{}))
        if v=='pulse':cfg['pulse']=pulse
        if cfg.get('bear'):cfg['medians']={TAGS[-1]:item['median']}
        seq=[item['next'],[d,[],'收盘']]
        arms=pair(key,seq,{d:tape},cash,cfg,item['arms'])
        result[key]=dict(title=item['title'],arms=arms)
    store(d,result)
    return True


if __name__=='__main__':
    build(append_sample())
