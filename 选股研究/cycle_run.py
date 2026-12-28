"""对照既有申万组及近期组的相同入场池。"""
from cycle_rules import labels,setup,edge,weak
from market_sync import load,write
from market_run import idx,np
from versions import configs
from dashboard import evaluate
from collections import Counter
from math import isfinite

def execute(market,test,sub,cash,year,recent=False):
    prefix='recent' if recent else ''
    period=load('申万','周期')
    dates=sorted(period)
    periods={}
    for d,*_ in sub[1:]:
        j=dates.index(d)
        assert j>=5
        periods[d]=[*period[dates[j-1]],period[dates[j-5]][1]]
    rows=[]
    old=load('扩年',str(year)+'-'+prefix+'swbase')['accounts']['G']
    details=[]
    for t in old['deals']:
        if t['route']!='S6':continue
        e=old['events'][t['buy']]
        d,k,i=e['day'],e['code'],e['index']
        seq=market[d][k]
        if i+3>=48 or not all(b[4] and isfinite(b[11]) for b in seq[i+1:i+4]):continue
        b=seq[i+3]
        vw=sum(r[5] for r in seq[:i+4])/sum(r[4] for r in seq[:i+4])
        details.append([year,d,k,i,t['pnl'],100*(b[3]/e['price']-1),edge(b),int(b[3]<vw),int(edge(b)<0),int(b[3]<vw and edge(b)<0),t['buy'],t['sell']])
    write('申万','早期'+prefix+str(year),details)
    for v,title in labels.items():
        cfg=dict(configs['sizeclimate'],**setup(v,periods))
        result=evaluate(sub,market,cash,using=['G'],config=cfg,compact=True)
        a=result['accounts']['G']
        nav=np.array([1e6]+[r[2] for r in a['curve']])
        assert abs(nav[-1]/1e4-100-a['stats'][2])<.0001 and abs(100*(1-nav/np.maximum.accumulate(nav)).max()-a['stats'][3])<.0001
        buys={}
        n=0
        for e in a['events']:
            k,d,i=e['code'],e['day'],e['index']
            if e['kind'] in ('信号','续持') and e['route']=='S6':
                seq=market[d][k]
                items=e['checks']
                items.insert(0,['研究性标签，首发未证实' if v in ('cytag','cylag') else 'S6 独立实验',title])
                if i>0:items.append(['前柱 / 本柱超行业百分点',f'{edge(seq[i-1]):.3f} / {edge(seq[i]):.3f}'])
                if e['cause']=='首次确认':
                    if 'entry_check' in cfg:assert cfg['entry_check'](d,k,i,seq,e['avg'])
                    items.append(['前日市场情绪',periods[d][0]])
                    if v in ('cytag','cylag'):items.append(['历史退潮名单','未命中，含无标签'])
                if e['cause']=='早期失效':assert weak(seq,i)
            if e['kind']=='成交':
                n+=1
                s=a['events'][e['signal']]
                assert (s['day'],s['index'])<(d,i)
                bar=market.raw[test.index(d),idx[k],i]
                assert bar[4]>0 and bar[0]==e['at']
                if e['side']=='买':buys[k]=d
                else:assert buys[k]<d
        assert a['stats'][1]==n
        result.update(annual=True,trial=True,gonly=True,sw=not recent,recent=recent,variant=('近期 · ' if recent else f'{year} 申万 · ')+title,names=load('统计','代码'),prices={k:{'last':market[test[-1]][k][-1][:7]} for k in a['pool']})
        write('扩年',str(year)+'-'+prefix+v,result)
        rows.append([year,v,title,sub[1][0],test[-1],sum(t['route']=='S6' for t in a['deals']),*a['stats'][1:]])
        print(rows[-1],flush=True)
    write('申万','周期'+prefix+str(year),rows)
