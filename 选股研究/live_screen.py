"""收盘滚动选股。实时数据独立落盘，绝不改写年度回测输入。"""
from live_quotes import load,write,path
from market_sync import dates,END
from market_screen import tags,statements
from history import boards,query
from screeners import select
from paper import candidates
from datetime import date
from collections import defaultdict
from statistics import median
from functools import lru_cache
from urllib.parse import urlencode
from math import prod

def disclosures(kind,filt):
    rows=[]
    for page in range(1,201):
        params=dict(reportName=kind,columns='ALL',pageSize=200,pageNumber=page,sortColumns='SECURITY_CODE,REPORT_DATE',sortTypes='1,1',source='WEB',client='WEB',filter=filt)
        x=query('https://datacenter-web.eastmoney.com/api/data/v1/get?'+urlencode(params))
        if x.get('code')==9201:return []
        result=x.get('result')
        if not result:raise ValueError(str(x.get('message') or '公告接口未返回有效数据')[:60])
        rows.extend(result['data'])
        if page>=result['pages']:
            if len(rows)!=result['count']:raise ValueError('公告分页不完整')
            return rows
    raise ValueError('公告超出分页上限')

def observed_boards(d):
    """每次成功查询保留当时的原因，后续修订不得覆盖已有快照。"""
    from datetime import datetime,timezone,timedelta
    data=boards(d)
    now=datetime.now(timezone(timedelta(hours=8)))
    if data:
        write('题材观测',d+'-'+now.strftime('%Y%m%d%H%M%S%f'),
              dict(day=d,observed=now.isoformat(),source='同花顺',reasons={k:v[3] for k,v in data.items()}))
    return data

def extras(d,prior,intraday=False):
    warnings=[]
    def source(name,fetch,default):
        key=name+d
        if path('模拟',key).exists():return load('模拟',key)
        try:
            value=fetch()
            write('模拟',key,value)
            return value
        except Exception as e:
            warnings.append(name+'缺报 '+str(e)[:60])
            return default
    filt=f"(NOTICE_DATE>='{prior}')(NOTICE_DATE<'{d}')"
    if intraday:
        try:seal=observed_boards(d)
        except Exception:
            warnings.append('盘中封板缺报')
            seal={}
    else:seal=source('封板',lambda:observed_boards(d),{})
    events=source('业绩预告',lambda:disclosures('RPT_PUBLIC_OP_NEWPREDICT',filt+'(PREDICT_TYPE="预增")(PREDICT_FINANCE="归属于上市公司股东的净利润")'),[])
    financial=source('财报增量',lambda:disclosures('RPT_F10_FINANCE_MAINFINADATA',filt+'(SECURITY_TYPE_CODE in ("058001001","058001008"))'),[])
    return seal,events,financial,warnings

@lru_cache(maxsize=1)
def financial_base():
    profits={}
    for f in sorted(path('披露','').parent.glob('财报*.json.gz')):
        for x in load('披露',f.name.split('.')[0]):
            profits[x['SECURITY_CODE']+x['REPORT_DATE'][:10]]=x['KCFJCXSYJLR']
    return statements(),profits

