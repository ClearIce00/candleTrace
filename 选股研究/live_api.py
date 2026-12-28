"""本地只读行情和账户查询，来源严格区分。"""
from live_feed import get,get_state,Tape,session,now
from market_sync import path,load,dates
from paper import live_accounts as accounts,TIMES
from functools import lru_cache
from datetime import datetime
import re,json

@lru_cache(maxsize=1)
def history_bars():
    from collections import defaultdict
    out=defaultdict(list)
    for d in dates[-60:]:
        for k,x in load('沪深京',d).items():
            out[k].append([d,*[v/100 for v in x[:4]],x[5]])
    return out

def current_bars(k):
    result={}
    for d in get('交易日',[]):
        meta=load('模拟','行情'+d)
        if k in meta['refs'] and meta['count']:
            result[d]=[r[:7] for r in Tape(meta)[k]]
    return result

def snapshot():
    raw=load('模拟','快照')
    status=load('模拟','状态')
    q=raw['quotes']
    d=raw['info']['day']
    t=now()
    active=session(t)
    heart=get('心跳',{})
    age=(t-datetime.fromisoformat(raw['info']['end'])).total_seconds()
    healthy=active and d==str(t.date()) and age<90 and status['same']>=.95*status['expected'] and status['day']==d
    state='采集中' if healthy else '延迟或尚无当日行情' if active else '休市快照'
    if not heart or (t-datetime.fromisoformat(heart['time'])).total_seconds()>150:
        state='监控心跳超时，当前仅展示缓存'
    good=[r for r in q.values() if r[1]==d and r[8]>0]
    return dict(info=raw['info'],state=state,status=status,heartbeat=heart,age=round(age),
                up=sum(r[3]>r[4] for r in good),down=sum(r[3]<r[4] for r in good),
                limit=sum(r[3]==r[11] for r in good),quotes=q)

def response(url):
    if url=='/stream':data=snapshot()
    elif url=='/stream/watch':
        data=load('模拟','候选')
        from paper import labels,candidates
        if len(data['watch'])!=len(accounts):data['watch']=candidates(load('模拟','选股'+data['day']))
        data['versions']=labels
        preview=get('预选')
        if preview and preview['day']==str(now().date()) and preview['day']>data['day']:data['preview']=preview
    elif re.fullmatch('/stream/[0-9]{6}',url):
        k=url[-6:]
        daily=history_bars().get(k,[]).copy()
        for d in get('交易日',[]):
            r=get('收盘'+d,{}).get(k)
            if r and r[1]==d and r[8]:daily.append([d,r[5],r[6],r[7],r[3],r[8]])
        today=str(now().date())
        current=get('采样'+today,{})
        pending=[[TIMES[int(i)],*r[k][:6]] for i,r in current.get('open',{}).items() if k in r]
        data=dict(daily=daily,intraday=current_bars(k),pending=pending)
    else:
        mode=url.split('/')[2]
        group={'demo':'模拟回放','live':'盘中模拟'}[mode]
        if url=='/paper/'+mode:
            if not path(group,'账户').exists():data=dict(rows=[],watch={})
            else:return path(group,'账户').read_bytes()
        else:
            key=url.split('/')[3]
            if key.isdigit() and len(key)==6:
                if mode=='live':data=current_bars(key)
                else:
                    from market_run import Market,days,idx
                    market=Market()
                    data={d:[r[:7] for r in market[d][key]] for d in load(group,'账户')['dates'] if market.refs[days.index(d),idx[key],0]>0}
            elif key in {s+'-'+v for s,v in accounts}:
                return path(group,key).read_bytes()
            else:raise ValueError('未知模拟账户')
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
