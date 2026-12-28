"""检查分日证据覆盖，独立验证已核对的单笔合同。"""
from research import *
from market_run import BASE
import duckdb
from screeners import select
from datetime import date

def audit():
    records=[]
    for j,d in enumerate(days):
        board=load('涨停',d)
        labels=load('标签',d)
        q=m.refs[j]
        valid=q[:,6]>0
        up={k for k,n in idx.items() if valid[n] and q[n,5]==q[n,1]}
        hit=up&board.keys()
        records.append([d,int(valid.sum()),len(labels),len(up),len(hit),sum(bool(board[k][3]) for k in hit),sum(board[k][1] is not None for k in hit)])
    save('证据覆盖','日期 有效股 有题材 涨停 有池记录 有原因 有开板数',records)
    print(np.sum(np.array(records)[:,1:].astype(int),axis=0))
    snap='2026-11-20'
    labels=load('标签',snap)
    pool=duckdb.sql('select stock_code,concept_name from read_parquet(?) where as_of=?',params=[str(BASE/'base/stock_concept.parquet'),snap]).fetchall()
    names={k for k,g in pool}
    print('快照',len(pool),len(names),len(labels),len(names&labels.keys()),len({k for k,g in pool if g in labels.get(k,[])}))
    index=load('统计','公告索引')
    code,ann,avail,title,url=index['1225482421']
    assert (code,ann,avail)==('300757','2026-08-19','2026-08-20')
    hist=[]
    seq=[]
    for j,d in enumerate(days):
        if d<avail:continue
        if len(hist)==6:break
        ref,u,_,_,_,c,valid,_=m.refs[j,idx[code]]
        assert valid
        amount=load('沪深京',d)[code][4]
        hist.append((date.fromisoformat(d),{code:dict(c=c,h=c,a=amount,z=int(c==u),g=[],main=False,v=None,t=None,o=None,evidence=[],event='已生效订单11.50%' if d==avail else None)}))
        if len(hist)>1:
            picks,_=select([({},{}),*hist])
            seq.append([code,ann,avail,d,100*(c/ref-1),amount/hist[-2][1][code]['a'],any(x[0]=='S8' for x in picks),url])
    save('合同验证','代码 公告日 可用日 确认日 涨幅 额比 通过 原件',seq)
    passed={r[3] for r in seq if r[6]}
    solo=[]
    augmented=[]
    for d,p,phase in daily:
        base=[x for x in p if x[0]=='S8']
        extra=[]
        if d in passed and not any(x[2]==code for x in base):
            extra=[('S8',len(base)+1,code,'订单核验')]
        solo.append((d,extra,phase))
        augmented.append((d,base+extra,phase))
    fills=Rows()
    print(simulate('S8',solo,[],fills,Rows(),markets=m,actions=corp))
    save('单例成交','策略 日期 时刻 代码 方向 路线 股数 价格 税费 理由',fills)
    print('仅追加单例',replay('S8',augmented))
    print('公告',len(index),[r[3] for r in seq if r[6]])
if __name__=='__main__':audit()
