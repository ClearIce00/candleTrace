"""五分钟采样，成交仅在已落盘的下一根有效柱模拟。"""
from live_quotes import scan,now,write,load,path,TZ
from datetime import datetime,timedelta
from market_sync import END
from paper import run,TIMES,seed,live_accounts
from collections import defaultdict
from statistics import fmean
from functools import lru_cache
from live_screen import publish_close,disclosures,preview
from concurrent.futures import ThreadPoolExecutor
import math,time,traceback

def minutes(t):return int(t[:2])*60+int(t[2:4])
ends=[minutes(t) for t in TIMES]
def slot(t):
    n=minutes(t)
    if 570<=n<690:return (n-570)//5
    if 780<=n<900:return 24+(n-780)//5
    if n in (690,900):return 23 if n==690 else 47

def session(t):
    n=t.hour*60+t.minute
    return t.weekday()<5 and (570<=n<=691 or 780<=n<=905)

def fresh(r,t):
    if r[1]!=str(t.date()) or r[8]<=0 or r[9]<=0:return False
    stamp=datetime.strptime(r[1]+r[2],'%Y-%m-%d%H%M%S').replace(tzinfo=TZ)
    return 0<r[12]<=r[3]<=r[11] and 0<r[4] and -2<=(t-stamp).total_seconds()<=90

def update(track,quotes,t):
    # 只使用快照增量。跨缺口不把旧成交补成新成交。
    close=track['count']
    seen=0
    for k,r in quotes.items():
        if not fresh(r,t):continue
        i=slot(r[2])
        if i is None or i<close:continue
        seen+=1
        stamp=r[2]
        c,p,o,h,l,v,a,turn,u,b=r[3:]
        prev=track['ticks'].get(k)
        if prev and stamp<=prev[0]:continue
        track['ticks'][k]=[stamp,v,a,t.timestamp()]
        if not prev:
            if i!=0 or minutes(stamp)>571:continue
            dv,da=v,a
            start=o
        else:
            dv,da=v-prev[1],a-prev[2]
            if t.timestamp()-prev[3]>95 and not (i==24 and slot(prev[0])==23):continue
            start=c
        if min(dv,da,start)<=0:continue
        data=track['open'].setdefault(str(i),{})
        bar=data.setdefault(k,[start,start,start,start,0,0,p,u,b])
        bar[1]=max(bar[1],c)
        bar[2]=min(bar[2],c)
        bar[3]=c
        bar[4]+=dv
        bar[5]+=round(da,2)
    return seen

@lru_cache(maxsize=1)
def sectors():
    return {r[1][3:]:r[3] for r in load('主行业','2026-12-01') if r[3]}

def sealbar(rows):
    groups=defaultdict(list)
    for k,r in rows.items():
        if k in sectors():groups[sectors()[k]].append(100*(r[3]/r[6]-1))
    avg={g:round(fmean(v),6) for g,v in groups.items() if len(v)>=2}
    return {k:[*r,avg.get(sectors().get(k))] for k,r in rows.items()}

def prior_seed(prior):
    return load('模拟','预热' if prior==END else '预热'+prior)

class Tape(dict):
    def __init__(self,meta):
        self.meta=meta
        self.bars=[load('模拟柱',meta['d']+'-'+t) for t in TIMES[:meta['count']]]
    def keys(self):return self.meta['refs'].keys()
    def __missing__(self,k):
        p,u,b,m,f=self.meta['refs'][k]
        seq=[]
        last=p
        for book in self.bars:
            r=book.get(k)
            if r:
                o,h,l,c,v,a,_,_,_,g=r
                last=c
            else:o=h=l=c=last;v=a=0;g=None
            seq.append((o,h,l,c,v,a,p,u,b,m,f,g if g is not None else math.nan))
        self[k]=seq
        return seq

def get(key,default=None):return load('模拟',key) if path('模拟',key).exists() else default

def refs(seed,quotes,d):
    out={}
    for k,r in quotes.items():
        if r[1]!=d or r[4]<=0:continue
        p=r[4]
        seq=seed['series'].get(k) or [p]
        out[k]=[p,r[11],r[12],fmean(seq[-5:])*p/seq[-1],fmean(seq[-20:])*p/seq[-1]]
    return out

