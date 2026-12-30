"""加仓时序、模拟账户分离和全年历史归档核验。"""
from pathlib import Path
import json,gzip,sys
from timing import PLANS,LIVE,OBSERVE,RECOVERY_LIVE,BOTH_LIVE
from backtest import TIMES,simulate
from cap_run import Rows
from core_live import start,advance,ACCOUNTS
from advance_report import walk

code='000001'
def bar(i):
    c=10.05+i*.02
    return [c-.02,c+.03,c-.03,c,1000,1000*(c-.01),10,11,9,10,10,0]

item=dict(daily=['甲',[['S7',1,code,'回踩']],'平稳'],breadth=[.6,.6])
seq=[bar(min(i,8)) for i in range(48)]
for n in (2,3,4,6):
    fills=Rows()
    simulate('S78',[item['daily'],('乙',[],'')],[],fills,Rows(),markets={'乙':{code:seq}},
             config=PLANS['S78']['Add'+str(5*n)])
    assert [f[2] for f in fills]==[TIMES[1],TIMES[1+n]]

# 只看前两个已收盘交易日，边界包含60%，缺少数据按低预算。
def size(values):
    fills=Rows()
    cfg=dict(PLANS['S78']['EntryDoubleBreadth30'],breadth_cap={'甲':values})
    simulate('S78',[item['daily'],('乙',[],'')],[],fills,Rows(),markets={'乙':{code:seq}},config=cfg)
    return sum(f[6] for f in fills)
assert size([.6,.6])>size([.59,.7])==size([])>0

from check_core import bars
for rule,expected in [('five','0940'),('all','0950'),('hold','0940'),('lead','0940')]:
    for price in (9.2,9.9,10.1):
        fills=Rows()
        simulate('S78',[item['daily'],('乙',[],''),('丙',[],'')],[],fills,Rows(),
                 config=dict(fragile=True,low_rule=rule),markets=bars(price))
        assert fills[-1][2]==(expected if price==9.9 else '0935'),(rule,price,fills)

def observe(breadth):
    seed=dict(item,breadth=breadth)
    prev=start(seed,OBSERVE)
    args=(prev,seed,dict(d='乙',prior='甲',count=5,actions={}),{code:seq[:5]},OBSERVE)
    result=advance(*args)
    assert result==advance(*args) and len(result['rows'])==4
    assert all(not r['ledger'] for r in prev['rows'].values())
    return [r['ledger']['held'][code]['qty'] for r in result['rows'].values()]
wide=observe([.6,.6])
thin=observe([.59,.6])
assert wide[:3]==thin[:3] and wide[1]==wide[3]>thin[3]
# 同柱四股竞争，前三席成交，第四只只记一次；当日锁仓不能换出。
picks=[['S7',i,str(i),'回踩'] for i in range(4)]
tape={p[2]:seq for p in picks}
for mode,cap in [('Swap',3),('Reserve',2),('Queue',3),('Open5',3)]:
    cfg=dict(PLANS['S78']['EntrySeat'+mode],three_only=True,ledger={},misses=[])
    fills=Rows()
    simulate('S78',[('甲',picks,''),('乙',[],'')],[],fills,Rows(),markets={'乙':tape},config=cfg)
    assert len(cfg['ledger']['held'])==cap and all(f[4]=='买' for f in fills)
    assert fills[0][2]==('0945' if mode=='Open5' else '0940')
    if cap==3:assert len(cfg['misses'])==1 and cfg['misses'][0][1]=='3'

# 四股同时触发，信号柱放量者优先，同分按原顺序；成交柱后放量不能改变排名。
from copy import deepcopy
def ranked(index):
    book=deepcopy(tape)
    book['3']=deepcopy(book['3'])
    for j in (4,5):book['3'][index][j]*=2
    fills=Rows()
    simulate('S78',[('甲',picks,''),('乙',[],'')],[],fills,Rows(),markets={'乙':book},
             config=dict(PLANS['S78']['EntryPFlow'],three_only=True))
    return [f[3] for f in fills[:3]]
