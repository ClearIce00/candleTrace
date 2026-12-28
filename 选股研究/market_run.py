"""全市场公开数据覆盖试算。复用原策略的逐柱撮合和账户规则。"""
from market_minutes import BASE,dates,days,codes,idx,matrix,load,write,path,Counter
from market_screen import actions
from dashboard import evaluate,ALL
import numpy as np,json,math,sys
from collections import defaultdict
from functools import lru_cache
from datetime import date

def prepare():
    raw=matrix()
    refs=np.zeros((len(days),len(codes),8))
    themes=np.full(raw.shape[:3],np.nan,dtype=np.float32)
    qc=Counter()
    missing={}
    sectors={}
    known=set()
    for j,d in enumerate(days):
        q=load('参考',d)
        ids=[idx[k] for k in q if k in idx]
        refs[j,ids]=[q[codes[i]] for i in ids]
        today=refs[j]
        if j:
            inactive=today[:,0]==0
            today[inactive,:6]=refs[j-1,inactive,5:6]
        prior=dates[24+j]
        if path('主行业',prior).exists():
            sectors={r[1][3:]:r[3] for r in load('主行业',prior) if r[3] and r[0]<=prior}
            known.add(prior)
        groups=defaultdict(list)
        for k,g in sectors.items():
            if k in idx and (not j or refs[j-1,idx[k],6]):groups[g].append(idx[k])
        src=raw[j]
        active=src[:,:,4]>0
        noamt=active&(src[:,:,5]<=0)
        empty=(~active.any(axis=1))&(today[:,7]>0)
        missing[d]=int(empty.sum())
        qc['缺分时股日']+=missing[d]
        qc['有分时股日']+=int(active.any(axis=1).sum())
        qc['缺成交额股日']+=int(noamt.any(axis=1).sum())
        qc['实柱']+=int(active.sum())
        # 使用上一日已知的主行业分组，仅在当柱及以前实际有报价的成员间等权。
        ix=np.maximum.accumulate(np.where(active,np.arange(48)+1,0),axis=1)
        last=np.take_along_axis(src[:,:,3],np.maximum(ix-1,0),axis=1)
        ret=np.where((ix>0)&(today[:,0:1]>0),100*(last/np.maximum(today[:,0:1],.01)-1),np.nan)
        sums=np.zeros_like(ret)
        counts=np.zeros_like(ret)
        # 末周公开分时仅部分覆盖。整周不计算行业涨幅，避免以事后候选名单替代成分池。
        if d>='2026-12-21':groups.clear()
        for members in groups.values():
            if len(members)<2:continue
            vals=ret[members]
            n=np.isfinite(vals).sum(axis=0)
            good=n>=2
            avg=np.nansum(vals,axis=0)/np.maximum(1,n)
            sums[members]+=np.where(good,avg,0)
            counts[members]+=good
        themes[j]=np.where(counts>0,sums/np.maximum(1,counts),np.nan)
        if j%40==0:print(d,qc,flush=True)
    np.save(BASE/'参考矩阵',refs)
    np.save(BASE/'题材涨幅',themes)
    write('统计','分时核验',dict(qc,每日缺失=missing,行业快照=sorted(known)))

class Session(dict):
    def __init__(self,owner,j):
        self.owner,self.j=owner,j
    def keys(self):return self.owner.universe
    def __missing__(self,k):
        j=self.j
        n=idx[k]
        p,u,b,m,f,c,valid,v=self.owner.refs[j,n].tolist()
        if p<=0:raise ValueError(f'{days[j]} {k} 缺少昨收')
        seq=[]
        prev=p
        intact=True
        for i,(bar,g) in enumerate(zip(self.owner.raw[j,n].tolist(),self.owner.themes[j,n].tolist())):
            o,h,l,close,vol,amt=bar
            if not vol:
                o=h=l=close=prev
                amt=0
            if vol and (amt<=0 or not (0<l<=min(o,close)<=max(o,close)<=h)):
                intact=False
            if not intact:vol=amt=0
            if i==47 and c>0:
                close=c
                l,h=min(l,c),max(h,c)
            seq.append((o,h,l,close,vol,amt,p,u,b,m,f,round(g,6)))
            prev=close
        self[k]=seq
        return seq

