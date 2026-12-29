"""公开研究包逐节点核验，禁止无行情的伪成交。"""
import json,gzip
from pathlib import Path
from backtest import TIMES
from zd import support
from advance_report import walk

folder=Path(__file__).resolve().parents[1]/'docs'
report=json.loads((folder/'duo.json').read_text('utf8'))
audit=report['zd']['audit']
assert len(audit['rows'])==1000
assert sum('当日触发' in x[-1] for x in audit['rows'])==761
assert abs(sum(x[11] for x in audit['rows'])+855294.69)<1
t=report['transfer']
assert t['tests']==walk(t['rows'],lambda k:'S78-迁移基线')
assert t['rows']['S78-迁移基线']['metrics']==report['core']['rows']['S78-早退基线']['metrics']
a=[(1,2,1,x,10) for x in (1,1,2,1)]
assert support(a,3) and not support(a,4) and not support(a,2)


def load(name):
    return json.loads(gzip.decompress((folder/'library'/(name+'.gz')).read_bytes()))


rows=load('catalog')
assert len(rows)==169
count=0
for y in range(2022,2027):
    bars=load(str(y))
    for key,r in rows.items():
        assert len(r['nodes'])==r['metrics']['全期']['count']
        for d,t,k,side,q,p,*_ in r['nodes']:
            if not d.startswith(str(y)):continue
            candle=bars[d+k][TIMES.index(t)]
            assert candle and candle[2]<=p<=candle[1],(key,d,t,k,p,candle)
            count+=1
print('成交图核验通过',count,'个节点，空账户',sum(not r['nodes'] for r in rows.values()))
