"""近期口径复算及成交对账。保持原年度样本、模拟账户和版本库不变。"""
from exit_trials import trials,configs
import focus_lab as lab
from research import load,save,m,idx,corp,days,np
from market_sync import write
from dashboard import evaluate
lab.factors_by_day=lab.factors()
rows=[]
for v,title in {'sizeclimate':'仓位＋市场','atrstop':'五分钟ATR','front':'行业领涨续持',**trials}.items():
    seq=lab.sequence('G',v)
    assert seq==lab.sequence('G','sizeclimate')
    result=evaluate(seq,m,corp,using=['G'],config=configs[v],compact=True)
    a=result['accounts']['G']
    if v not in trials:assert list(a['stats'])==load('独立实验','G-'+v)['accounts']['G']['stats']
    lab.explain(a,'G',seq)
    buys={}
    for e in a['events']:
        if e['kind'] in ('信号','续持'):e['checks'].insert(0,['近期独立验证',title])
        if e['kind']!='成交':continue
        s=a['events'][e['signal']]
        assert (s['day'],s['index'])<(e['day'],e['index'])
        k=e['code']
        bar=m.raw[days.index(e['day']),idx[k],e['index']]
        assert bar[4]>0 and bar[0]==e['at']
        if e['side']=='买':buys[k]=e['day']
        else:assert buys[k]<e['day']
    nav=np.array([1e6]+[r[2] for r in a['curve']])
    assert abs(nav[-1]/1e4-100-a['stats'][2])<.0001 and abs(100*(1-nav/np.maximum.accumulate(nav)).max()-a['stats'][3])<.0001
    prices={k:{'last':m[days[int(np.nonzero(m.refs[:,idx[k],0]>0)[0][-1])]][k][-1][:7]} for k in set(e['code'] for e in a['events'])}
    result.update(annual=True,trial=True,gonly=True,recent=True,prices=prices,names=load('统计','代码'),variant=title)
    write('扩年','2026-recent'+v,result)
    rows.append([v,title,*a['stats'][1:]])
    print(rows[-1],flush=True)
save('近期退出验证','版本 名称 成交 净收益 回撤 持仓',rows)
write('扩年','2026-research',rows)
