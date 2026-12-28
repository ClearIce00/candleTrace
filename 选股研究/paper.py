"""本地模拟账户。相同的已完成行情前缀重放得到同一账本，不发送外部委托。"""
from market_run import load,write,path,idx,dates,days,Market,actions,evaluate,ALL,np
from backtest import CASH,RULE,TIMES
from functools import lru_cache
import json
from collections import Counter

# 版本表取自实验配置，避免重复设置交易参数。
from versions import configs,holds,variants,layers,market_ok,gtests
# 仅注册已经指定的独立模拟版本，不改变其他账户的持仓。
gtests=dict(gtests,chief='领涨双确认')
configs['chief']=dict(configs['sizeclimate'],hold='chief')
accounts=[(s,'base') for s in ALL]+[(s,v) for s in ('S7','S8','G') for v in [*variants,*holds] if v!='base' and (v!='order' or s=='S8')]
accounts.extend(('G',v) for v in gtests)
labels={**variants,**holds,**{v:'G 回踩 · '+name for v,name in gtests.items()}}
from quality import plans
experiments={v:(s,title,gate,cfg) for s,v,title,gate,cfg in plans() if v in ('quality','rebuild','core')}
experiments['pulse']=('G','大盘联动 · 上涨至少3000家才允许新买','base',{})
labels.update({v:x[1] for v,x in experiments.items()})


def opening_gate(book,total):
    up=sum(r[3]>r[6] for r in book.values())
    down=sum(r[3]<r[6] for r in book.values())
    return [up,down,len(book),len(book)>=.95*total and up>=3000]


def watch(s,v,item):
    d,p,phase=item['daily']
    pool=[x for x in p if x[0]==s]
    if v in experiments:v=experiments[v][2]
    if not market_ok('sizeclimate' if v=='chief' else v,item['breadth'],phase,item.get('median')):pool=[]
    factor=layers.get(v,v)
    if factor in ('strength','reverse'):
        allowed=set(item['strong'] if factor=='strength' else item.get('reverse',[]))
        pool=[x for x in pool if x[2] in allowed]
    if v=='order' and d=='2026-08-26' and all(x[2]!='300757' for x in pool):
        pool.append([s,len(pool)+1,'300757','已核验订单 11.50%'])
    return d,pool,phase

live_accounts=accounts+[(s,v) for v,(s,_,_,_) in experiments.items()]


def candidates(item):
    return {s+'-'+v:watch(s,v,item)[1] for s,v in live_accounts}

def options(v):
    rules=RULE if v!='trail' else {k:(*a[:5],a[5]*.75,a[6]) for k,a in RULE.items()}
    return rules,dict(configs.get(v,{}))

