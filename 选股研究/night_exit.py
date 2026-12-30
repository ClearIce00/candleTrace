"""早十与前日名单尾盘建仓的配对实验，复用同一成交引擎。"""
from collections import defaultdict
from night_eval import source,metrics,recover,account,advance,HERE
import json

RULES=('定时','竞价代理','开盘','续持')


def run(days):
    models={}
    for tail in (False,True):
        logs={k:[] for k in (*RULES,'滚动')}
        states={k:account() for k in logs}
        pending={k:{} for k in logs}
        trades=defaultdict(list)
        folds={}
        for j,d in enumerate(days[1:],1):
            prior=days[j-1]
            date=d['day']
            year=int(date[:4])
            if year>=2024 and year not in folds:
                # 无真实竞价撮合量，代理结果不参加选型。
                train={k:metrics([r for r in logs[k] if year-2<=int(r['d'][:4])<year])
                       for k in RULES if k!='竞价代理'}
                folds[year]=max(train,key=lambda k:train[k]['ret']-train[k]['dd'])
            for key,state in states.items():
                if key=='滚动' and year<2024:continue
                rule=folds[year] if key=='滚动' else key
                start=state['nav']
                for k,p in state['book'].items():
                    if k not in d['bars'] and p['entry']<days[max(0,j-5)]['day']:recover(d,k,p)
                    if k not in d['bars']:continue
                    trade=pending[key][k]
                    if 'gap' in trade:continue
                    div,ratio=d['actions'].get(k,(0,1))
                    seq=d['bars'][k][1]
                    if not seq[0][4]:continue
                    trade['gap']=round(p['qty']*(ratio*seq[0][0]+div-p['last']),2)
                    trade['openDay']=date
                advance(state,prior,d,'早十',tail=tail,exit_rule=rule)
                for e in state['events']:
                    _,t,k,side,price,qty,reason,net=e
                    if side=='买':
                        p=state['book'][k]
                        pending[key][k]=dict(k=k,entry=date,time=t,cost=p['cost'],
                            intra=round(p['last']*qty-p['cost'],2))
                    else:
                        trade=pending[key].pop(k)
                        trade.update(end=date,net=net)
                        if trade.get('openDay')==date:
                            trade['exit']=round(net-trade['intra']-trade['gap'],2)
                        trades[key].append(trade)
                logs[key].append(dict(d=date,start=start,nav=state['nav'],events=state['events'],test=[],missing=0))
        for key,log in logs.items():
            losses=[t for t in trades[key] if t['net']<0]
            full=[t for t in losses if 'exit' in t]
            totals=[round(sum(t[field] for t in full),2) for field in ('intra','gap','exit','net')]
            models[('尾盘' if tail else '早十')+key]=dict(total=metrics(log),
                recent=metrics([r for r in log if r['d']>='2024']),
                annual={y:metrics([r for r in log if r['d'].startswith(y)]) for y in sorted({r['d'][:4] for r in log})},
                loss=len(losses),parts=totals,complete=len(full),folds=folds if key=='滚动' else {},
                events=[e for r in log for e in r['events']],trades=trades[key])
    return models


if __name__=='__main__':
    results=run(source())
    for k,v in results.items():
        print(k,*(v['total'][n] for n in ('ret','dd','sells')),v['loss'],v['complete'],v['parts'],v['folds'])
    (HERE.parent/'docs/night_exit.json').write_text(json.dumps(results,ensure_ascii=False,allow_nan=False),'utf8')
