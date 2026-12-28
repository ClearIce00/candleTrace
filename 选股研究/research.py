"""固定全市场基线的诊断与独立重放。"""
import csv
from pathlib import Path
from collections import Counter
from market_run import Market,load,actions,days,idx,ALL,dates,np
from dashboard import Rows
from backtest import simulate,CASH

out=Path('归因研究')
out.mkdir(exist_ok=True)
def save(name,header,rows):
    with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header.split())
        for row in rows:
            w.writerow([round(float(x),4) if isinstance(x,(float,np.floating)) else x for x in row])

m=Market()
daily=load('统计','候选')
assert [d for d,*_ in daily[1:]]==days
corp=actions()
accounts={s:load('试算',s)['accounts'][s] for s in ALL}
def forward(j,n,length,base):
    if j+length>=len(days) or base<=0:return
    q=m.refs[j:j+length+1,n]
    if np.any(q[:,7]<=0) or np.any(q[:,5]<=0) or np.any(q[1:,0]<=0):return
    return 100*(q[0,5]/base*np.prod(q[1:,5]/q[1:,0])-1)

def loss():
    rows,cases,groups,exits=[],[],[],[]
    for s,a in accounts.items():
        e=a['events']
        trades=[x for x in e if x['kind']=='成交']
        fees=sum(x['fee'] for x in trades)
        slip=sum((x['price']-x['at'])*x['qty']*(1 if x['side']=='买' else -1) for x in trades)
        net=a['curve'][-1][2]-CASH
        closed=sum(t['pnl'] for t in a['deals'])
        rows.append([s,len(trades),len(a['deals']),net+fees+slip,fees,slip,net,closed,net-closed])
        last={}
        by=[]
        for t in sorted(a['deals'],key=lambda x:x['buy']):
            b,z=e[t['buy']],e[t['sell']]
            k=t['code']
            j,l,n=days.index(b['day']),days.index(z['day']),idx[k]
            pick=forward(j,n,2,m.raw[j,n,0,0]) if m.raw[j,n,0,4]>0 else None
            after=forward(l,n,3,z['price'])
            q=m.raw[j,n]
            premium=100*(b['price']*q[:,4].sum()/q[:,5].sum()-1) if (q[:,4]>0).all() and (q[:,5]>0).all() else None
            peak=0
            for h in range(j,l+1):
                if h>j:peak/=corp.get((days[h],k),(0,1))[1]
                bars=m.raw[h,n,b['index'] if h==j else 0:z['index'] if h==l else 48]
                peak=max(peak,max(bars[:,3][bars[:,4]>0],default=0))
            drop=100*(1-z['price']/peak) if peak>0 and not any((d,k) in corp for d in days[j+1:l+1]) else None
            flags=[None if pick is None else pick<0,None if premium is None else premium>=1,
                   None if after is None or t['exit']!='成本止损' else after>=3,
                   None if drop is None else drop>=5,j-last.get(k,-99)<=5]
            last[k]=l
            by.append((t,flags))
            cases.append([s,k,b['day'],z['day'],t['exit'],t['pnl'],pick,premium,after,drop,*flags])
        for i,label in enumerate('选股弱 买点高 止损后反弹 峰值回吐 重入'.split()):
            subset=[t['pnl'] for t,f in by if f[i]]
            groups.append([s,label,sum(f[i] is not None for t,f in by),len(subset),sum(x<0 for x in subset),sum(x for x in subset if x<0),sum(subset)])
        for reason in sorted(set(t['exit'] for t,f in by)):
            vals=[t['pnl'] for t,f in by if t['exit']==reason]
            exits.append([s,reason,len(vals),sum(x<0 for x in vals),sum(vals)])
    save('损益','策略 成交 闭合 毛损益 手续税费 滑点 净损益 已闭合 未闭合残差',rows)
    save('标签','策略 标签 可判定 命中 亏损笔 亏损额 组内净损益',groups)
    save('退出','策略 退出 闭合 亏损笔 净损益',exits)
    save('逐笔','策略 代码 买日 卖日 退出 净损益 三日涨幅 买入溢价 卖后三日涨幅 峰值回吐 选股弱 买点高 止损后反弹 回吐过五 重入',cases)

def replay(s,seq):
    curve=Rows()
    stats=simulate(s,seq,[],Rows(),curve,markets=m,actions=corp)
    return stats[1:]

def regimes():
    rows=[]
    prev=None
    states={}
    for d,p,phase in daily:
        q=np.array(list(load('参考',d).values())) if not rows else m.refs[len(rows)-1]
        valid=(q[:,6]>0)&(q[:,7]>0)
        up=np.mean(q[valid,5]>q[valid,0])
        state='冰点' if up<.2 else '修复' if prev is not None and prev<.2 and up>=.45 else '退潮' if phase=='退潮' else '上涨' if up>=.6 else '震荡'
        prev=up
        states[d]=state
        rows.append([d,up,phase,state])
    save('环境日历','选股日 上涨占比 原阶段 分组',rows[:-1])
    results=[]
    for s in ALL:
        seq=[(d,[x for x in p if x[0]==s],phase) for d,p,phase in daily]
        for r,count in Counter(x[-1] for x in rows[:-1]).items():
            sub=[(d,p if states[d]==r else [],phase) for d,p,phase in seq]
            results.append([s,r,count,*replay(s,sub)])
        print('环境',s,flush=True)
        save('环境','策略 环境 天数 成交 收益 回撤 期末持仓',results)

if __name__=='__main__':
    loss()
    regimes()

