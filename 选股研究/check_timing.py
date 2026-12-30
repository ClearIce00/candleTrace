"""加仓时序、模拟账户分离和全年历史归档核验。"""
from pathlib import Path
import json,gzip,sys
from timing import PLANS,LIVE,OBSERVE,RECOVERY_LIVE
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
if '--unit' in sys.argv:sys.exit()

def read(key):
    return json.loads(gzip.decompress((Path(__file__).resolve().parents[1]/'docs/library'/(key+'.gz')).read_bytes()))

catalog=read('catalog')
x=read('life')['timing']
rows=x['rows']
assert len(rows)==70 and len(x['tests'])==204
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
        else:times[c]=d,TIMES.index(t)
for key,field in [('Repair','repair'),('Fade','fade'),('CloseFade','fade')]:
    assert rows['S78-'+key][field]>0
print('70个账户、204个滚动验证与全部加仓节点通过')
