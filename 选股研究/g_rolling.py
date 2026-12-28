"""固定六十个交易日，每二十日重新开始，不使用重叠窗口计算显著性。"""
import focus_lab as lab
from versions import configs,first_g as gtests
from research import save,Rows,simulate,m,corp,days
from market_run import write

def run():
    lab.factors_by_day=lab.factors()
    sequences={v:lab.sequence('G',v) for v in ('retest',*gtests)}
    rows=[]
    for start in range(0,len(days)-59,20):
        for v,seq in sequences.items():
            _,n,r,dd,_=simulate('G',seq[start:start+61],[],Rows(),Rows(),markets=m,actions=corp,config=configs[v])
            if v=='retest':ref,base_dd=r,dd
            rows.append([days[start],days[start+59],v,n,r,dd,round(r-ref,4),round(dd-base_dd,4)])
        print(rows[-1],flush=True)
    save('G滚动检验','起始 截止 版本 成交 净收益 回撤 收益差 回撤差',rows)
    write('独立实验','G滚动',rows)
if __name__=='__main__':run()
