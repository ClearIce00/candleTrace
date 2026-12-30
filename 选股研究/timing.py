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
RECOVERY={}
for n in (25,30):
    for mode,label in [('Steps','回撤达3%、5%、8%时预算依次为八成、六成、四成，回升逐档恢复'),
                       ('Rebound','回撤达5%减半，连续两个净值上涨日后恢复至八成'),
                       ('Wide','回撤达5%减半，前两日上涨占比均达60%时恢复全额')]:
        RECOVERY[mode+str(n)]=(dict(allocation=n,restore=mode,breadth_cap=mode=='Wide'),label,'EntryDoubleReduce'+str(n))
for mode,cfg,label in [
    ('Firm',dict(quality='firm'),'首买信号柱收在振幅上半区'),
    ('Near',dict(quality='near'),'首买信号收价距分时均价不超过1%'),
    ('Quiet',dict(quality='quiet'),'首买信号柱量不超过前两根有效相邻柱均量的两倍'),
    ('Sector',dict(theme=0),'首买行业涨幅非负'),
    ('Probe',dict(first_fraction=.35),'S7 首次试仓占目标35%'),
    ('Weak',dict(weak15=True),'S7 买入后三根有量柱收盘低于成本和均价则挂卖'),
    ('Wait5',dict(low_rule='five'),'低开等待5分钟'),
    ('Wait15',dict(low_rule='all'),'低开等待15分钟'),
    ('Hold',dict(low_rule='hold'),'低开等5分钟，站上开盘价和均价才继续等，最多15分钟'),
    ('Lead',dict(low_rule='lead'),'低开等5分钟，强于行业才继续等，最多15分钟')]:
    RECOVERY[mode]=(cfg,label,'EntryDouble')
for name,(cfg,label,base) in RECOVERY.items():
    key='EntryNext'+name
    desc='双柱退出。'+(f'单股目标{cfg["allocation"]}%。' if 'allocation' in cfg else '')+label+'。'
    if 'low_rule' in cfg:desc+='仅 S7 首日趋势破坏或首三柱失败的次日，柱开亏损达7%立即放行。'
    FACTORS[key[5:]]=(cfg,desc)
    PLANS['S78'][key]=dict(PLANS['S78']['EntryDouble'],**cfg)
SEATS={
    'Queue':(dict(queue_exit=True),'已有非当日锁定的待卖单时允许满仓排队，下一柱先卖后买。'),
    'Rank':(dict(relative_rank=True),'同柱按相对行业涨幅降序。'),
    'Reserve':(dict(reserve=True),'第三席仅接纳超行业至少两个百分点的信号。'),
    'Swap':(dict(swap=True),'满仓时超行业至少两点才尝试替换亏损且弱于行业的最弱可卖持仓。'),
    'Open5':(dict(open_filter='five'),'跳过开盘首根信号柱。'),
    'Open15':(dict(open_filter='quarter'),'跳过开盘前三根信号柱。'),
    'FadeGuard':(dict(open_filter='fade'),'早盘半小时内从日高回落超过1%不买。'),
    'Slope':(dict(open_filter='slope'),'早盘半小时要求分时均价不下降，首柱无比较不买。'),
    'Retest':(dict(open_filter='retest'),'早盘半小时仅接受缩量回踩均价收复，首柱不买。'),
}
for n in (25,30):
    for mode,title in [('Both','市场和净值均恢复才全额，单项恢复八成'),
                       ('Either','市场或净值任一恢复即全额')]:
        SEATS[mode+str(n)]=(dict(restore=mode,breadth_cap=True,allocation=n),
            f'单股目标{n}%，回撤达5%减半，'+title+'。市场看前两日上涨占比均达60%，净值看连续两日上升。')
for name,(cfg,title) in SEATS.items():
    FACTORS['Seat'+name]=(cfg,'双柱退出。'+title)
    PLANS['S78']['EntrySeat'+name]=dict(PLANS['S78']['EntryDouble'],**cfg)
for name in ('EntryDouble','EntryNextHold'):
    PLANS['S78'][name]['audit_seats']=True
LIVE={'S78-'+k:('S78',dict(v)) for k,v in PLANS['S78'].items() if k in ('Add15','EntryAdd15')}


OBSERVE={'S78-'+k:('S78',dict(PLANS['S78'][k])) for k in
         ('EntryDouble','EntryDoubleCap25','EntryDoubleCap30','EntryDoubleBreadth25')}


RECOVERY_LIVE={'S78-'+k:('S78',dict(PLANS['S78'][k])) for k in ('EntryNextRebound30','EntryNextWide30')}


BOTH_LIVE={'S78-EntrySeatBoth30':('S78',dict(PLANS['S78']['EntrySeatBoth30']))}
PRIORITY={}
for mode,title in [('Flow','当日累计成交额大'),('Pull','距日内高点回落小'),('Range','日内振幅小'),
                   ('Room','距涨停价空间大'),('Sector','行业涨幅高'),('Lead','相对行业涨幅高'),
                   ('Calm','相对行业涨幅小'),('Close','信号柱收盘位置高')]:
    PRIORITY[mode]=('EntryDouble',dict(tie=mode),f'同柱首买竞争剩余席位时，{title}者优先，同分沿用原顺序。')
for short,parent in [('Both','SeatBoth30'),('Rebound','NextRebound30'),('Wide','NextWide30'),('Cap','DoubleCap30')]:
    PRIORITY[short+'Guard']=('Entry'+parent,dict(open_filter='fade'),'开盘半小时距日高回落超过1%不买。')
for n in (8,12):
    PRIORITY['Guard'+str(n)]=('EntryPBothGuard',dict(fade_limit=n/1000),f'回落阈值改为{n/10}%。')
