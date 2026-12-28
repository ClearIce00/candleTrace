"""独立复核所有续持账户，逐笔重建股数、资金、未平仓估值与操作时序。"""
from market_run import days,idx,Market,load
from versions import holds,gtests
from collections import Counter
m=Market()
counts=Counter()
for s in ('S7','S8','G'):
    for v in [*holds,*(gtests if s=='G' else [])]:
        key=s+'-'+v
        a=load('独立实验',key)['accounts'][s]
        cash=1e6
        qty=Counter()
        locked={}
        n=0
        pos=0
        for e in a['events']:
            k=e['code']
            j=days.index(e['day'])
            bar=m.raw[j,idx[k],e['index']]
            if e['kind']=='续持':
                counts['续持']+=1
                assert e['cause'] in ('止盈','期限','盈利回撤') and e['at']==bar[3]
                assert e['at']>e['avg'] and e['at']>e['position']['price']
            if e['kind']=='权益':
                cash+=e['credit']
                qty[k]=e['position']['qty']
            if e['kind']!='成交':continue
            n+=1
            q=a['events'][e['signal']]
            assert q['kind']=='信号' and q['code']==k and (q['day'],q['index'])<(e['day'],e['index'])
            assert bar[0]==e['at'] and min(bar[4:6])>0
            if e['side']=='买':
                locked[k]=e['day']
                qty[k]+=e['qty']
                cash-=e['price']*e['qty']
            else:
                assert locked[k]<e['day'] and qty[k]>=e['qty']
                qty[k]-=e['qty']
                cash+=e['price']*e['qty']
                if qty[k]:
                    assert e['cause']=='分批止盈' and v in ('half','scaleout')
                    counts['减仓']+=1
                counts['卖出']+=1
            cash-=e['fee']
            assert qty[k]==e['position'].get('qty',0)
            assert abs(cash-e['cash'])<.011+n*.0051
        assert n==a['stats'][1]
        counts['成交']+=n
        assert abs(cash+sum(x*m.refs[-1,idx[k],5] for k,x in qty.items() if x)-a['curve'][-1][2])<.011+n*.0051
        assert len(load('卖后',key))==sum(e.get('side')=='卖' and e['kind']=='成交' for e in a['events'])
        for t in a['deals']:
            values=a['events']
            z=values[t['sell']]
            assert not z['position']
            assert abs(t['credit']+z['qty']*z['price']-z['fee']-t['cost']-t['pnl'])<.02
print('续持和 G 交叉实验核验通过',counts)
