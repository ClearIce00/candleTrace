"""旧期独立读取，禁止借用新年度的行情。"""
from market_run import load,BASE,idx,np,Session
from types import SimpleNamespace
from functools import lru_cache

@lru_cache(maxsize=4)
def archive(year):
    dates=[d for d,_,_ in load('扩年',year)[0][1:]]
    raw=np.load(BASE/('历史留出.npy' if year=='2025' else f'历史留出{year}.npy'),mmap_mode='r')
    refs=np.load(BASE/f'扩年参考{year}.npy',mmap_mode='r')
    assert len(dates)==len(raw)==len(refs)
    return dates,SimpleNamespace(raw=raw,refs=refs,themes=np.broadcast_to(np.nan,raw.shape[:3]))

def chart(year,k):
    dates,m=archive(year)
    n=idx[k]
    return {d:[r[:7] for r in Session(m,j)[k]] for j,d in enumerate(dates)
            if j>=5 and m.refs[j,n,7]>0 and m.raw[j,n,:,4].any()}

