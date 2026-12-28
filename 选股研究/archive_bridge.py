"""同一窗口重放。中间组仅替换每日候选及其市场状态。"""
from research import days,load,save,m,corp,simulate,Rows
from market_sync import write
import focus_lab as lab

def keys(seq):
    return {(d,x[2]) for d,p,_ in seq[:-1] for x in p}

def run():
    lab.factors_by_day=lab.factors()
    rows=[]
    for _,v,title,start,end,n,c,r,dd,_ in load('扩年','汇总2026'):
        old=load('扩年','候选'+v)
        new=lab.sequence('G',v)[days.index(start):days.index(end)+2]
        assert [x[0] for x in old]==[x[0] for x in new]
        assert new[1][0]==start and new[-1][0]==end
        a,b=keys(old),keys(new)
        assert len(a)==n
        stats=[]
        for label,seq in [('中间',old),('近期',new)]:
            curve,fills=Rows(),Rows()
            _,count,ret,draw,_=simulate('G',seq,[],fills,curve,markets=m,actions=corp,config=lab.trial_config(v))
            assert len(fills)==count and len(curve)==len(seq)-1
            assert abs(curve[-1][2]/10000-100-ret)<.0001
            save('同期'+label+v,'策略 日期 柱末时刻 代码 方向 路线 数量 价格 费用 原因',fills)
            stats.extend([count,ret,draw])
        rows.append([title,n,len(b),len(a&b),c,r,dd,*stats])
        print(rows[-1],flush=True)
    assert len(rows)==6
    save('同期口径对照','版本 旧候选 新候选 交集 旧成交 旧收益 旧回撤 中间成交 中间收益 中间回撤 新成交 新收益 新回撤',rows)
    write('扩年','同期',rows)
if __name__=='__main__':run()
