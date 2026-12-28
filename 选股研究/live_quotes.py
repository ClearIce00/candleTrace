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

from quote_batch import batch,parse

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
