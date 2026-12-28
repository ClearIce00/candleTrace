"""复查年度样本，不依赖浏览器。逐笔核对资金与收盘权益。"""
from annual import OUT,ASOF,END,save,prepare
from backtest import ALL,CASH
import json,gzip

def load(key):
    with gzip.open(OUT/(key+'.json.gz'),'rt',encoding='utf8') as f:
        return json.load(f)

if __name__=='__main__':
    result=load('annual')
    calendar=[d for d in save('日历') if ASOF<d<=END]
    assert list(result['accounts'])==list(ALL)
    assert list(result['benchmark'])==calendar
    assert len(save('需要分钟'))==46
    closes={k:{d:bars[-1][3] for d,bars in load(k).items()} for k in result['prices']}
    assert all(list(ds)==calendar for ds in closes.values())
    for s,a in result['accounts'].items():
        cash=CASH
        pos={}
        assert [r[1] for r in a['curve']]==calendar
        for _,d,nav,balance,count,*_ in a['curve']:
            for i,e in enumerate(a['events']):
                if e['day']!=d:continue
                k=e['code']
                q=a['events'][e['signal']]
                assert e['id']==i and k==q['code'] and q['checks']
                if e['kind']=='权益':
                    cash+=e['credit']
                    pos[k]=e['position']['qty']
                if e['kind']!='成交':continue
                assert q['kind']=='信号' and (d,e['index'])>(q['day'],q['index'])
                assert q['route']==e['route']
                sign=1 if e['side']=='买' else -1
                if sign<0:
                    assert d>q['position']['locked'] and pos[k]==e['qty']
                pos[k]=pos.get(k,0)+sign*e['qty']
                if pos[k]==0:del pos[k]
                v=e['price']*e['qty']
                fee=max(5,.0003*v)+(.0005*v if sign<0 else 0)
                assert abs(e['fee']-fee)<=.00501
                cash-=sign*v+fee
                assert abs(cash-e['cash'])<.006
            assert count==len(pos) and abs(cash-balance)<.006
            assert abs(nav-cash-sum(n*closes[k][d] for k,n in pos.items()))<.006
        assert a['stats'][1]==sum(e['kind']=='成交' for e in a['events'])
        assert len(a['deals'])==sum(e['kind']=='成交' and e['side']=='卖' for e in a['events'])
        print(s,len(calendar),'日通过，成交',a['stats'][1],'笔')