def roll(d,quotes,seed,extra,previous):
    seal,events,financial,warnings=extra
    hist=seed['history']
    cur=date.fromisoformat(d)
    if d<=hist[-1][0]:raise ValueError('重复交易日')
    reports,profits=financial_base()
    new=seed.setdefault('reports',{})
    for x in sorted(financial,key=lambda r:r['REPORT_DATE']):
        k=x['SECURITY_CODE']
        t=x['REPORT_DATE'][:10]
        day=max((x.get('UPDATE_DATE') or '')[:10],x['NOTICE_DATE'][:10])
        if day>=d:continue
        prior=k+str(int(t[:4])-1)+t[4:]
        last=seed.setdefault('profits',{}).get(prior,profits.get(prior))
        growth=x.get('TOTALOPERATEREVETZ')
        p=x.get('KCFJCXSYJLR')
        seed['profits'][k+t]=p
        if t>=new.get(k,[''])[0]:
            new[k]=[t,day,None not in (p,last,growth) and growth>=20 and p>max(0,last)]
    forecast={}
    for x in events:
        lo=x.get('PREDICT_AMT_LOWER')
        base=x.get('PREYEAR_SAME_PERIOD')
        if lo and base and base>0 and lo>=1.3*base and x['NOTICE_DATE'][:10]<d:
            forecast[x['SECURITY_CODE']]=f"{d} 预增{100*(lo/base-1):.2f}% 东财预告"
    entries={}
    ratios={}
    gains={}
    recent=[]
    j=seed.get('number',len(dates)-1)+1
    seed['number']=j
    for k,(name,day,stamp,c,p,o,h,l,v,a,turn,u,b) in quotes.items():
        if day!=d or min(a,v,p,l,c,o)<=0 or not l<=c<=h:continue
        seq=seed['series'].setdefault(k,[])
        factor=seq[-1]/p if seq else 1
        seq.append(c*factor)
        del seq[:-20]
        if 'ST' in name.upper() or '退' in name or len(seq)<6 or not 0<b<=l<=h<=u:continue
        z=int(abs(c-u)<.001)
        first=opened=None
        groups=seed['groups'].setdefault(k,{})
        if z and k in seal:
            t,opened,_,why,price=seal[k][:5]
            if abs(price-c)<.011:
                first=int(t) if t else None
                if first and 92500<first<93000:first=92500
                for tag in tags(why):groups[tag]=j
            else:opened=None
        evidence=[]
        if k in new:
            _,day0,good=new[k]
            if good and (cur-date.fromisoformat(day0)).days<=150:evidence=['财报增量 '+day0]
        else:
            for _,day0,vals in reports.get(k,()):
                if day0>=d:continue
                if vals and (cur-date.fromisoformat(day0)).days<=150 and vals[1]>=20 and vals[2]>max(0,vals[3]):evidence=['业绩 '+day0]
                break
        entries[k]=dict(c=c*factor,h=h*factor,a=a,z=z,g=sorted(t for t,i in groups.items() if j-i<60),
                        v=turn,o=opened,t=first,main=k.startswith(('00','60')),event=forecast.get(k),evidence=evidence)
        ratios[k]=c/p
        if all(k in row for _,row in hist[-4:]):
            recent.append(seq[-1]/seq[-6])
            if k in hist[-5][1]:gains[k]=recent[-1]
    if len(entries)<4000 or not gains:raise ValueError('收盘有效覆盖不足，保留上期名单')
    hist.append([d,entries])
    del hist[:-25]
    picks,phase=select(hist)
    mid=median(gains.values())
    day=[d,[r for r in picks if r[0]!='S1原池'],phase]
    breadth=[previous['breadth'][-1],sum(v>1 for v in ratios.values())/len(ratios)]
    return dict(daily=day,median=100*(median(recent)-1),strong=[k for k,v in gains.items() if v>mid],reverse=[k for k,v in gains.items() if v<=mid],breadth=breadth,warnings=warnings)

def preview(d,quotes,prior,stamp):
    """未收盘数据只展示，独立文件不会被模拟撮合读取。"""
    try:
        seed=load('模拟','预热' if prior==END else '预热'+prior)
        item=roll(d,quotes,seed,extras(d,prior,True),load('模拟','选股'+prior))
        data=dict(day=d,stamp=stamp,phase=item['daily'][2],watch=candidates(item),warnings=item['warnings'])
    except Exception as e:
        data=dict(day=d,stamp=stamp,error=str(e)[:90])
    write('模拟','预选',data)

def publish_close(d,quotes,prior):
    seed=load('模拟','预热' if prior==END else '预热'+prior)
    item=roll(d,quotes,seed,extras(d,prior),load('模拟','选股'+prior))
    write('模拟','预热'+d,seed)
    write('模拟','选股'+d,item)
    write('模拟','候选',dict(day=d,phase=item['daily'][2],watch=candidates(item),breadth=item['breadth'],warnings=item['warnings']))
    return item