def run(group,items,market,corp,limits,checkpoint=None):
    summary=[]
    latest=items[-1]['daily'][0]
    live=group=='盘中模拟' and isinstance(market,dict) and all(hasattr(t,'bars') for t in market.values())
    signals=[]
    changes={}
    pulse={}
    if live:
        for d,tape in market.items():
            for i,book in enumerate(tape.bars):
                pulse[d,i]=opening_gate(book,len(tape.meta['refs']))
    for s,v in (live_accounts if live else accounts):
        seq=[watch(s,v,item) for item in items]
        rules,cfg=options(v)
        if v in experiments:
            cfg=dict(experiments[v][3],audit=True)
            if v=='pulse':cfg['pulse']=pulse
        ledger={}
        cfg.update(bars=limits,ledger=ledger,three_only=live)
        if cfg.get('bear'):cfg['medians']={t['daily'][0]:t.get('median') for t in items}
        key=s+'-'+v
        if checkpoint:
            prev=load(checkpoint,key)
            history=prev['accounts'][s]
            if history['curve'][-1][1]!=seq[0][0]:raise ValueError("日结日期不符")
            cfg.update(resume=prev['ledger'],history=history)
        result=evaluate(seq,market,corp,rules=rules,using=[s],config=cfg,compact=True)
        a=result['accounts'][s]
        if live:
            prev=a['curve'][-2][2] if len(a['curve'])>1 else CASH
            changes[key]=100*(a['curve'][-1][2]/prev-1)
        codes=set(ledger['held'])
        selected={item['daily'][0]:item for item in items}
        for event_id,e in enumerate(a['events']):
            codes.add(e['code'])
            if live and e['day']==latest and e['kind']=='信号':
                signals.append([e['index'],key,e['code'],e['side'],e['cause'],e['route'],event_id])
                if v=='pulse' and e['side']=='买':
                    up,down,n,_=pulse[latest,e['index']]
                    e['checks'].append(['上涨 / 下跌 / 有效',f'{up} / {down} / {n}'])
            if v in gtests and e['kind']=='信号' and e['cause']=='首次确认' and e['day']>seq[0][0]:
                item=selected[e['selected']]
                x,y=item['breadth']
                e['checks'].append(['前日 / 选股日',f'{x:.2%} / {y:.2%} · 非退潮'])
                if cfg['climate']:e['checks'].append(['五日涨幅中位数',f"{item['median']:.4f}% > 0%"])
                i=e['index']
                q=market[e['day']][e['code']]
                e['checks'].append(['前收 / 最低 / 均价 / 收盘',' / '.join(f'{z:.2f}' for z in (q[i-1][3],q[i][2],e['avg'],q[i][3]))])
            if e['kind'] in ('信号','续持') and e['day']>seq[0][0]:e['checks'].insert(0,['模拟规则',labels[v]])
        a['pool']=sorted(codes)
        prices={}
        for k in codes:
            if checkpoint and k not in market[latest].keys():
                prices[k]=prev['prices'][k]
                continue
            last=market[latest][k][limits.get(latest,48)-1]
            prices[k]={'last':last[:7]}
        result.update(annual=True,trial=True,variant=labels[v],ledger=ledger,prices=prices,paper=group,completed=limits.get(latest,48))
        json.dumps(result,allow_nan=False)
        write(group,key,result)
        if group=='盘中模拟' and limits.get(latest,48)==48:write('日结'+latest,key,result)
        events=[e for e in a['events'] if e['kind'] in ('信号','成交','续持')]
        summary.append([key,labels[v],len(seq[-2][1]),a['stats'],a['curve'][-1],len(ledger['pending']),
                        [[e['day'],e['index'],e['code'],e['side'],e['cause'],e.get('price'),e['kind']] for e in events[-10:][::-1]]])
    state=dict(rows=summary,watch=candidates(items[-2]),first=a['curve'][0][1],last=latest,bars=limits.get(latest,48),dates=[x[1] for x in a['curve']])
    if live:
        state.update(changes=changes,signals=sorted(signals,reverse=True),pulse=pulse.get((latest,state['bars']-1)))
    if group=='盘中模拟' and state['bars']==48:write('日结'+latest,'账户',state)
    write(group,'账户',state)
    return state

def seed():
    d,p,phase=load('统计','候选')[-1]
    q=[load('参考',t) for t in dates[-5:]]
    breadth=[]
    for snap in q[-2:]:
        eligible=[v for v in snap.values() if v[6] and v[7]]
        breadth.append(sum(x[5]>x[0] for x in eligible)/len(eligible))
    values={k:float(np.prod([r[k][5]/r[k][0] for r in q])) for k in q[-1] if all(k in r and r[k][6] and r[k][7] for r in q)}
    median=np.median(list(values.values()))
    item=dict(daily=[d,p,phase],breadth=breadth,median=float(100*(median-1)),strong=[k for k,x in values.items() if x>median],reverse=[k for k,x in values.items() if x<=median])
    write('模拟','选股'+d,item)
    if not path('模拟','候选').exists() or load('模拟','候选')['day']<=d:
        write('模拟','候选',dict(day=d,phase=phase,watch=candidates(item),breadth=breadth))
    return item

def replay():
    from focus_lab import factors
    fs=factors()
    items=[]
    for d,p,phase in load('统计','候选'):
        if '2026-10-15'<=d<='2026-10-30':
            prev,up,r,mid=fs[d]
            items.append(dict(daily=[d,p,phase],breadth=[prev,up],median=float(mid),strong=[k for k,n in idx.items() if r[n]>mid],reverse=[k for k,n in idx.items() if r[n]<=mid]))
    state=run('模拟回放',items,Market(),actions(),{})
    print(len(state['rows']),sum(x[3][1] for x in state['rows']))
if __name__=='__main__':
    seed()
    replay()
