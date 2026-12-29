"""交叉试验时序与发布包一致性检查，不访问模拟账户。"""
from pathlib import Path
import gzip,json,sys
from backtest import TIMES,simulate
from cap_run import Rows
from edge import PLANS
from edge_report import labels,control
from advance_report import walk


def replay(name,weak=False,missing=False):
    k='000001'
    a,b='2025-01-02','2025-01-03'
    def bar(o,c,p=10,v=1000):
        return [o,max(o,c)+.03,min(o,c)-.03,c,v,v*(o+c)/2,p,11,9,10.3,10,0]
    first=[bar(10,10.05),bar(10.05,10.08),bar(10.08,10.09,v=0 if missing else 1000),
           bar(10.09,10 if weak else 10.2)]+[bar(10.2,10.2)]*44
    second=[bar(10,10.1,10.2),bar(10.1,10.4,10.2)]+[bar(10.4,10.4,10.2)]*46
    fills=Rows()
    simulate('S78',[('2024-12-31',[('S7',1,k,'')],''),(a,[],''),(b,[],'')],[],fills,Rows(),
             markets={a:{k:first},b:{k:second}},config=dict(PLANS['S78'][name],audit=True,three_only=True))
    return [(x[1],x[2],x[9]) for x in fills]


assert replay('Add15')[1]==('2025-01-02',TIMES[4],'趋势加仓')
assert len(replay('Add15',weak=True))==len(replay('Add15',missing=True))==1
assert replay('Confirm')[1]==('2025-01-03',TIMES[2],'趋势加仓')
assert len(replay('Confirm',weak=True))==1
assert replay('Open')[1]==('2025-01-03',TIMES[1],'次日低于成本')
print('确认时序、缺柱、次日退出通过')
if '--unit' in sys.argv:sys.exit()

def load(name):
    path=Path(__file__).resolve().parents[1]/'docs/library'/(name+'.gz')
    return json.loads(gzip.decompress(path.read_bytes()))

life=load('life')
catalog=load('catalog')
report=life['edge']
rows=report['rows']
assert len(rows)==18 and len(report['tests'])==57
assert {g:r['n'] for g,r in report['summary'].items()}=={
    '趋势破坏':191,'浮盈至少5%转亏':53,'10日内涨≥10%':74,'其余交易':64}
assert len(report['detail'])==230
for name in ('S78-Dynamic','S78-EntryDynamic'):
    assert sum(r[2] for r in report['tiers'] if r[0]==name)==1209
for i,(tags,hit,low,peak) in report['detail'].items():
    r=life['records'][int(i)]
    assert tags==labels(r)
    if '10日内涨≥10%' in tags:assert 1<=hit<=10 and low<=0
for k,r in rows.items():
    key='入场交叉/'+k
    assert catalog[key]['metrics']==r['metrics']
    assert r['metrics']['全期']['ret']>=r['stress'][0]>=r['stress'][1]>=r['stress'][2]
    for g,v in r['pairs'].items():
        assert v[1]<=v[0]<=report['summary'][g]['n']
    if k.endswith('Add15'):
        last={}
        adds=0
        for d,t,code,side,q,p,_,why,*_ in catalog[key]['nodes']:
            if why.startswith('首次确认'):last[code]=(d,TIMES.index(t))
            if why.endswith('次柱盈利加仓'):
                adds+=1
                assert last[code]==(d,TIMES.index(t)-3)
        assert adds==r['adds']>0
for k,y,w,s,c in report['tests']:
    assert [k,y,w,s] in walk({n:rows[n] for n in (k,c)},lambda _:c)
    assert c==control(k) or (k.endswith('Dynamic') and c==k[:-7]+'Budget')
print('三组审计、18个账户与57个验证窗口通过')
