"""独立实验，固定参数逐项对照，保留原版结果。"""
from research import m,daily,days,idx,corp,np,accounts,load,save
from market_run import dates,evaluate,write,explain,path
from backtest import RULE
import json,sys

from versions import variants,configs,holds,layers,screen,gtests
# 缺失行业不能通过正向确认。
def factors():
    q=np.array([[v.get(k,[0]*8) for k in idx] for v in [load('参考',d) for d in dates[19:25]]])
    q=np.concatenate((q,m.refs[:-1]))
    valid=(q[:,:,6]>0)&(q[:,:,7]>0)&(q[:,:,0]>0)
    up=(valid&(q[:,:,5]>q[:,:,0])).sum(1)/valid.sum(1)
    rates=np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
    result={}
    for j,(d,p,phase) in enumerate(daily[:-1],5):
        r=100*(np.prod(rates[j-4:j+1],axis=0)-1)
        result[d]=(up[j-1],up[j],r,np.nanmedian(r))
    return result

def sequence(s,v):
    seq=[]
    for d,p,phase in daily:
        pool=[x for x in p if x[0]==s]
        if d in factors_by_day:
            prev,up,r,median=factors_by_day[d]
            pool=screen(pool,v,[prev,up],phase,r,median,idx)
            if v=='order' and d=='2026-08-26':
                assert all(x[2]!='300757' for x in pool)
                pool.append([s,len(pool)+1,'300757','已生效订单 11.50% · 8月20日可用 · 8月26日涨7.47% 额比1.87'])
        seq.append((d,pool,phase))
    return seq

def trial_config(v):
    cfg=configs.get(v)
    if cfg and cfg.get('bear'):return dict(cfg,medians={d:float(a[3]) for d,a in factors_by_day.items()})
    return cfg

def build(s,v):
    seq=sequence(s,v)
    factor='touch' if v in gtests else layers.get(v,v)
    title='G 回踩 · '+gtests[v] if v in gtests else holds.get(v) or variants[v]
    rules=RULE if v!='trail' else {k:(*a[:5],a[5]*.75,a[6]) for k,a in RULE.items()}
    result=evaluate(seq,m,corp,rules=rules,using=[s],config=trial_config(v),compact=True)
    acc=result['accounts'][s]
    if v=='base':
        def trades(a):return [(e['day'],e['code'],e['index'],e['side'],e['price'],e['qty']) for e in a['events'] if e.get('price')]
        assert list(acc['stats'])==accounts[s]['stats'] and trades(acc)==trades(accounts[s])
    explain(acc,s,daily if s=='G' else seq)
    for e in acc['events']:
        if e['kind']=='续持':e['checks'].insert(0,['续持实验',holds.get(v,title)])
        if e['kind']!='信号':continue
        e['checks'].insert(0,['独立实验',title])
        if e['cause']=='首次确认':
            prev,up,r,mid=factors_by_day[e['selected']]
            if v in gtests and configs[v]['climate']:e['checks'].append(['五日涨幅中位数',f'{mid:.4f}% > 0%'])
            if v=='regime' or v in layers or v in gtests:e['checks'].append(['前日 / 选股日',f'{prev:.2%} / {up:.2%} · 非退潮'])
            if factor=='reverse':e['checks'].append(['五日反转',f'{r[idx[e["code"]]]:.2f}% ≤ {mid:.2f}%'])
            if factor=='strength':e['checks'].append(['五日强度',f'{r[idx[e["code"]]]:.2f}% > {mid:.2f}%'])
            if factor=='sector':e['checks'].append(['行业门槛',f'{m.themes[days.index(e["day"]),idx[e["code"]],e["index"]]:.2f}% ≥ 1%'])
            if factor=='touch':
                i=e['index']
                q=m.raw[days.index(e['day']),idx[e['code']]]
                e['checks'].append(['前收 / 最低 / 均价 / 收盘', ' / '.join(f'{x:.2f}' for x in [q[i-1,3],q[i,2],e['avg'],q[i,3]])])
    prices={k:{'last':m[days[int(np.nonzero(m.refs[:,idx[k],0]>0)[0][-1])]][k][-1][:7]} for k in set(e['code'] for e in acc['events'])}
    result.update(annual=True,trial=True,prices=prices,names=load('统计','代码'),variant=title,gonly=v in gtests)
    json.dumps(result,allow_nan=False)
    write('独立实验',s+'-'+v,result)
    return acc

def publish():
    rows=[]
    for v,title in variants.items():
        for s in ('S8','G','S7'):
            if v=='order' and s!='S8':continue
            key=s+'-'+v
            if path('独立实验',key).exists() and '--fresh' not in sys.argv:
                acc=load('独立实验',key)['accounts'][s]
            else:acc=build(s,v)
            _,count,ret,dd,held=acc['stats']
            base=accounts[s]['stats']
            nav=1e6
            parts=[]
            for end in ('2026-03-31','2026-06-30','2026-09-30',days[-1]):
                new=next(x[2] for x in reversed(acc['curve']) if x[1]<=end)
                parts.append(round(100*(new/nav-1),4))
                nav=new
            rows.append([s,v,title,count,ret,dd,round(ret-base[2],4),round(dd-base[3],4),*parts,held])
            print(rows[-1],flush=True)
    save('独立实验','策略 版本 条件 成交 收益 回撤 收益变化 回撤变化 一段 二段 三段 四段 期末持仓',rows)
    write('独立实验','清单',rows)
if __name__=='__main__':
    factors_by_day=factors()
    publish()

