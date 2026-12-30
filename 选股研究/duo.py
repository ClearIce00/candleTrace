"""离线三席实验。读取同一行情窗口，逐账户独立结转。"""
import gzip
import json
import subprocess
import sys
from cap_run import ROOT,HERE,Rows,TIMES,simulate
from cap_report import TAGS,EXTRA_DAY
from versions import market_ok
from windows_run import FIRST,LAST,windows

OUT=ROOT/'双策略'
PLANS={'原预算':{},**{str(n):dict(allocation=n) for n in (10,20,30)},
       '动态':dict(allocation=20,reduce=True),'相对强度':dict(relative_rank=True)}


def read(tag,folder=OUT):
    with gzip.open(folder/(tag+'.gz'),'rt',encoding='utf8') as f:
        return json.load(f)


def rerank(day,pool,ranks,fields):
    # 原始键为负证据数、绝对乖离、负成交额。只改S7内部，保留S8位置。
    from random import Random
    items=[r for r in pool if r[0]=='S7']
    if fields=='tie':
        Random('92/'+str(day)).shuffle(items)
        items.sort(key=lambda r:ranks[r[2]][:3])
    else:
        items.sort(key=lambda r:(tuple(ranks[r[2]][int(i)] for i in fields),r[2]))
    it=iter(items)
    return [next(it) if r[0]=='S7' else r for r in pool]


def ma_pass(key,rule):
    gap,slope,short,flow=key[3:7]
    return {'near':abs(gap)<=2,'above':gap>=0,'below':gap<0,'slope':slope>=1,
            'short':short>0,'dry':flow<1}[rule]


def part(a,b,prior,data=None,*,plans=None,folder=OUT):
    ranks={} if plans and any('rank_fields' in opt for opt in plans.get('S78',{}).values()) else None

    if b>=EXTRA_DAY:
        from live_feed import Tape
        from market_sync import load
        meta=load('模拟','行情'+b)
        if meta['count']!=48 or meta['prior']!=prior:raise ValueError('增量未完整')
        market={b:Tape(meta)}
        cash={(b,k):v for k,v in meta['actions'].items()}
        days=[[prior,[],''],[b,[],'收盘']]
        if b>EXTRA_DAY:
            item=load('模拟','选股'+prior)
            day,pool,phase=item['daily']
            if day!=prior:raise ValueError('选股日期不符')
            days[0]=[day,[x for x in pool if x[0] in ('S7','S8')] if market_ok('regime',item['breadth'],phase) else [],phase]
    else:
        if data is None:
            from reproduce import inputs
            data=inputs((a,b),True,ranks=ranks)
        market,_,daily,cash,factors,_,_=data
        days=[(d,[x for x in p if x[0] in ('S7','S8')] if market_ok('regime',factors[d][0],state) else [],state)
              for d,p,state in daily]
    breadth=({prior:item['breadth']} if b>EXTRA_DAY else {} if b==EXTRA_DAY
             else {d:factors[d][0] for d,_,_ in days})
    old=read(prior,folder) if prior else {}
    result={}
    for s in ('S7','S8','S78'):
        original=[(d,[x for x in p if x[0]==s or s=='S78'],state) for d,p,state in days]
        for label,options in (PLANS if plans is None else plans.get(s,{})).items():
            seq=original.copy()
            key=s+'-'+label
            ledger={}
            cfg=dict(options,three_only=True,audit=True,ledger=ledger,cooldown=5 if s=='S8' else 0)
            if options.get('audit_seats'):cfg['misses']=[]
            if options.get('breadth_cap'):
                cfg['breadth_cap']=breadth
            if options.get('ma93') and b<EXTRA_DAY:
                seq=[(d,[r for r in p if r[0]!='S7' or ma_pass(ranks[d][r[2]],options['ma93'])],state) for d,p,state in days]
            if options.get('rank_fields') and b<EXTRA_DAY:
                seq=[(d,rerank(d,p,ranks[d],options['rank_fields']),state) for d,p,state in days]
            if prior:
                cfg['resume']=old[key]['ledger']
                if seq[0][0]!=old[key]['next'][0]:raise ValueError('跨期断档')
                if b<=EXTRA_DAY:seq[0]=old[key]['next']
            fills,curve=Rows(),Rows()
            stats=simulate(s,seq,[],fills,curve,markets=market,actions=cash,config=cfg)
            for f in fills:
                _,day,t,k,side,_,qty,price,fee,_=f
                bar=market[day][k][TIMES.index(t)]
                if not bar[2]<=price<=bar[1]:raise ValueError('成交越界')
                f.append(round((price-bar[0])*(1 if side=='买' else -1)*qty,6))
            result[key]=dict(ledger=ledger,curve=curve,fills=fills,next=seq[-1])
            if label=='EntryPSize33' and ranks is not None and b<EXTRA_DAY:
                result[key]['ma93']={d:{r[2]:ranks[d][r[2]][3:7] for r in p if r[0]=='S7'} for d,p,_ in days}
            if 'misses' in cfg:result[key]['misses']=cfg['misses']
            print(b,key,stats,flush=True)
    folder.mkdir(exist_ok=True)
    with gzip.open(folder/(b+'.gz'),'wt',encoding='utf8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False)


if __name__=='__main__':
    if len(sys.argv)>1:
        part(*sys.argv[1:])
    else:
        prior=''
        periods=[*windows(FIRST,LAST),('2026-12-19',TAGS[-1])]
        if (HERE/'全市场'/'模拟'/('行情'+EXTRA_DAY+'.json.gz')).exists():
            periods.append((EXTRA_DAY,EXTRA_DAY))
        from cap_run import DEST
        if any(not (DEST/(b+'.gz')).exists() for _,b in periods):
            raise SystemExit('需要同区间三股基线，请先执行 py start.py --cap')
        for a,b in periods:
            subprocess.run([sys.executable,'-u',HERE/'duo.py',a,b,prior],check=True)
            prior=b
        from duo_report import build
        build(prior==EXTRA_DAY)