assert ranked(0)==['3','0','1'] and ranked(1)==['0','1','2']
single=start(item,BOTH_LIVE)
for run,wide_days,expected in [(0,False,15),(2,False,24),(0,True,24),(2,True,30)]:
    seed=dict(item,breadth=[.61,.61] if wide_days else [.55,.55])
    account=deepcopy(single)
    args=(account,seed,dict(d='乙',prior='甲',count=5,actions={}),{code:seq[:5]},BOTH_LIVE)
    first=advance(*args)
    assert first==advance(*args)
    # 用空仓检查点模拟回撤，确保恢复使用上日状态。
    blank=start(dict(item,daily=['前',[],'']),BOTH_LIVE)
    prior=advance(blank,dict(item,daily=['前',[],'']),dict(d='甲',prior='前',count=48,actions={}),{},BOTH_LIVE)
    r=next(iter(prior['rows'].values()))
    r['ledger'].update(highwater=1100000,updays=run)
    test=advance(prior,*args[1:])
    qty=next(iter(test['rows'].values()))['ledger']['held'][code]['qty']
    assert abs(qty*seq[4][0]/10000-expected)<.2,(qty,expected)
prev=start(item,RECOVERY_LIVE)
args=(prev,item,dict(d='乙',prior='甲',count=5,actions={}),{code:seq[:5]},RECOVERY_LIVE)
restored=advance(*args)
assert len(restored['rows'])==2 and restored==advance(*args)
assert all(len(r['nodes'])==2 and not prev['rows'][k]['ledger'] for k,r in restored['rows'].items())
initial=start(item,LIVE)
assert len(ACCOUNTS)==7 and len(initial['rows'])==2

def sample(count):
    return advance(initial,item,dict(d='乙',prior='甲',count=count,actions={}),{code:seq[:count]},LIVE)

early=sample(4)
result=sample(5)
assert result==sample(5)
for k,r in result['rows'].items():
    assert len(early['rows'][k]['nodes'])==1 and len(r['nodes'])==2
    assert r['nodes'][-1][1]==TIMES[4] and r['ledger']['held'][code]['added']
    assert not initial['rows'][k]['ledger']
assert result['rows']['S78-Add15']['ledger'] is not result['rows']['S78-EntryAdd15']['ledger']
print('四个加仓时刻、两个独立账户和重复回放通过')
from backtest import shuffle_competing
from timing import SIZE_LIVE
orders={k:('卖' if k=='卖' else '买',k) for k in '甲加乙卖丙'}
def shuffled(seed):
    data=orders.copy()
    shuffle_competing(data,{'卖','加'},seed,'甲',3)
    assert data==orders and list(data)[1::2]==['加','卖']
    return tuple(data)
assert len({shuffled(i) for i in range(100)})==6
assert shuffled(1)==shuffled(1)
small={k:orders[k] for k in '甲乙丙'}
shuffle_competing(small,{},1,'甲',3)
assert list(small)==list('甲乙丙')
state=start(item,SIZE_LIVE)
args=(state,item,dict(d='乙',prior='甲',count=5,actions={}),{code:seq[:5]},SIZE_LIVE)
assert advance(*args)==advance(*args) and len(advance(*args)['rows']['S78-EntryPSize33']['nodes'])==2
from timing import WIDE_LIVE
from duo import rerank
candidates=[('S7',1,'乙',''),('S8',1,'外',''),('S7',2,'甲','')]
factors={'甲':(-1,2,-8),'乙':(-1,1,-4)}
assert rerank('甲',candidates,factors,'01')==candidates
assert [r[2] for r in rerank('甲',candidates,factors,'2')]==['甲','外','乙']
assert rerank('甲',candidates,factors,'tie')==candidates
assert WIDE_LIVE['S78-EntryPSizeWide'][1]['wide_line']==.66
assert SIZE_LIVE['S78-EntryPSize33'][1].get('wide_line',.6)==.6
if '--unit' in sys.argv:sys.exit()

