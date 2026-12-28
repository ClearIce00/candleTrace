"""冻结行业的沪深代理实验，不拼接到正式年度净值。"""
from previous_year import BASE,market,year,test,bars,idx,np,save
from archive_prepare import sectors
from market_sync import load,write
from versions import defenses,configs,screen
from dashboard import evaluate
from collections import defaultdict

def run(extra=False):
    from exit_trials import trials
    seq,credits=load('扩年',str(year))
    cash={(d,k):(a,b) for d,k,a,b in credits}
    market.refs=q=np.load(BASE/f'扩年参考{year}.npy')
    market.raw=bars()
    market.themes=np.full(market.raw.shape[:3],np.nan,dtype='f')
    groups=defaultdict(list)
    for k,g in sectors().items():
        if k in idx:groups[g].append(idx[k])
    for j in range(1,len(test)):
        src=market.raw[j]
        ix=np.maximum.accumulate(np.where(src[:,:,4]>0,np.arange(48)+1,0),axis=1)
        last=np.take_along_axis(src[:,:,3],np.maximum(ix-1,0),axis=1)
        ret=np.where((ix>0)&(q[j,:,0:1]>0),100*(last/np.maximum(q[j,:,0:1],.01)-1),np.nan)
        for ns in groups.values():
            ns=[n for n in ns if q[j-1,n,6]]
            if len(ns)<2:continue
            vals=ret[ns]
            count=np.isfinite(vals).sum(axis=0)
            market.themes[j,ns]=np.where(count>=2,np.nansum(vals,axis=0)/np.maximum(1,count),np.nan)
    valid=(q[:,:,6]>0)&(q[:,:,7]>0)&(q[:,:,0]>0)
    up=(valid&(q[:,:,5]>q[:,:,0])).sum(1)/valid.sum(1)
    rates=np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
    med={test[j]:float(np.nanmedian(100*(rates[j-4:j+1].prod(0)-1))) for j in range(4,len(test))}
    rows=[]
    variants={'sizeclimate':'仓位＋市场',**defenses}
    for v,title in (trials if extra else variants).items():
        sub=[]
        for j,(d,p,state) in enumerate(seq[5:],4):
            assert d==test[j]
            pool=screen(p,v,[up[j-1],up[j]],state,None,med[d],idx)
            sub.append((d,pool,state))
        if year==2026 and not extra:write('扩年','候选'+v,sub)
        cfg=dict(configs[v])
        if cfg.get('bear'):cfg['medians']=med
        result=evaluate(sub,market,cash,using=['G'],config=cfg,compact=True)
        a=result['accounts']['G']
        for e in a['events']:
            if extra and e['kind'] in ('信号','续持') and e['side']!='买':
                e['checks'].insert(0,[title,dict(quarter='完整十五分钟柱 ATR14 × 3，五分钟收盘执行',stairs='峰值达到 1/2/3 倍风险，锁定 0/1/2 倍风险',chief='连续两柱领先非负行业至少3个百分点，且趋势强')[v]])
            if e['kind']=='信号':
                e['checks'].insert(0,['冻结行业代理',title])
                if e['cause']=='首次确认':
                    e['checks'].append(['五日市场中位数',f"{med[e['selected']]:.3f}%"])
        result.update(annual=True,trial=True,gonly=True,variant=f'{year} 代理 · '+title,names=load('统计','代码'),prices={k:{'last':market[test[-1]][k][-1][:7]} for k in a['pool']})
        write('扩年',str(year)+'-'+v,result)
        rows.append([year,v,title,test[5],test[-1],sum(len(p) for _,p,_ in sub[:-1]),*a['stats'][1:]])
        print(rows[-1],flush=True)
    if extra:
        original=[r for r in load('扩年','汇总'+str(year)) if r[1] in variants]
        assert len(original)==6 and all(r[5]==original[0][5] for r in rows)
        rows=original+rows
    save(('历史退出' if extra else '历史代理')+str(year),'年度 版本 名称 开始 结束 候选 成交 收益 回撤 持股',rows)
    write('扩年','汇总'+str(year),rows)
if __name__=='__main__':
    import sys
    run('--extra' in sys.argv)
