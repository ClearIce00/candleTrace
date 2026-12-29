"""检查分红、加减仓、退出柱隔离、归因与历史样本外结果。"""
import gzip,json,sys
from pathlib import Path
from life_report import diagnose,pairs,BASE
from advance_report import walk
from backtest import TIMES

days=['2026-01-05','2026-01-06','2026-01-07']
a,b,c=days
divs={a:{},b:{'000001':(1,2)},c:{}}
def fill(d,i,side,q,p):
    return ['S78',d,TIMES[i],'000001',side,'S7',q,p,5,'测试']

trades=[fill(a,0,'买',100,10),fill(b,0,'买',100,5),fill(c,0,'卖',100,6),fill(c,1,'卖',200,7)]
legs,=pairs([[None,d] for d in days],trades,divs)
bars={d+'000001':[[p,p,p,p,100,p*100] for _ in TIMES] for d,p in zip(days,[10,5,6])}
bars[c+'000001'][1]=[7,999,1,7,100,700]
r=diagnose(legs,days,{d:i for i,d in enumerate(days)},divs,bars,{})
assert r[8]==580 and r[9]==round(58000/1510,3) and r[10]<40
assert r[27:33]==[None]*6 and r[13]==100
if '--unit' in sys.argv:
    print('生命周期现金流与观察窗通过')
    sys.exit()

folder=Path(__file__).resolve().parents[1]/'docs'
def load(name):
    return json.loads(gzip.decompress((folder/'library'/(name+'.gz')).read_bytes()))

x=load('life')
accounts=x['accounts']
records=x['records']
catalog=load('catalog')
zd=json.loads((folder/'duo.json').read_text('utf8'))['zd']['rows']
catalog.update({'ZD/'+k:v for k,v in zd.items() if 'nodes' in v})
assert accounts.keys()==catalog.keys()
assert len(x['tests'])==21 and x['tests']==walk(x['trials'],lambda k:BASE)
assert x['trials'][BASE]['metrics']==catalog['核心/S78-早退基线']['metrics']
for k,v in x['trials'].items():
    assert v['metrics']==catalog['生命周期/'+k]['metrics']
base=catalog['生命周期/'+BASE]['nodes']
for k in x['trials']:
    nodes=catalog['生命周期/'+k]['nodes']
    if k!=BASE:assert nodes!=base
for k,why in [('Protect','阶段保护'),('Partial','分批止盈'),('Runner','续持结束')]:
    assert any(n[7]==why for n in catalog['生命周期/S78-'+k]['nodes'])
for k,ids in accounts.items():
    nodes={(d,t,code,s,p) for d,t,code,s,q,p,*_ in catalog[k]['nodes']}
    for idx in ids:
        r=records[idx]
        assert len(r)==38 and r[1]<r[3] and r[11]<=r[9]<=r[10]
        assert (r[1],r[2],r[0],'买',r[34]) in nodes
        assert (r[3],r[4],r[0],'卖',r[35]) in nodes
assert abs(sum(records[i][8] for i in accounts['ZD/ZD-统一'])+855294.69)<1
print('生命周期核验通过',len(accounts),'个账户',sum(map(len,accounts.values())),'笔完整交易')
