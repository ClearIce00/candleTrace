"""核实节点时序、当期行情和状态损益。"""
from archive_api import archive,idx,np,load
from research import save
from collections import Counter
rows=[]
causes=[]
total=0
for y in range(2022,2027):
    dates,m=archive(str(y))
    q=m.refs
    valid=(q[:,:,6]>0)&(q[:,:,7]>0)&(q[:,:,0]>0)
    rates=np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
    med=np.array([np.nanmedian(100*(rates[j-4:j+1].prod(0)-1)) for j in range(4,len(dates)-1)])
    for _,v,title,_,_,_,count,r,d,_ in load('扩年','汇总'+str(y)):
        a=load('扩年',str(y)+'-'+v)['accounts']['G']
        nav=np.array([1e6]+[x[2] for x in a['curve']])
        assert abs(nav[-1]/10000-100-r)<.0001
        assert abs(100*(1-nav/np.maximum.accumulate(nav)).max()-d)<.0001
        assert [x[1] for x in a['curve']]==dates[5:]
        buys={}
        n=0
        for e in a['events']:
            if e['kind']!='成交':continue
            s=a['events'][e['signal']]
            assert (s['day'],s['index'])<(e['day'],e['index'])
            k=e['code']
            bar=m.raw[dates.index(e['day']),idx[k],e['index']]
            assert bar[4]>0 and bar[0]==e['at']
            if e['side']=='买':buys[k]=e['day']
            else:assert buys[k]<e['day']
            n+=1
        assert n==count
        total+=n
        fees=sum(e.get('fee',0) for e in a['events'])
        pnl=np.diff(nav)
        by=[sum(pnl[mask])/10000 for mask in (med<=-1,abs(med)<1,med>=1)]
        rows.append([y,v,n,r,d,*by,fees/10000])
        if v=='sizeclimate':
            for why in set(t['exit'] for t in a['deals']):
                vals=[t['pnl'] for t in a['deals'] if t['exit']==why]
                causes.append([y,why,len(vals),sum(vals)])
    print(rows[-len(load('扩年','汇总'+str(y)))])
save('旧期状态贡献','年度 版本 成交 收益 回撤 下跌贡献 震荡贡献 上涨贡献 税费占初始资金',rows)
save('旧期退出归因','年度 原因 平仓笔数 已实现损益',causes)
print(total)

