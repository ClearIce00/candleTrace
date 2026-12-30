"""晚选收盘补充数据。逐字段核对证券、交易日、收盘价，缺报不估算主力。"""
import json
from concurrent.futures import ThreadPoolExecutor
from math import isfinite
from urllib.request import urlopen
from live_quotes import symbol,now
from market_sync import path,load,write

from pathlib import Path
import csv
from functools import lru_cache


@lru_cache(maxsize=1)
def public_records():
    with Path(__file__).with_suffix('.csv').open(encoding='utf8') as f:
        return {(r['日期'],r['代码']):r for r in csv.DictReader(f)}


def published(d,k,c):
    row=public_records().get((d,k))
    if row and abs(float(row['收盘'])-c)<.005 and ('RB'+d.replace('-','')) in row['报道']:
        return dict(main=float(row['主力净额元']),ratio=float(row['净占比']),source='证券之星',url=row['报道'])
    return {}


GROUP='晚选分时'
pool=ThreadPoolExecutor(3)
jobs={}


def quote(k,d,c):
    code=symbol(k)
    with urlopen('https://web.ifzq.gtimg.cn/appstock/app/minute/query?code='+code,timeout=6) as f:
        info=json.load(f)['data'][code]['data']
    if str(info['date'])!=d.replace('-',''):raise ValueError('腾讯日期不符')
    rows=[]
    vol=amt=0
    for row in info['data']:
        t,p,v,a=row.split()[:4]
        if not ('0930'<=t<='1130' or '1300'<=t<='1500'):continue
        p,v,a=float(p),float(v)*100,float(a)
        if not all(map(isfinite,(p,v,a))) or p<=0 or v<vol or a<amt or (rows and t<=rows[-1][0]):
            raise ValueError('分时累计量价异常')
        if v:rows.append([t,p,round(a/v,4),v-vol])
        vol,amt=v,a
    if len(rows)<230 or rows[-1][0]!='1500' or abs(rows[-1][1]-c)>.005:
        raise ValueError('分时不完整或收盘不符')
    return rows


def flow(k,d,c):
    sec=('1.' if k.startswith('6') else '0.')+k
    url=('https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=5&klt=101&secid='+sec+
         '&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63')
    with urlopen(url,timeout=8) as f:info=json.load(f)['data']
    if info['code']!=k:raise ValueError('代码不符')
    row=next(x.split(',') for x in info['klines'] if x.startswith(d+','))
    main,big,huge,ratio,close=[float(row[i]) for i in (1,4,5,6,11)]
    if not all(map(isfinite,(main,big,huge,ratio,close))) or abs(close-c)>.005 or abs(big+huge-main)>max(100,abs(main)*.001):
        raise ValueError('资金流校验失败')
    return dict(main=main,big=big,huge=huge,ratio=ratio)


def collect(k,d,c):
    key=d+k
    out=load(GROUP,key) if path(GROUP,key).exists() else {}
    for label,fn in [('line',quote),('flow',flow)]:
        if out.get(label):continue
        try:out[label]=fn(k,d,c)
        except Exception as exc:print('晚选补充缺报',k,d,label,str(exc)[:90],flush=True)
    out['attempt']=now().timestamp()
    write(GROUP,key,out)
    return out


def schedule(d,rows):
    t=now()
    if d!=str(t.date()) or t.hour<15:return
    for r in rows:
        k=r['k']
        key=d+k
        if key in jobs and not jobs[key].done():continue
        if path(GROUP,key).exists():
            x=load(GROUP,key)
            if (x.get('line') and x.get('flow')) or t.timestamp()-x['attempt']<900:continue
        jobs[key]=pool.submit(collect,k,d,r['c'])


if __name__=='__main__':
    from night import reports
    item=reports()[0]
    schedule(item['day'],item['rows'])
    for k,job in jobs.items():
        x=job.result()
        print(k,len(x.get('line',[])),x.get('flow'))


def study(bars,minute,extra,d,limit=None):
    line=extra.get('line',[])
    flow=extra.get('flow')
    total=amount=0
    tips=[]
    touched=False
    fallback=[]
    for i,b in enumerate(minute):
        if not b[5] or not b[6]:continue
        total+=b[6]
        amount+=b[5]
        avg=amount/total
        fallback.append([b[0][-4:],b[4]/100,round(avg,4),b[6]])
        if i<3 or tips or b[4]<=b[1] or b[2]==b[3]:continue
        # 仅在收柱后提示，不将成交日终字段用于买点。
        if b[3]/100<=avg<b[4]/100 and b[4]>minute[i-1][4] and b[6]>sum(x[6] for x in minute[i-3:i])/3:
            if limit and b[4]>=round(limit*100):touched=True
            else:tips.append([b[0][-4:],b[4]/100])
    result=dict(line=line or fallback,detail=bool(line),flow=flow,tips=tips,touched=touched)
    if not bars or bars[-1][0]!=d or len(bars)<6 or not bars[-1][6]:return result
    _,o,h,l,c,a,v=bars[-1]
    base=sum(b[6] for b in bars[-6:-1])/5
    if not a or not base:return result
    avg=a/v
    ratio=v/base
    score=(1 if c/100>avg else -1)+(1 if c>=h-.2*(h-l) and h>l else -1)
    if ratio>=1.2:score+=1 if c>o else -1
    if flow:score+=1 if flow['ratio']>0 else -1 if flow['ratio']<0 else 0
    outlook='偏强，观察冲高后能否守住前高' if score>=2 else '偏弱，先看能否收复均价' if score<=-2 else '分歧，等待方向确认'
    if ratio<.6:outlook='缩量分歧风险，等放量换手确认'
    elif ratio>=3 and score>=2:outlook='放量偏强，警惕冲高后抛压'
    result['forecast']=dict(avg=round(avg,3),ratio=round(ratio,2),vol=v,high=h/100,outlook=outlook,
                            locked=h==l,close=c/100)
    return result
