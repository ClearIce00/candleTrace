"""验证原始模型、数据时点、参数边界、实验缓存和隔离。"""
from experiments import defaults,execute,schema,validate,version,DIR
from check_annual import load
import csv

if __name__=='__main__':
    baseline=load('annual')
    rows=[]
    for s,routes in schema().items():
        route='S7' if s=='G' else next(iter(routes))
        payload=dict(strategy=s,route=route,params=defaults(s,route))
        try:
            validate({**payload,'params':{**payload['params'],'stop':0}})
            raise AssertionError('应拒绝零止损')
        except ValueError:pass
        import json
        base=json.loads(json.dumps(execute(payload),default=str))
        account=baseline['accounts'][s]
        assert base['account']['stats']==account['stats']
        assert base['account']['curve']==account['curve']
        assert base['account']['events']==account['events']
        test=execute(dict(payload,scan={'stop':[3,5,7]}))
        assert test['train'][0]['end']<test['valid']['begin']
        assert len(test['windows'])==4
        assert execute(dict(payload,scan={'stop':[3,5,7]}))['id']==test['id']
        rows.append([s,route,test['id'],test['chosen']['stop'],test['valid']['ret'],test['valid']['dd'],test['valid']['trades'],test['stress'][-1]['result']['ret'],*[w['result']['ret'] for w in test['windows']]])
        print(rows[-1],flush=True)
    with (DIR/'时间切分与压力测试.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('策略 路线 实验编号 选定止损% 检验收益% 检验回撤% 检验成交数 滑点0.4%检验收益% 滚动1% 滚动2% 滚动3% 滚动4%'.split())
        w.writerows(rows)