class Market:
    def __init__(self):
        self.raw=matrix()
        self.refs=np.load(BASE/'参考矩阵.npy',mmap_mode='r')
        self.themes=np.load(BASE/'题材涨幅.npy',mmap_mode='r')
        self.universe=set(idx)
    @lru_cache(maxsize=2)
    def __getitem__(self,d):return Session(self,days.index(d))

def explain(account,name,daily):
    # 补充节点所用的当日候选证据和上一日行业。此步骤不参与交易决策。
    byday=defaultdict(list)
    for e in account['events']:
        if e['kind']=='信号':byday[e['day']].append(e)
    sectors={}
    for j,(d,watch,phase) in enumerate(daily[:-1]):
        if path('主行业',d).exists():
            sectors={r[1][3:]:r[3] for r in load('主行业',d) if r[0]<=d and r[3]}
        es=byday[days[j]]
        if not es:continue
        reasons=defaultdict(list)
        for s,r,k,note in watch:
            if s!='G' and (name=='G' or s==name):reasons[k].append(f'{s} 第{r}名 · {note}')
        for e in es:
            k=e['code']
            if e['cause']=='首次确认':
                e['note']='；'.join(reasons[k])
                if name=='G':e['note']='多组确认，入场路线 '+e['route']+'。'+e['note']
            if name not in ('S3','S7') and k in sectors:
                e['checks'].append(['盘中主行业',sectors[k]+' · 成员等权'])
def run():
    market=Market()
    forecasts=load('统计','候选')
    daily=forecasts
    if [str(x[0]) for x in daily]!=dates[24:]:raise ValueError('交易日不齐')
    cash=actions()
    coverage={s:Counter() for s in ALL}
    for j,(_,watch,_) in enumerate(forecasts[:-1]):
        for s,r,k,t in watch:
            n=idx[k]
            data=market.raw[j,n]
            check=coverage[s]
            check['候选']+=1
            if j>=len(days)-5 and s not in ('S3','S7'):check['末周行业停用']+=1
            if not data[:,4].any():
                check['无成交柱']+=1
                continue
            if ((data[:,4]>0)&(data[:,5]<=0)).any():check['成交额不全']+=1
            if s not in ('S3','S7') and not np.isfinite(market.themes[j,n]).any():check['无题材涨幅']+=1
    summary={}
    for s in ALL:
        result=evaluate(daily,market,cash,using=[s],compact=True)
        acc=result['accounts'][s]
        explain(acc,s,daily)
        summary[s]=dict(stats=acc['stats'],coverage=coverage[s],closed=acc['perf']['count'],win=acc['perf']['win'])
        print(s,summary[s],flush=True)
        acc['curve']=[list(row) for row in acc['curve']]
        for row in acc['curve']:row[1]=str(row[1])
        result.update(annual=True,trial=True,prices={},names=load('统计','代码'))
        for k in set(e['code'] for e in acc['events']):
            n=idx[k]
            valid=np.nonzero(market.refs[:,n,0]>0)[0]
            last=market[days[int(valid[-1])]][k][-1]
            result['prices'][k]={'last':last[:7]}
        json.dumps(result,allow_nan=False)
        write('试算',s,result)
    write('统计','试算',summary)

def chart(k):
    market=Market()
    n=idx[k]
    return {d:[b[:7] for b in market[d][k]] for j,d in enumerate(days) if market.refs[j,n,0]>0 and market.raw[j,n,:,4].any()}

if __name__=='__main__':
    if 'prepare' in sys.argv:prepare()
    if 'run' in sys.argv:run()

