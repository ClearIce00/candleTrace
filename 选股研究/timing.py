"""加仓时点与仓位独立研究。两个系列仅首笔行业过滤不同。"""
from core_run import ROOT,execute,part

DEST=ROOT/'加仓研究'
FACTORS={
    **{f'Add{n}':(dict(add_bars=n//5),f'首次买入后观察{n}分钟。') for n in (15,10,20,30)},
    'First40':(dict(first_fraction=.4),'S7 首笔占单票目标40%。'),
    'First60':(dict(first_fraction=.6),'S7 首笔占单票目标60%。'),
    **{f'Cap{n}':(dict(allocation=n),f'单股目标{n}%，总预算100%，最多三股。') for n in (20,25,30)},
    'HalfAdd':(dict(half_add=True),'加仓时仅使用剩余预算的一半。'),
    'Volume':(dict(add_volume=True),'确认柱成交量高于前两柱均量。'),
    'Relative':(dict(add_relative=True),'确认柱涨幅高于非负行业涨幅。'),
    'Double':(dict(transfer='双柱'),'趋势与首三柱退出需要相邻前柱也失守参考线。'),
    'Repair':(dict(repair=5),'S7 止损后五个交易日仍允许原信号，另在市场允许日放量突破修复时重买一次。'),
    'Fade':(dict(fade=True),'收盘柱峰值浮盈至少5%后，连续三柱收价走低且低于均价、弱于行业时退出。'),
    'CloseFade':(dict(close_fade=True),'收盘柱峰值浮盈至少5%后，尾盘跌破昨五日线及均价则退出。'),
}
PLANS={'S78':{p+k:dict(fragile=True,add15=True,edge_entry=bool(p),**cfg)
              for p in ('','Entry') for k,(cfg,_) in FACTORS.items()}}
for n in (20,25,30):
    for mode,extra,title in [
        ('Cap',{},'固定目标'),
        ('Breadth',dict(breadth_cap=True),'上日两项市场广度均达60%用目标，否则降至15%'),
        ('Reduce',dict(reduce=True),'上日净值较峰值回撤达5%后目标减半')]:
        name=f'Double{mode}{n}'
        cfg=dict(transfer='双柱',allocation=n,**extra)
        FACTORS[name]=(cfg,f'双柱确认退出，单股{n}%，{title}。')
        PLANS['S78']['Entry'+name]=dict(fragile=True,add15=True,edge_entry=True,**cfg)
LIVE={'S78-'+k:('S78',dict(v)) for k,v in PLANS['S78'].items() if k in ('Add15','EntryAdd15')}


def note(k):
    name=k[4:].removeprefix('Entry')
    cfg,title=FACTORS[name]
    return ('首次信号涨幅超过行业。' if 'Entry' in k else '')+title+(
        'S7 首买起连续有量，观察满%d分钟后高于成本和分时均价，则下一柱尝试盈利加仓一次。'%(cfg.get('add_bars',3)*5))


def compare(paths,dates):
    from math import prod
    from duo_report import CASH,metrics
    from advance_report import walk
    group='加仓研究/'
    rows={}
    for key in PLANS['S78']:
        k='S78-'+key
        base='S78-'+('Entry' if key.startswith('Entry') else '')+'Add15'
        if key.startswith('EntryDouble') and key!='EntryDouble':
            base='S78-EntryDouble' if 'Cap' in key else 'S78-EntryDoubleCap'+key[-2:]
        c,f=paths[group+k]
        if k==base and (c,f)!=paths['入场交叉/'+k]:
            raise ValueError('基准逐日或成交不一致 '+k)
        if [r[1] for r in c]!=dates or any(r[4]>3 or r[3]<0 for r in c):
            raise ValueError('日期或仓位异常 '+k)
        m=metrics(c,f)
        returns=sorted((r[2]/(c[i-1][2] if i else CASH) for i,r in enumerate(c)),reverse=True)
        rows[k]=dict(metrics=m,base=base,adds=sum(t[9]=='趋势加仓' for t in f),
                     repair=sum(t[9]=='趋势修复重买' for t in f),
                     fade=sum(t[9] in ('盈利趋势衰减','尾盘盈利衰减') for t in f),
                     stress=round(100*(prod(returns[5:])-1),3),
                     drag=round(m['全期']['ret']-100*m['全期']['cost']/CASH,3))
    return dict(rows=rows,tests=walk(rows,lambda k:rows[k]['base']))


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


def report(end):
    from life_report import build
    build(end)


if __name__=='__main__':
    execute('timing.py',report,run)
