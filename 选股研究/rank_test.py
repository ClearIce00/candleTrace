"""排名质量与完整账户分开计算。"""
from research import *

def ranks():
    results=[]
    for s in ALL:
        seq=[(d,[x for x in p if x[0]==s],phase) for d,p,phase in daily]
        sample=[]
        for j,(_,p,_) in enumerate(seq[:-1]):
            for _,r,k,_ in p:
                n=idx[k]
                o,h,l,c,v,a=m.raw[j,n,0]
                ret=None
                if v>0 and a>0 and 0<l<=o<=h and o<m.refs[j,n,1]-.001:
                    ret=forward(j,n,4,o)
                sample.append((j,r,ret))
        for top in (3,5,10,20,None):
            sub=[(d,[x for x in p if not top or x[1]<=top],phase) for d,p,phase in seq]
            selected=[(j,x) for j,r,x in sample if not top or r<=top]
            vals=[x for j,x in selected if x is not None]
            assert vals
            stats=replay(s,sub)
            if not top:assert list(stats)==accounts[s]['stats'][1:],(s,stats)
            results.append([s,top or '全部',len(selected),len(vals),len(set(j for j,x in selected if x is not None)),
                np.mean(vals),*np.percentile(vals,[10,50,90]),100*np.mean(np.array(vals)>0),*stats])
        save('排名','策略 上限 候选 有效 有效天数 五日均值 P10 中位 P90 正收益率 成交 收益 回撤 期末持仓',results)
        print('完成',s,flush=True)

if __name__=='__main__':ranks()
