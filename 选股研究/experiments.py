"""本地参数实验。原样本不变，在训练期选参数，之后才计算检验期。"""
from functools import lru_cache
from math import isfinite
from pathlib import Path
import hashlib,json,threading
from annual import prepare,OUT
from dashboard import evaluate,Rows
from backtest import RULE,ALL,simulate

LOCK=threading.Lock()
DIR=OUT/'实验记录'
FIELDS={'cap':(.1,100),'total':(.1,100),'risk':(.01,10),'stop':(.1,50),'target':(.1,100),
        'trail':(.1,50),'ttl':(1,120),'top':(0,5000),'theme':(-100,30),'slip':(0,2),
        'fee':(0,1),'dd':(.1,60),'daily':(.1,30)}
LABELS='单股上限% 总仓上限% 计划风险% 成本止损% 止盈% 回撤跟踪% 期限日 排名前N 题材下限% 滑点% 佣金% 回撤警戒% 单日亏损%'.split()

def defaults(s,route):
    v=list(RULE[route])
    if s=='G':v[:3]=[12,48,.45]
    return dict(zip(FIELDS,v+[0,-100,.1,.03,8 if s=='G' else 12,2 if s=='G' else 3]))

def schema():
    return {s:{k:defaults(s,k) for k in RULE if s=='G' or k==s or s=='S5' and k in ('高位','低位')} for s in ALL}

def validate(payload):
    if not isinstance(payload,dict):raise ValueError('配置须为对象')
    s,route=payload.get('strategy'),payload.get('route')
    if s not in ALL or route not in schema()[s]:raise ValueError('路线不属于该策略')
    params=payload.get('params')
    if not isinstance(params,dict) or params.keys()!=FIELDS.keys():raise ValueError('参数不完整')
    for key,(low,high) in FIELDS.items():
        v=params[key]
        if type(v) not in (int,float) or not low<=v<=high or not isfinite(v):
            raise ValueError(f'{key} 超出 {low} 至 {high}')
        if key in ('top','ttl') and int(v)!=v:raise ValueError('期限和排名必须为整数')
    if params['cap']>params['total']:raise ValueError('单股仓位超过总仓位')
    return s,route,{k:params[k] for k in FIELDS}

def options(s,route,p):
    cfg=dict(top=p['top'],theme=p['theme'],fee=p['fee']/100,dd=p['dd'],daily=p['daily'])
    if s=='G':cfg['gcap']=(p['cap'],p['total'],p['risk'])
    return dict(rules={**RULE,route:tuple(p[k] for k in list(FIELDS)[:7])},slip=p['slip']/100,config=cfg)

@lru_cache(maxsize=1)
def dataset(version):
    daily,market,actions,_=prepare()
    return daily,market,actions

def version():
    files=[Path(__file__).with_name(n+'.py') for n in ('experiments','backtest','annual','screeners','analysis','dashboard')]
    digest=hashlib.sha256()
    for p in files+[OUT/'annual.json.gz']:digest.update(p.read_bytes())
    cache=OUT.parent/'历史缓存'
    for f in sorted(cache.glob('*.json')):
        st=f.stat()
        digest.update(f'{f.name}:{st.st_size}:{st.st_mtime_ns}'.encode())
    return digest.hexdigest()[:16]

def execute(payload):
    s,route,p=validate(payload)
    scan=payload.get('scan',{})
    if not isinstance(scan,dict) or len(scan)>2:raise ValueError('最多同时扫描两个参数')
    cases=[p]
    for key,values in scan.items():
        if key not in FIELDS or not isinstance(values,list) or not 1<=len(values)<=9:raise ValueError('每轴须为1至9个数值')
        cases=[{**x,key:v} for x in cases for v in values]
        if len(cases)>16:raise ValueError('最多16组参数')
    for item in cases:validate(dict(strategy=s,route=route,params=item))
    ver=version()
    request=dict(strategy=s,route=route,params=p,scan=scan,version=ver)
    uid=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()[:16]
    file=DIR/(uid+'.json')
    if file.exists():return json.loads(file.read_text(encoding='utf8'))
    daily,mkt,actions=dataset(ver)
    n=len(daily)-1
    def test(item,lo,hi):
        stat=simulate(s,daily[lo:hi+1],(),Rows(),Rows(),markets=mkt,actions=actions,**options(s,route,item))
        return dict(begin=str(daily[lo+1][0]),end=str(daily[hi][0]),trades=stat[1],ret=stat[2],dd=stat[3],open=stat[4])
    split=int(n*.6)
    def train(lo,hi):
        samples=[test(item,lo,hi) for item in cases]
        eligible=[i for i,x in enumerate(samples) if x['trades']>=10]
        best=max(eligible,key=lambda i:samples[i]['ret']-samples[i]['dd']) if eligible else None
        return samples,best
    trained,best=train(0,split)
    chosen=cases[best] if best is not None else p
    valid=test(chosen,split,n)
    windows=[]
    for lo in range(0,n-119,40):
        _,index=train(lo,lo+80)
        windows.append(dict(index=index,result=test(cases[index] if index is not None else p,lo+80,lo+120)))
    stress=[dict(slip=v,result=test({**chosen,'slip':v},split,n)) for v in sorted({chosen['slip'],.2,.4})]
    run=evaluate(daily,mkt,actions,using=(s,),**options(s,route,chosen))
    account=run['accounts'][s]
    result=dict(id=uid,request=request,train=trained,best=best,cases=cases,chosen=chosen,valid=valid,
                windows=windows,stress=stress,account=account,rules=run['rules'],slip=run['slip'])
    DIR.mkdir(exist_ok=True)
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,default=str,ensure_ascii=False,allow_nan=False),encoding='utf8')
    tmp.replace(file)
    return result