for field,prefix,values,label in [('restore_dd','DD',(4,6),'降仓回撤'),('wide_line','Breadth',(54,66),'恢复广度'),
                                  ('allocation','Size',(27,33),'单股目标')]:
    for n in values:
        PRIORITY[prefix+str(n)]=('EntrySeatBoth30',{field:n if field=='allocation' else n/100},f'{label}改为{n}%。')
AUDIT={
    'SizeWide':('EntryPSize33',dict(wide_line=.66),'广度恢复线提高到66%，单股33%。'),
    'WinLock':('EntryPSize33',dict(protect_win=True),'S7峰值浮盈达10%后回吐一半浮盈退出。'),
    'WinRun':('EntryPSize33',dict(run_win=True),'S7峰值浮盈达10%且高于均价与趋势线时暂缓止盈和期限退出，保留原回撤保护。'),
    'Support15':('EntryPSize33',dict(sustain=True),'加仓额外要求最近三柱收盘连续高于成本。'),
    'Support30':('EntryPSize33',dict(sustain=True,add_bars=6),'延后至30分钟且最近三柱收盘连续高于成本。'),
    'Wait30':('EntryPSize33',dict(add_bars=6),'延后至30分钟确认。'),
    'Scale':('EntryPSize33',dict(scale_profit=True),'确认时浮盈不足1%只加剩余额度的一半。'),
}
for seed in range(100):
    AUDIT[f'Rand{seed:02}']=('EntryDouble',dict(shuffle_seed=seed),f'按日期和信号柱随机重排竞争的首买，固定种子{seed}。')
FACTOR={
    'Stage92':('EntryPSize33',dict(exit92='stage'),'S7峰值浮盈达10/20/30%后分别保护成本、10%、20%。'),
    'Vol92':('EntryPSize33',dict(exit92='vol'),'S7峰值浮盈达10%后按最近14根有效五分钟柱平均真实波幅的4倍移动保护，宽度限峰值的4%到9%。'),
    'Lead92':('EntryPSize33',dict(exit92='lead'),'S7浮盈峰值达10%，行业上涨、个股领先行业至少3个百分点且高于均价和趋势线时延后止盈或期限退出。'),
    'Smooth92':('EntryPSize33',dict(smooth92=True),'净值回撤达5%后按两日最低上涨占比50%至70%线性恢复，净值连升两日再恢复四分之一。'),
}
for label,fields,title in [('Proof','0','仅证据多'),('Near','1','仅贴近20日线'),('Money','2','仅20日均额大'),
                           ('NoProof','12','去证据'),('NoNear','02','去均线距离'),('NoMoney','01','去成交额'),('Tie','tie','仅完整同分随机')]:
    FACTOR[label+'92']=('EntryDouble',dict(rank_fields=fields),'S7排序'+title+'，保留S8顺序。')
MA93={}
for key,rule,title in [('Band','near','乖离绝对值不超过2%'),('Above','above','收盘不低于20日线'),
                       ('Below','below','收盘低于20日线'),('Slope','slope','20日线五日升幅至少1%'),
                       ('Short','short','5日线高于20日线'),('Dry','dry','成交额低于20日均额')]:
    MA93[key+'93']=('EntryPSize33',dict(ma93=rule),'S7前一交易日'+title+'。')
MA93['Ten93']=('EntryPSize33',dict(rank_fields='7'),'S7按前收距离10日线的绝对偏离升序。')
for key,rule,title in [('Retry','30','首买满30分钟'),('PM','pm','早盘首买后午后首柱'),('Break','next','次日突破首买日最高价')]:
    MA93[key+'93']=('EntryPSize33',dict(retry93=rule),'S7未加仓时在'+title+'再确认，高于均价与成本，最多加仓一次。')
for key,rule,title in [('Run','run','连续三柱跑赢上涨行业且高于均价'),('High','high','收盘接近日高且领先上涨行业至少3个百分点')]:
    MA93[key+'93']=('EntryPSize33',dict(run93=rule),'S7达到止盈且'+title+'时续持，跌破均价或转弱退出，保留其他风控。')
PRIORITY.update(MA93)
PRIORITY.update(AUDIT)
PRIORITY.update(FACTOR)
for name,(parent,delta,desc) in PRIORITY.items():
    cfg=dict(PLANS['S78'][parent],**delta)
    cfg.pop('audit_seats',None)
    PLANS['S78']['EntryP'+name]=cfg
    FACTORS['P'+name]=(cfg,'以 '+parent+' 为对照，双柱退出。'+desc)


SIZE_LIVE={'S78-EntryPSize33':('S78',dict(PLANS['S78']['EntryPSize33']))}


WIDE_LIVE={'S78-EntryPSizeWide':('S78',dict(PLANS['S78']['EntryPSizeWide']))}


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
        if key.startswith('EntryNext'):
            base='S78-'+RECOVERY[key[9:]][2]
        if key.startswith('EntrySeat'):
            base='S78-EntryNextRebound'+key[-2:] if key.startswith(('EntrySeatBoth','EntrySeatEither')) else 'S78-EntryDouble'
        if key[6:] in PRIORITY and key.startswith('EntryP'):
            base='S78-'+PRIORITY[key[6:]][0]
        c,f=paths[group+k]
        if k==base and (c,f)!=paths['入场交叉/'+k]:
            raise ValueError('基准逐日或成交不一致 '+k)
        if [r[1] for r in c]!=dates or any(r[4]>3 or r[3]<0 for r in c):
            raise ValueError('日期或仓位异常 '+k)
        m=metrics(c,f)
        returns=sorted((r[2]/(c[i-1][2] if i else CASH) for i,r in enumerate(c)),reverse=True)
        rows[k]=dict(metrics=m,base=base,adds=sum(t[9] in ('趋势加仓','二次确认加仓') for t in f),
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