def read(key):
    return json.loads(gzip.decompress((Path(__file__).resolve().parents[1]/'docs/library'/(key+'.gz')).read_bytes()))

catalog=read('catalog')
life=read('life')
x=life['timing']
study=x['priority']
assert len(study['tests'])==900 and len(study['comparison'])==115
audit=study['audit']
assert len(audit['experiments'])==7 and len(audit['distribution'])==14
assert not audit['extra'] or len(audit['extra'])==134
assert len(audit['factors'])==11 and len(audit['ma'])==12
assert len(audit['paired93'])==12 and len(audit['cohort'])==len(life['accounts']['加仓研究/S78-EntryPSize33'])
assert all(g is not None for i,g,*_ in audit['cohort'] if life['records'][i][5]=='S7')
assert audit['groups93'][1][1]==37 and audit['groups93'][3][1]==13
assert not audit['daily93'] or [r[0] for r in audit['daily93']]==list(range(2018,2027))
assert not audit['minute93'] or len(audit['minute93'])==8
assert len(audit['winners'])==37
assert [v[0] for v in audit['winners']]==[i for i in life['accounts']['加仓研究/S78-EntryPSize33'] if life['records'][i][9]>=10]
for i,extra,a,b,c,pull,missing in audit['winners']:
    assert pull<=0 and missing>=0 and (not c or b and b<=c) and (not b or a and a<=b)
    assert life['records'][i][7]>2 or extra==0
for period,field,base,lo,p5,mid,p95,hi,n in audit['distribution']:
    assert lo<=p5<=mid<=p95<=hi and 0<=n<=100
for k,n,g,a,h,b,c,l,w in study['comparison']:
    diff=study['stats'][k]['profit']['net']-study['stats']['S78-EntryDouble']['profit']['net']
    assert abs(diff-(b-a+c))<.02
for name,data in study['stats'].items():
    ids=life['accounts']['加仓研究/'+name]
    p=data['profit']
    assert len(data['half'])==6 and 0<=data['risk']<=100
    assert p['top']==sorted(ids,key=lambda i:life['records'][i][8],reverse=True)[:50]
    assert p['net']==round(sum(life['records'][i][8] for i in ids),2)
rows=x['rows']
assert len(rows)==220 and len(x['tests'])==654
for group in x['seats']['groups'].values():
    a=group['rows']
    assert group['signals']>=len(a)==len({(r[0],r[1]) for r in a})
    assert all(len(r[4])==3 and r[7]>0 for r in a)
assert rows['S78-EntrySeatOpen15']['base']=='S78-EntryDouble'
assert rows['S78-EntrySeatBoth30']['base']=='S78-EntryNextRebound30'
assert rows['S78-EntrySeatEither25']['base']=='S78-EntryNextRebound25'
assert x['tests']==walk(rows,lambda k:rows[k]['base'])
for k,r in rows.items():
    item=catalog['加仓研究/'+k]
    assert item['metrics']==r['metrics']
    if k in LIVE:assert item['metrics']==catalog['入场交叉/'+k]['metrics']
    times={}
    n=PLANS['S78'][k[4:]].get('add_bars',3)
    for d,t,c,side,q,p,_,why,*_ in item['nodes']:
        if side!='买':continue
        if '分钟确认' in why:
            assert times[c]==(d,TIMES.index(t)-n)
        elif why=='二次确认加仓':
            first,idx=times[c]
            if k.endswith('Retry93'):assert d==first and TIMES.index(t)==idx+6
            elif k.endswith('PM93'):assert d==first and TIMES.index(t)==25
            else:assert k.endswith('Break93') and d>first
        else:times[c]=d,TIMES.index(t)
for key,field in [('Repair','repair'),('Fade','fade'),('CloseFade','fade')]:
    assert rows['S78-'+key][field]>0
print('220个账户、654个滚动验证与全部加仓节点通过')