def replay(timeline):
    # 从只增不改的已完成柱恢复，重启不会重复成交。
    checkpoint='日结'+timeline[-2] if len(timeline)>1 and path('日结'+timeline[-2],'账户').exists() else None
    # 旧日结可能没有新实验账户，缺失时从已完成的行情重放。
    if checkpoint and any(not path(checkpoint,s+'-'+v).exists() for s,v in live_accounts):
        checkpoint=None
    # 清仓检查点与历史日结分开，重放时不能重新带入原持仓。
    reset=get('空仓基准')
    if reset and reset in timeline:
        if timeline[-1]==reset:return get_state()
        if not checkpoint or timeline[-2]==reset:
            timeline=timeline[timeline.index(reset):]
            checkpoint='空仓'+reset
            if not path(checkpoint,'账户').exists():raise ValueError('空仓检查点不完整')
    prior=END
    if checkpoint:
        prior=checkpoint[2:]
        timeline=timeline[timeline.index(prior)+1:]
    items=[load('模拟','选股'+prior)]
    market={}
    corp={}
    limits={}
    for d in timeline:
        meta=load('模拟','行情'+d)
        if not meta['count']:break
        market[d]=Tape(meta)
        items.append(get('选股'+d,dict(daily=[d,[],'待收盘'],breadth=[0,0],strong=[])))
        limits[d]=meta['count']
        for k,val in meta['actions'].items():corp[d,k]=val
    if market:return run('盘中模拟',items,market,corp,limits,checkpoint)

def new_day(d,quotes,prior):
    values=refs(prior_seed(prior),quotes,d)
    if len(values)<.95*len(quotes):raise ValueError('今日昨收覆盖不足，暂停创建账户')
    actions={}
    warnings=[]
    try:
        for r in disclosures('RPT_SHAREBONUS_DET',f"(EX_DIVIDEND_DATE='{d}')"):
            if r.get('ASSIGN_PROGRESS')=='实施分配':
                actions[r['SECURITY_CODE']]=[(r.get('PRETAX_BONUS_RMB') or 0)/10,1+(r.get('BONUS_IT_RATIO') or 0)/10]
    except Exception as e:warnings.append('除权数据未核验 '+str(e)[:50])
    missing=[]
    prev=load('参考',prior) if prior==END else get('收盘'+prior,{})
    for k,r in prev.items():
        if k in values:continue
        p=r[5] if prior==END else r[3]
        div,ratio=actions.get(k,(0,1))
        p=(p-div)/ratio
        if p>0:
            values[k]=[p,p,p,p,p]
            missing.append(k)
    return dict(d=d,prior=prior,refs=values,missing=missing,count=0,actions=actions,warnings=warnings)

