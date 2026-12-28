"""按观察日读取公开涨停原因，不把封板时间当作题材首发时间。"""
from datetime import datetime,timezone,timedelta
import json,time,urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from snapshot import ROOT


def fetch(d):
    folder=ROOT/'题材'
    folder.mkdir(exist_ok=True,parents=True)
    path=folder/(d+'.json')
    if path.exists():
        return json.loads(path.read_text(encoding='utf8'))
    out={}
    try:
        for i in range(0,6000,50):
            data=f'a=HisDaBanList&c=HisHomeDingPan&Order=1&st=50&Index={i}&Is_st=1&PidType=4&Type=6&FilterMotherboard=0&Filter=0&FilterTIB=0&FilterGem=0&Day={d}&apiv=w45'
            x=json.load(urllib.request.urlopen('https://apphis.kaipanhong.com/w1/api/index.php',data.encode(),timeout=10))
            if x['errcode']!='0' or x['day']!=d:raise ValueError('接口错误或日期不符')
            for row in x['list']:
                k=row[0]
                if k in out or len(k)!=6:raise ValueError('股票代码重复或无效')
                if row[6] and str(datetime.fromtimestamp(int(row[6]),timezone(timedelta(hours=8))).date())!=d:
                    raise ValueError('封板日期不符')
                out[k]=[row[16],row[6]]
            time.sleep(.12)
            if len(x['list'])<50:break
        else:raise ValueError('未完整分页')
        if not out:raise ValueError('当日空数据')
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(out,ensure_ascii=False),encoding='utf8')
        tmp.replace(path)
        return out
    except Exception as exc:
        print('题材缺失',d,exc,flush=True)
        return {}


def timeline(dates,seals):
    with ThreadPoolExecutor(3) as pool:
        raw=list(pool.map(fetch,dates))
    history={}
    prev=Counter()
    weak=[]
    coverage=Counter()
    for j,(d,rows) in enumerate(zip(dates,raw)):
        tags={k:r[0].strip() for k,r in rows.items() if k in seals[d] and r[0] and r[0].strip() not in ('','其他','-','未知','无')}
        coverage['days']+=bool(tags)
        coverage['labels']+=len(tags)
        now=Counter(tags.values())
        history.update({k:(j,t) for k,t in tags.items()})
        weak.append({k for k,(i,t) in history.items() if j-i<20 and prev[t]>=3 and now[t]*2<=prev[t]} if tags and prev else None)
        prev=now
    return weak,dict(coverage)
