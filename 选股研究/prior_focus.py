"""在独立的沪深旧期复核 S7，缺行业不做替代。"""
from previous_year import market,bars,prepare,save,simulate,Rows,np,idx,test
from focus_lab import variants,configs,RULE,holds
from versions import screen
import sys
profit='--profit' in sys.argv
extension='--hold' in sys.argv
prefix='收益旧期' if profit else '旧期续持' if extension else '旧期'
market.raw=bars()
seq,cash=prepare()
q=market.refs
valid=(q[:,:,6]>0)&(q[:,:,0]>0)
up=(valid&(q[:,:,5]>q[:,:,0])).sum(1)/valid.sum(1)
rates=np.divide(q[:,:,5],q[:,:,0],where=valid,out=np.full(valid.shape,np.nan))
rows=[]
# 前五日仅用于计算强度，为各组保留一致的启动日。
for v in ('base','regime','leader','reverse','retest') if profit else (('base','expiry','trend','volume','adaptive','half','daily') if extension else ('base','regime','strength','cool','touch','trail')):
    sub=[]
    for j,(d,p,state) in enumerate(seq[5:],4):
        pool=[x for x in p if x[0]=='S7']
        r=100*(rates[j-4:j+1].prod(0)-1)
        pool=screen(pool,v,[up[j-1],up[j]],state,r,np.nanmedian(r),idx)
        sub.append((d,pool,state))
    rules=RULE if v!='trail' else {k:(*a[:5],a[5]*.75,a[6]) for k,a in RULE.items()}
    curve=Rows()
    fills=Rows()
    stats=simulate('S7',sub,[],fills,curve,markets=market,actions=cash,rules=rules,config=configs.get(v))
    rows.append([v,holds.get(v) or variants[v],test[5],test[-1],*stats[1:]])
    if profit:
        from profit_lab import measure
        if v=='regime':benchmark=curve
        rows[-1].extend(measure('S7',v,sub,market,cash,curve,curve if v=='base' else benchmark))
    save(prefix+'复核','版本 条件 开始 结束 成交 收益 回撤 持股'+(' 加压收益 加压回撤 平均仓位 差值下界 差值上界' if profit else ''),rows)
    save(prefix+'成交'+v,'策略 日期 时间 代码 方向 路线 数量 单价 费用 原因',fills)
    print(rows[-1],flush=True)
