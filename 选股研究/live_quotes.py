"""只读公开快照。报价时间使用北京时间，缺失时不伪造行情。"""
from market_sync import load,write,path
from datetime import datetime,timedelta,timezone
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from math import isfinite
import time
TZ=timezone(timedelta(hours=8))
def now():return datetime.now(TZ)
def symbol(k):return ('bj' if k.startswith('92') else 'sh' if k.startswith('6') else 'sz')+k

def parse(text):
    quotes={}
    for line in text.splitlines():
        try:
            r=line.split('"')[1].split('~')
            k=r[2]
            if not k.isdigit() or len(k)!=6 or not line.startswith('v_'+symbol(k)+'='):continue
            stamp=datetime.strptime(r[30],'%Y%m%d%H%M%S')
            c,p,o,h,l,turn,u,b,a=[float(r[i] or 0) for i in (3,4,5,33,34,38,47,48,57)]
            v=int(r[6])*100
            if not all(map(isfinite,(c,p,o,h,l,turn,u,b,a))) or min(p,c)<=0:continue
            quotes[k]=[r[1],str(stamp.date()),stamp.strftime('%H%M%S'),c,p,o,h,l,v,round(a*10000,2),turn,u,b]
        except (ValueError,IndexError,OverflowError):continue
    return quotes

def batch(chunk):
    try:
        url='https://qt.gtimg.cn/q='+','.join(map(symbol,chunk))
        with urlopen(url,timeout=7) as f:
            rows=parse(f.read().decode('gb18030',errors='replace'))
        return rows,None if rows else '空数据'
    except OSError as e:return {},str(e)[:100]

def scan():
    codes=sorted(load('统计','代码'))
    quotes={}
    errors=Counter()
    start=now()
    with ThreadPoolExecutor(3) as pool:
        for rows,error in pool.map(batch,[codes[i:i+300] for i in range(0,len(codes),300)]):
            quotes.update(rows)
            if error:errors[error]+=1
    dates=Counter(r[1] for r in quotes.values())
    day=dates.most_common(1)[0][0] if dates else None
    counts={ex:[sum(symbol(k)[:2]==ex for k in codes),sum(symbol(k)[:2]==ex and r[1]==day for k,r in quotes.items())] for ex in ('sh','sz','bj')}
    info=dict(day=day,expected=len(codes),received=len(quotes),same=dates[day],counts=counts,
              start=start.isoformat(timespec='seconds'),end=now().isoformat(timespec='seconds'),errors=errors)
    if quotes:write('模拟','快照',dict(info=info,quotes=quotes))
    write('模拟','状态',info)
    return info,quotes
if __name__=='__main__':print(scan()[0])
