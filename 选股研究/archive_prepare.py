"""按已发布行业冻结分组，生成旧期候选。"""
from previous_year import prepare,market,year,BASE,np,test
from market_sync import write
import pymupdf,re

def sectors():
    groups={}
    with pymupdf.open(BASE/'证监会202109.pdf') as doc:
        for page in doc:
            group=None
            for s in page.get_text().splitlines():
                s=s.strip()
                if re.fullmatch(r'\d{2}',s):group=s
                if re.fullmatch(r'\d{6}',s):
                    assert group and s not in groups,(page.number,s)
                    groups[s]=group
    assert len(groups)==4492
    return groups

if __name__=='__main__':
    group=sectors()
    print(year,len(group),len(set(group.values())),len(test))
    seq,cash=prepare(group)
    np.save(BASE/f'扩年参考{year}.npy',market.refs)
    write('扩年',str(year),[seq,[[d,k,*x] for (d,k),x in cash.items()]])
    print(year,'候选',sum(len(p) for _,p,_ in seq))

