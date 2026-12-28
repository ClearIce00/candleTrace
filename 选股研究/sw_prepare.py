"""按区间还原申万一级，超过发布端数据截止日冻结，冲突剔除。"""
from previous_year import BASE,year,prepare,market,np,save,test,idx
from market_sync import write
from functools import lru_cache
from collections import defaultdict
intervals=[]
for f in (BASE/'申万历史').glob('*.SI.txt'):
    for line in f.read_text().splitlines():
        code,a,b=line.split()
        assert a<=b
        if code[:6] in idx:intervals.append((code[:6],a,b,f.name[:6]))
assert len(set(r[-1] for r in intervals))==31
audit=[]
@lru_cache(maxsize=2)
def groups(day):
    d=min('2026-09-30',day)
    out={}
    conflict=set()
    for k,a,b,g in intervals:
        if a<=d<=b:
            if k in out and out[k]!=g:conflict.add(k)
            out[k]=g
    for k in conflict:del out[k]
    audit.append([day,d,len(out),len(conflict)])
    return out
if __name__=='__main__':
    seq,credits=prepare(groups)
    assert np.array_equal(market.refs,np.load(BASE/f'扩年参考{year}.npy'),equal_nan=True)
    write('申万',str(year),[seq,[[d,k,*v] for (d,k),v in credits.items()]])
    save('申万覆盖'+str(year),'日期 成分截止 代码数 冲突',audit)
    print(year,len(intervals),audit[-1],sum(len(p) for _,p,_ in seq))
