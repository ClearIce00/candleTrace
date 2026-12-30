"""晚选归档及次日表现口径的隔离测试。"""
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import night

d='2026-12-30'
e='2026-12-31'
sample=dict(day=d,rows=[dict(k='甲',route='ZD',score=70),dict(k='乙',route='短线',score=20)])
data={'交易日':[d],'行情'+d:{'count':47},'收盘'+e:{'甲':['甲',e,'150000',9,10,10,10.5,9,100]}}
with TemporaryDirectory() as folder, patch('market_sync.BASE',Path(folder)), patch.object(night,'get',data.get), patch.object(night,'build',return_value=sample) as build, patch('night_flow.schedule'):
    night.write('模拟','收盘'+d,{})
    night.sync()
    assert not night.reports()
    data['行情'+d]['count']=48
    night.sync()
    night.sync()
    build.assert_called_once_with(d)
    data['交易日'].append(e)
    data['行情'+e]={'count':48}
    night.write('模拟','收盘'+e,{})
    build.return_value=dict(day=e,rows=[])
    night.sync()
    night.sync()
    current,prior=night.reports()
    assert 'result' not in current and prior['rows']==sample['rows']
    assert prior['result']['rows']==[dict(k='甲',route='ZD',peak=5,close=-10,hit=True)]
    assert build.call_count==2
print('晚选测试通过')

from night_trade import account,advance
from copy import deepcopy
report=dict(rows=[dict(k='000001',kind='承接',score=60,c=10,h=10,line=9)])
seq=[[10,10.1,9.9,10,1000000,10000000],[10,10.1,10,10.1,1000000,10050000],
     [10.1,10.3,10,10.2,1000000,10100000]]+[[10.2,10.4,10,10.3,1000000,10250000]]*45
day=dict(day=d,wide=.6,bars={'000001':[[10,11,9],seq]},count=3)
s=account()
advance(s,report,day)
assert not s['book'] and '确认' in s['watch']['000001']
day['count']=4
advance(s,report,day)
assert len(s['book'])==1 and len(s['events'])==1
day['count']=48
advance(s,report,day)
full=account()
advance(full,report,day)
assert full==s
advance(s,report,day)
assert full==s
blocked=deepcopy(day)
blocked['day']=e
blocked['bars']['000001'][1]=[[9,9,9,9,1000000,9000000]]*48
advance(s,dict(rows=[]),blocked)
assert s['book'] and not s['events']
advance(s,dict(rows=[]),dict(day,day='2027-01-04'))
assert not s['book'] and s['events'][0][3]=='卖'
for wide in (None,.55):
    s=account()
    advance(s,report,dict(day,wide=wide))
    assert not s['book']
print('逐柱一致性、重复执行、当日锁定、跌停顺延和广度测试通过')

# 在临时存储重放一个交易日，确认不会碰到现有模拟账户。
import night_trade as nt
from live_feed import TIMES
with TemporaryDirectory() as folder, patch('market_sync.BASE',Path(folder)):
    night.write(night.BOOK,d,dict(report,day=d))
    night.write('模拟','交易日',[d,e])
    night.write('模拟','行情'+d,dict(d=d,prior='2026-12-29',count=48))
    night.write('模拟','行情'+e,dict(d=e,prior=d,count=4,refs={'000001':[10,11,9,9,8]},actions={}))
    for t,b in zip(TIMES[:4],seq):
        night.write('模拟柱',e+'-'+t,{'000001':b+[10,11,9,1]})
    night.write('晚选因子',d,dict(report,day=d))
    nt.monitor()
    nt.monitor()
    stored=night.load(nt.ACCOUNT,'当前')
    assert len(stored['events'])==1 and stored['source']==d
    assert night.reports()[0]['paper']==stored
print('独立账户跨日归档与重复启动通过')

from night_flow import study
bars=[[d,1000,1100,980,1050,1000,100]]*6
minute=[[d+' 0935',1000,1001,999,1000,1000,100]]*3+[[d+' 0950',1000,1100,980,1100,2100,200]]
x=study(bars,minute,{},d,11)
assert x['touched'] and not x['tips'] and not x['flow'] and not x['detail']
assert study(bars,minute,{},d,12)['tips']==[['0950',11]]
assert 'forecast' not in study(bars,minute,{},e)
print('分时降级、回看信号、触板排除和跨日保护通过')

for mode,n in [('早五',1),('早十',2),('早十五',3)]:
    part=[[10,10.2,10,10.1,1000000,10050000],[10.1,10.3,10,10.2,1000000,10100000],[10.2,10.4,10,10.3,1000000,10200000]]+seq[3:]
    sample=dict(day,bars={'000001':[[10,11,9],part]},wide=None)
    state=account()
    advance(state,report,dict(sample,count=n),mode)
    assert not state['events']
    advance(state,report,dict(sample,count=n+1),mode)
    assert state['events'][0][1]==TIMES[n]
print('早盘三时点无提前成交通过')
