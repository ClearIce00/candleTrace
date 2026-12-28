"""申万时点行业，逐柱计算S6入场证据。"""
from sw_prepare import groups
from previous_year import BASE,market,year,test,bars,idx,np,save
from market_sync import load,write
from versions import configs,screen
from dashboard import evaluate
from collections import defaultdict
from math import ceil
names={'swbase':'申万基准','swbar':'阳线收强','swtrend':'行业持续','swbreadth':'行业广度','swlead':'量价领涨'}

def run():
    seq,credits=load('申万',str(year))
    cash={(d,k):(a,b) for d,k,a,b in credits}
    market.refs=q=np.load(BASE/f'扩年参考{year}.npy')
    market.raw=bars()
    market.themes=np.full(market.raw.shape[:3],np.nan,dtype='f')
    valid=(q[:,:,6]>0)&(q[:,:,7]>0)&(q[:,:,0]>0)
    up=(valid&(q[:,:,5]>q[:,:,0])).sum(1)/valid.sum(1)
    rates=np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
    sub=[]
    peers={}
    for j,(d,p,state) in enumerate(seq[5:],4):
        assert d==test[j]
        median=float(np.nanmedian(100*(rates[j-4:j+1].prod(0)-1)))
        pool=screen(p,'sizeclimate',[up[j-1],up[j]],state,None,median,idx)
        sub.append((d,pool,state))
        if j+1==len(test):break
        buckets=defaultdict(list)
        group=groups(d)
        for k,g in group.items():
            if valid[j,idx[k]]:buckets[g].append(idx[k])
        for _,_,k,_ in pool:peers[test[j+1],k]=buckets.get(group.get(k),[])
        src=market.raw[j+1]
        ix=np.maximum.accumulate(np.where(src[:,:,4]>0,np.arange(48)+1,0),axis=1)
        last=np.take_along_axis(src[:,:,3],np.maximum(ix-1,0),axis=1)
        ref=q[j+1,:,0:1]
        ret=np.where((ix>0)&(ref>0),100*(last/np.maximum(ref,.01)-1),np.nan)
        for ns in buckets.values():
            vals=ret[ns]
            count=np.isfinite(vals).sum(axis=0)
            market.themes[j+1,ns]=np.where(count>=2,np.nansum(vals,axis=0)/np.maximum(1,count),np.nan)
    import sys
    if '--cycle' in sys.argv:
        from cycle_run import execute
        return execute(market,test,sub,cash,year)
    evaluate_set(market,test,peers,sub,cash,year)

def evaluate_set(market,test,peers,sub,cash,year,recent=False):
    q=market.refs
    prefix='recent' if recent else ''
    cache={}
    def check(d,k,i,bars,avg):
        key=d,k,i
        if key not in cache:
            j=test.index(d)
            ns=peers[d,k]
            src=market.raw[j,ns,:i+1]
            last=np.where(src[:,:,4]>0,np.arange(i+1),-1).max(1)
            ref=q[j,ns,0]
            ok=(last>=0)&(ref>0)
            closes=src[np.arange(len(ns)),last,3]
            returns=100*(closes[ok]/ref[ok]-1)
            amount=src[ok,:,5].sum(1)
            n=len(returns)
            pos=list(np.asarray(ns)[ok]).index(idx[k])
            rank=int((returns>returns[pos]).sum())+1
            arank=int((amount>amount[pos]).sum())+1
            o,h,l,c=bars[i][:4]
            g=[x[11] for x in bars[i-2:i+1]]
            breadth=float((returns>0).mean())
            flags=dict(swbase=True,swbar=c>o and c>=(h+l)/2,swtrend=all(x>0 for x in g) and g[-1]>=g[0],
                       swbreadth=breadth>.5,swlead=n>=10 and rank<=ceil(n*.1) and arank<=ceil(n*.2))
            checks=[['开 / 收 / 柱中点',f'{o:.2f} / {c:.2f} / {(h+l)/2:.3f}'],['行业三柱涨幅',' / '.join(f'{x:.3f}%' for x in g)],
                    ['行业上涨占比',f'{breadth:.2%}'],['涨幅名次 / 成交额名次 / 有效成员',f'{rank} / {arank} / {n}']]
            cache[key]=flags,checks,[100*(c/avg-1),g[-1],returns[pos]-g[-1],100*breadth,100*rank/n,100*arank/n,*map(int,list(flags.values())[1:])]
        return cache[key][0][v]
    rows=[]
    for v,title in names.items():
        cfg=dict(configs['sizeclimate'],entry_check=check)
        result=evaluate(sub,market,cash,using=['G'],config=cfg,compact=True)
        a=result['accounts']['G']
        nav=np.array([1e6]+[r[2] for r in a['curve']])
        assert abs(nav[-1]/1e4-100-a['stats'][2])<.0001 and abs(100*(1-nav/np.maximum.accumulate(nav)).max()-a['stats'][3])<.0001
        buys={}
        for e in a['events']:
            if e['kind']=='信号':
                e['checks'].insert(0,['近期行业实验' if recent else '申万行业实验',title if e['route']=='S6' else '其他路线保持原规则'])
                if e['route']=='S6' and e['cause']=='首次确认':
                    flags,items,_=cache[e['day'],e['code'],e['index']]
                    assert flags[v]
                    e['checks'].extend(items)
            if e['kind']=='成交':
                s=a['events'][e['signal']]
                assert (s['day'],s['index'])<(e['day'],e['index'])
                k=e['code']
                bar=market.raw[test.index(e['day']),idx[k],e['index']]
                assert bar[4]>0 and bar[0]==e['at']
                if e['side']=='买':buys[k]=e['day']
                else:assert buys[k]<e['day']
        if recent and v=='swbase':assert list(a['stats'])==load('独立实验','G-sizeclimate')['accounts']['G']['stats']
        if v=='swbase':
            trades=[]
            for t in a['deals']:
                if t['route']!='S6':continue
                s=a['events'][a['events'][t['buy']]['signal']]
                trades.append([year,t['code'],s['day'],s['index'],t['pnl'],t['ret'],t['exit'],*cache[s['day'],s['code'],s['index']][2],t['buy'],t['sell']])
            write('申万','特征'+prefix+str(year),trades)
        result.update(annual=True,trial=True,gonly=True,sw=not recent,recent=recent,variant=('近期主行业 · ' if recent else f'{year} 申万 · ')+title,names=load('统计','代码'),prices={k:{'last':market[test[-1]][k][-1][:7]} for k in a['pool']})
        write('扩年',str(year)+'-'+prefix+v,result)
        rows.append([year,v,title,sub[1][0],test[-1],sum(t['route']=='S6' for t in a['deals']),*a['stats'][1:]])
        print(rows[-1],flush=True)
    write('申万','汇总'+prefix+str(year),rows)
if __name__=='__main__':run()
