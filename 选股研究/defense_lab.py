"""固定 G-sizeclimate，分市场状态检查五个独立实验。"""
import focus_lab as lab
from research import save,load,days,Rows,simulate,m,corp,np
from versions import defenses
from market_run import write
from profit_lab import measure

def run():
    fs=lab.factors_by_day=lab.factors()
    median=np.array([fs[d][3] for d,_,_ in lab.daily[:-1]])
    groups=[median<=-1,abs(median)<1,median>=1]
    base=load('独立实验','G-sizeclimate')['accounts']['G']
    rows=[]
    cases=[]
    roll=[]
    refs={}
    for v,title in {'sizeclimate':'仓位＋市场基线',**defenses}.items():
        seq=lab.sequence('G',v)
        cfg=lab.trial_config(v)
        a=base if v=='sizeclimate' else lab.build('G',v)
        _,n,r,dd,_=a['stats']
        nav=np.array([1e6]+[x[2] for x in a['curve']])
        changes=nav[1:]/nav[:-1]
        returns=[float(100*(changes[q].prod()-1)) for q in groups]
        stress=measure('G',v,seq,m,corp,a['curve'],base['curve'],cfg)
        better=safer=0
        for j in range(0,len(days)-59,20):
            _,_,x,y,_=simulate('G',seq[j:j+61],[],Rows(),Rows(),markets=m,actions=corp,config=cfg)
            if a is base:refs[j]=x,y
            dx,dy=x-refs[j][0],y-refs[j][1]
            better+=int(dx>0)
            safer+=int(dx>0 and dy<0)
            roll.append([v,days[j],days[j+59],x,y,dx,dy])
        events=a['events']
        relevant=[]
        for i,e in enumerate(events):
            if e['kind']=='续持' or (e['kind']=='成交' and e['cause'] in ('ATR移动止盈','下跌市走弱','分批止盈')):
                relevant.append(i)
        if not relevant:relevant=[i for i,e in enumerate(events) if e['kind']=='成交' and e['side']=='买'][:3]
        for i in relevant:
            e=events[i]
            cases.append([v,i,e['code'],e['day'],e['kind'],e['cause']])
        row=[v,title,n,r,dd,r-base['stats'][2],dd-base['stats'][3],*returns,*stress,better,safer]
        rows.append(row)
        print(row,flush=True)
    save('G防守退出','版本 名称 成交 净收益 回撤 收益差 回撤差 下跌 震荡 上涨 加压收益 加压回撤 平均仓位 差值下界 差值上界 胜出窗口 双优窗口',rows)
    save('G防守滚动','版本 开始 结束 收益 回撤 收益差 回撤差',roll)
    save('G防守节点','版本 节点 股票 日期 动作 原因',cases)
    write('独立实验','G防守',[rows,cases,[int(q.sum()) for q in groups],roll])
if __name__=='__main__':run()
