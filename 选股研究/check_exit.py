"""检查尾盘时点隔离、滚动记录和归因守恒。"""
import json
from pathlib import Path
from night_trade import account,advance,ordered
from night_flow import published

root=Path(__file__).resolve().parent.parent/'docs'
data=json.loads((root/'night_exit.json').read_text('utf8'))
ref=json.loads((root/'night.json').read_text('utf8'))
assert data['早十定时']['events']==ref['models']['早十']['events']
for key,m in data.items():
    assert len(m['trades'])==m['total']['sells']
    assert abs(sum(m['parts'][:3])-m['parts'][3])<.03
    for t in m['trades']:
        assert t['entry']<t['end']
        assert t['time']==('1445' if key.startswith('尾盘') else '0945')
    if key.endswith('滚动'):
        assert '竞价代理' not in m['folds'].values()
        assert min(m['annual'])=='2024'
assert not published('2026-12-25','002212',10)
assert published('2026-12-25','002212',8.47)['ratio']==26.91
assert not ordered([dict(main=10),dict(main=None)],'主力验证')
p=dict(rows=[dict(k='000001')])
bars=[[10,10,10,10,100000,1000000] for _ in range(43)]
bars.append([10,10.25,10,10.2,100000,1010000])
def day(n):
    return dict(day='2026-12-29',bars={'000001':[[10,11,9],bars]},count=n)
s=account()
advance(s,p,day(44),'早十',tail=True)
assert not s['book']
bars.append([10.2,10.3,10.1,10.2,100000,1020000])
advance(s,p,day(45),'早十',tail=True)
assert s['events'][0][1]=='1445'
print('十个退出实验、早十逐笔对齐、归因守恒、资金缺报和尾盘时点测试通过')
