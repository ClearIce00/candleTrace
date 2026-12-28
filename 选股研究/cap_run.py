"""独立的限仓实验。两侧各自继承上一段的资金、持仓和待处理指令。"""
import gzip
import json
import sys
import subprocess
from snapshot import HERE,ROOT
from backtest import ALL,RULE,TIMES,simulate
from versions import configs,gtests,variants,holds,screen
from quality import plans

DEST=ROOT/'三股对照'
EXTRA={v:(s,t,g,c) for s,v,t,g,c in plans() if v in ('quality','core','rebuild')}
EXTRA['pulse']=('G','大盘联动','base',{})


def jobs():
    for s in ALL:
        yield s,'base','原版'
        if s in ('S7','S8','G'):
            for v,title in {**variants,**holds}.items():
                if v!='base' and (v!='order' or s=='S8'):yield s,v,title
        if s=='G':
            for v,title in gtests.items():
                if v not in ('quarter','stairs'):yield s,v,title
            if 'chief' not in gtests:yield s,'chief','领涨双确认'
        for v,(name,title,_,_) in EXTRA.items():
            if name==s:yield s,v,title


def pulses(m):
    import numpy as np
    data={}
    for j,d in enumerate(m.days[6:],6):
        ref=m.refs[j,:,0:1]
        bars=m.raw[j]
        traded=(ref>0)&(bars[:,:,4]>0)
        up=(traded&(bars[:,:,3]>ref)).sum(0)
        down=(traded&(bars[:,:,3]<ref)).sum(0)
        total=int((ref>0).sum())
        for i,n in enumerate(traded.sum(0)):
            data[d,i]=[int(up[i]),int(down[i]),int(n),bool(n>=.95*total and up[i]>=3000)]
    return data


class Rows(list):
    def writerow(self,row):
        self.append(row)


def pair(key,seq,market,cash,options,prev):
    s,v=key.split('-')
    rules=RULE if v!='trail' else {k:(*a[:5],a[5]*.75,a[6]) for k,a in RULE.items()}
    out=[]
    for limited in (False,True):
        ledger={}
        cfg=dict(options,audit=True,three_only=limited,ledger=ledger)
        if prev:cfg['resume']=prev[int(limited)]['ledger']
        fills,curve=Rows(),Rows()
        stats=simulate(s,seq,[],fills,curve,markets=market,actions=cash,rules=rules,config=cfg)
        for row in fills:
            _,day,t,k,side,_,qty,price,fee,_=row
            bar=market[day][k][TIMES.index(t)]
            if not bar[2]<=price<=bar[1]:raise ValueError('成交越界')
            row.append(round((price-bar[0])*(1 if side=='买' else -1)*qty,6))
        if limited and max(x[4] for x in curve)>3:raise ValueError('限仓超标')
        out.append(dict(ledger=ledger,curve=curve,fills=fills,stats=stats))
    return out


def read(tag):
    with gzip.open(DEST/(tag+'.gz'),'rt',encoding='utf8') as f:return json.load(f)


def store(tag,records):
    temp=DEST/(tag+'.tmp')
    with gzip.open(temp,'wt',encoding='utf8',compresslevel=1) as f:
        json.dump(records,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    temp.replace(DEST/(tag+'.gz'))


def part(a,b,prior):
    from reproduce import inputs
    market,idx,daily,cash,factors,_,stats=inputs((a,b),True)
    old=read(prior) if prior else {}
    pulse=pulses(market)
    result={}
    for s,v,title in jobs():
        if v=='base':market.__getitem__.cache_clear()
        key=s+'-'+v
        prev=old.get(key)
        gate,cfg=v,dict(configs.get(v,{}))
        if v in EXTRA:
            gate,settings=EXTRA[v][2:]
            cfg=dict(settings)
        if v=='pulse':cfg['pulse']=pulse
        if cfg.get('bear'):cfg['medians']={d:r[-1] for d,r in factors.items()}
        seq=[]
        for d,p,state in daily:
            breadth,r,median=factors[d]
            pool=screen([x for x in p if x[0]==s],gate,breadth,state,r,median,idx)
            if v=='order' and d=='2026-08-26' and not any(x[2]=='300757' for x in pool):
                pool.append([s,len(pool)+1,'300757','订单单例'])
            seq.append((d,pool,state))
        if prev:
            if prev['next'][0]!=seq[0][0]:raise ValueError('断档')
            seq[0]=prev['next']
        arms=pair(key,seq,market,cash,cfg,prev and prev['arms'])
        result[key]=dict(title=title,arms=arms,next=seq[-1],median=factors[seq[-1][0]][-1])
        print(b,key,*(x['stats'][2] for x in arms),flush=True)
    if len(result)!=79:raise ValueError('策略数量错误')
    store(b,result)


def run():
    from windows_run import FIRST,LAST,windows
    DEST.mkdir(parents=True,exist_ok=True)
    prior=''
    rebuild='--refresh' in sys.argv
    here=HERE/'cap_run.py'
    for a,b in [*windows(FIRST,LAST),('2026-12-19','2026-12-25')]:
        dest=DEST/(b+'.gz')
        if rebuild or not dest.exists() or (prior and (DEST/(prior+'.gz')).stat().st_mtime_ns>dest.stat().st_mtime_ns):
            subprocess.run([sys.executable,'-u',here,'part',a,b,prior],check=True,cwd=HERE)
            rebuild=True
        prior=b


if __name__=='__main__':
    if sys.argv[1:2]==['part']:part(*sys.argv[2:])
    else:
        run()
        from cap_report import build,append_sample
        build(append_sample())
