"""固定两日市场条件，保留完整的成本重放与配对抽样结果。"""
from research import Rows,simulate,np,save,m,corp,load,CASH
from versions import configs,layers
from backtest import SLIP,FEE

def measure(s,v,seq,market,cash,curve,benchmark,options=None):
    config=dict(options or configs.get(v,{}),fee=2*FEE)
    stress=simulate(s,seq,[],Rows(),Rows(),markets=market,actions=cash,slip=2*SLIP,config=config)
    exposure=np.mean([100*(1-x[3]/x[2]) for x in curve])
    assert [r[1] for r in curve]==[r[1] for r in benchmark]
    if v=='base':return [*stress[2:4],exposure,None,None]
    # 两个账户抽取相同的十日连续区块，循环接续，按原样本长度复利。
    n=len(curve)
    starts=np.random.default_rng(20261227).integers(n,size=(3000,(n+9)//10,1))
    j=((starts+np.arange(10))%n).reshape(len(starts),-1)[:,:n]
    def growth(rows):
        daily=np.diff(np.log([CASH]+[r[2] for r in rows]))
        return np.exp(daily[j].sum(axis=1))
    limits=np.quantile(100*(growth(curve)-growth(benchmark)),[.025,.975])
    return [*stress[2:4],exposure,*limits]

if __name__=='__main__':
    import focus_lab as lab
    lab.factors_by_day=lab.factors()
    lab.publish()
    rows=[]
    for s in ('S7','S8','G'):
        benchmark=load('独立实验',s+'-regime')['accounts'][s]
        for v in ('base','regime',*layers):
            a=load('独立实验',s+'-'+v)['accounts'][s]
            metrics=measure(s,v,lab.sequence(s,v),m,corp,a['curve'],benchmark['curve'])
            row=[s,v,*a['stats'][1:4],a['stats'][2]-benchmark['stats'][2],*metrics]
            rows.append(row)
            print(row,flush=True)
    save('收益优化','账户 版本 成交 收益 回撤 较市场 加压收益 加压回撤 平均仓位 差值下界 差值上界',rows)
