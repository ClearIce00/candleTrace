"""按交易日缓存全市场原始数据，保留退市前记录。"""
from history import save, rows, socket, time, ROOT, ASOF, END, boards, CACHE
import os,sys,json,gzip
import baostock as bs
BASE=ROOT/'全市场'
calendar=save('日历')
dates=calendar[calendar.index(ASOF)-24:calendar.index(END)+1]

def path(group,key):
    return BASE/group/(key+'.json.gz')

def load(group,key):
    with gzip.open(path(group,key),'rt',encoding='utf8') as f:return json.load(f)

def write(group,key,data):
    p=path(group,key)
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(f'.{os.getpid()}.tmp')
    with gzip.open(tmp,'wt',encoding='utf8',compresslevel=3) as f:
        json.dump(data,f,ensure_ascii=False,separators=(',',':'))
    tmp.replace(p)

def daily(d):
    r=bs.query_daily_history_k_AStock(d)
    data=rows(r)
    if len(data)<4500 or len({x[1] for x in data})!=len(data) or any(x[0]!=d or len(x)!=len(r.fields) for x in data):
        raise ValueError('日线数量、唯一性或日期错误')
    write('日线',d,dict(fields=r.fields,data=data))
    print(d,len(data),flush=True)

def run(part,total):
    socket.setdefaulttimeout(90)
    for attempt in range(3):
        missing=[d for d in dates[::-1][part::total] if not path('日线',d).exists()]
        if not missing:return
        if bs.login().error_code!='0':
            time.sleep(20)
            continue
        for d in missing:
            try:daily(d)
            except Exception as e:
                if '黑名单' in str(e) or '权限' in str(e):raise
                print(d,str(e)[:120],flush=True)
                time.sleep(4)
                if bs.login().error_code!='0':raise RuntimeError('行情登录失败')
        bs.logout()
    if any(not path('日线',d).exists() for d in missing):raise RuntimeError('仍缺失日线')

if __name__=='__main__':
    if sys.argv[1]=='boards':
        for d in dates:
            if not (CACHE/('涨停'+d+'.json')).exists():
                try:save('涨停'+d,lambda:boards(d))
                except Exception as e:print(d,e)
                time.sleep(1)
    else:run(*map(int,sys.argv[1:]))
