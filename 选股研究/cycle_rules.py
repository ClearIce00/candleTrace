"""仅使用信号柱及此前数据。"""
from math import isfinite
labels={'cyedge':'超行业两点','cyrise':'动态领涨','cyfail':'早期失效','cyhold':'领涨独立续持','cymood':'避开情绪退潮','cytag':'题材退潮 T+1','cylag':'题材退潮 T+5'}
def edge(b):
    return 100*(b[3]/b[6]-1)-b[11]
def leading(seq,i):
    return i>0 and all(b[4]>0 and b[11]>=0 for b in seq[i-1:i+1]) and edge(seq[i])>=edge(seq[i-1])>=2
def weak(seq,i):
    if not 1<=i<6:return False
    for j in (i-1,i):
        b=seq[j]
        if not b[4] or not edge(b)<0:return False
        if b[3]*sum(x[4] for x in seq[:j+1])>=sum(x[5] for x in seq[:j+1]):return False
    return True
def setup(v,periods=None):
    if v=='cyfail':return dict(early=True)
    if v=='cyhold':return dict(hold='sleader')
    def gate(d,k,i,bars,avg):
        if v=='cyedge':return edge(bars[i])>=2
        if v=='cyrise':return leading(bars,i)
        prior=periods[d]
        if v=='cymood':return prior[0]!='退潮'
        weak_codes=prior[2 if v=='cylag' else 1]
        return weak_codes is not None and k not in weak_codes
    return dict(entry_check=gate)
