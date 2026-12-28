"""同一回踩基线的三个因素，逐项与交叉对照。"""
import focus_lab as lab
from profit_lab import measure
from versions import configs,first_g as gtests
from research import save,Rows,simulate,m,corp,days,load,CASH
from market_run import write
import g_pairs

def run():
    lab.factors_by_day=lab.factors()
    benchmark=load('独立实验','G-retest')['accounts']['G']
    rows=[]
    cases=[]
    for v,title in {'base':'G 原版','retest':'市场＋回踩',**gtests}.items():
        seq=lab.sequence('G',v)
        if v in gtests:
            a=lab.build('G',v)
        else:
            a=load('独立实验','G-'+v)['accounts']['G']
            curve=Rows()
            stats=simulate('G',seq,[],Rows(),curve,markets=m,actions=corp,config=configs.get(v))
            assert list(stats)==a['stats'] and curve==a['curve']
        _,count,r,dd,held=a['stats']
        stress=measure('G',v,seq,m,corp,a['curve'],benchmark['curve'])
        start=0
        parts=[]
        for end in ['2026-03-31','2026-06-30','2026-09-30',days[-1]]:
            stop=sum(d<=end for d in days)
            stats=simulate('G',seq[start:stop+1],[],Rows(),Rows(),markets=m,actions=corp,config=configs.get(v))
            parts.append(stats[2])
            start=stop
        events=a['events']
        holds=[(i,e) for i,e in enumerate(events) if e['kind']=='续持']
        low=sum(e.get('limits',[0])[0]==8 and e.get('kind')=='信号' for e in events)
        deals=a['deals']
        top=sum(sorted((max(t['pnl'],0) for t in deals),reverse=True)[:3])
        row=[v,title,count,r,dd,r-benchmark['stats'][2],dd-benchmark['stats'][3],*stress,len(holds),low,
             sum(bool(p) for _,p,_ in seq[:-1]),len(deals),100*a['perf']['win'],r-100*top/CASH,*parts]
        rows.append(row)
        print(row[:10],row[12:],flush=True)
        for i,e in holds:
            trade=next((t for t in deals if t['code']==e['code'] and t['buy']<i<t['sell']),None)
            cases.append([v,e['code'],e['day'],i,e['cause'],trade['buy'] if trade else None,trade['sell'] if trade else None])
    save('G交叉实验','版本 规则 成交 收益 最大回撤 收益差 回撤差 加压收益 加压回撤 平均仓位 差值下界 差值上界 续持 低档买入信号 候选天数 平仓 胜率 剔除前三 第一段 第二段 第三段 第四段',rows)
    save('G续持节点','版本 代码 日期 续持节点 触发 买入节点 卖出节点',cases)
    g_pairs.run(rows,cases)

if __name__=='__main__':run()
