"""腾讯公开快照，供盘中监控和收盘增量共用。"""
from datetime import datetime
from math import isfinite
from urllib.request import urlopen
from daily_cache import symbol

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