def consume(info,quotes,t):
    d=str(t.date())
    if info['day']!=d or info['same']<.95*info['expected']:return '非当日或覆盖不足，未撮合'
    timeline=get('交易日',[])
    if not timeline or timeline[-1]!=d:
        prior=timeline[-1] if timeline else END
        if d<=prior:return '历史快照，不交易'
        if not path('模拟','选股'+prior).exists():return '上一日缺收盘选股，暂停撮合'
        if any((datetime.fromisoformat(prior)+timedelta(days=i)).weekday()<5 for i in range(1,(t.date()-datetime.fromisoformat(prior).date()).days)):
            from history import query
            calendar=query('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,30,qfq')['data']['sh000001']['day']
            cal=[x[0] for x in calendar]
            if prior not in cal or cal[-1]<prior or any(prior<x<d for x in cal):
                return '缺少中间交易日，暂停使用过期名单'
        if sum(fresh(r,t) for r in quotes.values())<1000:return '新鲜报价不足，等待开市'
        meta=new_day(d,quotes,prior)
        write('模拟','行情'+d,meta)
        timeline.append(d)
        write('模拟','交易日',timeline)
    else:meta=load('模拟','行情'+d)
    track=get('采样'+d,dict(ticks={},open={},count=0))
    track['count']=meta['count']
    missing=set(meta.get('missing',[]))
    recovered={k:r for k,r in quotes.items() if r[1]==d and (k in missing or k not in meta['refs'])}
    if recovered:
        meta['refs'].update(refs(prior_seed(meta['prior']),recovered,d))
        meta['missing']=sorted(missing-recovered.keys())
    n=update(track,quotes,t)
    tick=t.hour*3600+t.minute*60+t.second
    while meta['count']<48 and tick>=ends[meta['count']]*60+8:
        i=meta['count']
        rows=track['open'].pop(str(i),{})
        write('模拟柱',d+'-'+TIMES[i],sealbar(rows))
        meta['count']+=1
    track['count']=meta['count']
    write('模拟','行情'+d,meta)
    write('模拟','采样'+d,track)
    state=get_state()
    if meta['count'] and (state is None or state['last']!=d or state['bars']<meta['count']):
        replay(timeline)
    if meta['count']==48 and not path('模拟','选股'+d).exists():
        if sum(r[1]==d and r[2]>='150000' for r in quotes.values())<.9*info['expected']:return '收盘报价未齐，等待复核'
        write('模拟','收盘'+d,quotes)
        publish_close(d,quotes,meta['prior'])
    return f"新鲜报价 {n} 只，完成 {meta['count']} 根采样柱 "+' '.join(meta['warnings'])

def get_state():
    return load('盘中模拟','账户') if path('盘中模拟','账户').exists() else None

def loop():
    # 多个页面服务共享同一账本，只有一个进程负责写入。
    import socket
    guard=socket.socket()
    try:
        guard.bind(('127.0.0.1',18773))
    except OSError:
        guard.close()
        return
    if not path('模拟','候选').exists():seed()
    if not path('模拟','预热').exists():
        from market_screen import screen
        screen(seed=True)
    first=True
    executor=ThreadPoolExecutor(1)
    job=None
    stamp=0
    while True:
        t=now()
        try:
            if first or session(t) or (get('状态',{}).get('same',0)==0 and not get('快照')):
                info,q=scan()
                t=now()
                msg=consume(info,q,t) if session(t) else '休市，仅展示最近快照'
                if info['day']==str(t.date()) and session(t) and t.hour<15 and t.timestamp()-stamp>=90 and (not job or job.done()):
                    meta=get('行情'+info['day'])
                    if meta and info['same']>=.95*info['expected']:
                        job=executor.submit(preview,info['day'],q,meta['prior'],t.strftime('%H:%M:%S'))
                        stamp=t.timestamp()
                first=False
            else:msg='休市，等待交易时段'
        except Exception as e:
            traceback.print_exc()
            msg='采集或模拟异常，重试中 '+str(e)[:100]
        if first or not session(t) or t.hour>=15:
            try:
                from paper_daily import catch_up
                catch_up()
            except Exception as exc:
                traceback.print_exc()
                msg+=' · 日报待重试 '+str(exc)[:90]
        try:
            from core_live import sync
            sync()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 核心观察待重试 '+str(exc)[:90]
        try:
            from core_live import sync_timing
            sync_timing()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 加仓观察待重试 '+str(exc)[:90]
        try:
            from core_live import sync_double
            sync_double()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 双柱观察待重试 '+str(exc)[:90]
        try:
            from core_live import sync_recovery
            sync_recovery()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 恢复观察待重试 '+str(exc)[:90]
        try:
            from core_live import sync_wide
            sync_wide()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 广度66待重试 '+str(exc)[:90]
        try:
            from core_live import sync_size
            sync_size()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 仓位33待重试 '+str(exc)[:90]
        try:
            from core_live import sync_both
            sync_both()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 双重恢复待重试 '+str(exc)[:90]
        try:
            from night import sync
            from night_trade import monitor
            monitor()
            sync()
        except Exception as exc:
            traceback.print_exc()
            msg+=' · 晚选待重试 '+str(exc)[:90]
        write('模拟','心跳',dict(time=now().isoformat(timespec='seconds'),message=msg))
        time.sleep(15 if session(now()) else 45)
if __name__=='__main__':loop()
