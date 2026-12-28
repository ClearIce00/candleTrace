"""同日等权对照，检查信号到成交的实际价差。"""
from research import *

def compare():
    measures={}
    for j,(_,p,_) in enumerate(daily[:-5]):
        q=m.refs[j:j+5]
        o,h,l,_,v,a=m.raw[j,:,0].T
        ok=(v>0)&(a>0)&(l>0)&(o>=l)&(o<=h)&(o<q[0,:,1]-.001)&(q[:,:,7]>0).all(0)&(q[:,:,5]>0).all(0)&(q[1:,:,0]>0).all(0)
        x=np.full(len(idx),np.nan)
        x[ok]=100*(q[0,ok,5]/o[ok]*np.prod(q[1:,ok,5]/q[1:,ok,0],axis=0)-1)
        valid=m.refs[j-1,:,6]>0 if j else np.array([first.get(k,[0]*7)[6] for k in idx],bool)
        ref=x[valid&ok].mean()
        for s,r,k,_ in p:
            if not ok[idx[k]]:continue
            for t in (3,5,10,20,0):
                if not t or r<=t:
                    measures.setdefault((s,t),{}).setdefault(j,[]).append((x[idx[k]],ref))
    rows=[]
    for (s,t),samples in measures.items():
        a=np.array([np.mean(v,axis=0) for v in samples.values()])
        rows.append([s,t or '全部',len(a),sum(map(len,samples.values())),*a.mean(0),np.mean(a[:,0]-a[:,1]),100*np.mean(a[:,0]>a[:,1])])
    save('同期','策略 上限 天数 股日 日等权 市场 超额 跑赢天数占比',rows)

def gaps():
    rows=[]
    for s,a in accounts.items():
        groups={}
        e=a['events']
        for t in a['deals']:
            z=e[t['sell']]
            sig=e[z['signal']]
            if sig['cause']=='账户回撤' or not sig.get('at'):continue
            j,l=days.index(sig['day']),days.index(z['day'])
            if any((d,t['code']) in corp for d in days[j+1:l+1]):continue
            lock=sig['position'].get('locked')==sig['day']
            g='当日冻结' if lock else '其他跨日' if l>j else '日内'
            groups.setdefault(g,[]).append((z['at']-sig['at'])*z['qty'])
        for g,v in groups.items():
            rows.append([s,g,len(v),sum(x<0 for x in v),sum(v),np.median(v)])
    save('成交等待','策略 类别 笔数 不利笔数 价差金额 中位金额',rows)

if __name__=='__main__':
    first=load('参考',daily[0][0])
    compare()
    gaps()
