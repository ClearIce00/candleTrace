"""检查实验记录和撮合柱，原版逐笔核对。"""
from research import m,idx,days,load,accounts
from versions import variants
rows=load('独立实验','清单')
assert len(rows)==len({(s,v) for s,v,*_ in rows})==3*len(variants)-2
count=0
for s,v,title,n,r,dd,*rest in rows:
    a=load('独立实验',s+'-'+v)['accounts'][s]
    assert a['stats'][:4]==[s,n,r,dd]
    assert abs(a['curve'][-1][2]/10000-100-r)<.0001
    fills=[e for e in a['events'] if e.get('price')]
    assert len(fills)==n
    if v=='base':
        fields='day index code side qty price fee cause'.split()
        assert [[e[k] for k in fields] for e in fills]==[[e[k] for k in fields] for e in accounts[s]['events'] if e.get('price')]
    sold={}
    for e in fills:
        q=a['events'][e['signal']]
        assert q['kind']=='信号' and q['code']==e['code'] and q['checks'][0]==['独立实验',title]
        assert (q['day'],q['index'])<(e['day'],e['index'])
        j,nx=days.index(e['day']),idx[e['code']]
        bar=m.raw[j,nx,e['index']]
        assert bar[4]>0 and bar[5]>0 and bar[0]==e['at']
        if e['side']=='卖':sold[nx]=j
        if v=='cool' and e['cause']=='首次确认':assert days.index(q['day'])-sold.get(nx,-10)>5
        count+=1
print('核验通过',len(rows),count)
