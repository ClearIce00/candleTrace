"""巨潮公告索引。只保留披露时间和原件入口，标题不得直接进入策略。"""
from market_sync import write,load,path,dates,END,time
from urllib.parse import urlencode
import urllib.request,json,re,datetime as dt
from bisect import bisect_right
from collections import Counter

def fetch(term,period,page):
    params=dict(pageNum=page,pageSize=30,column='szse',tabName='fulltext',plate='',stock='',searchkey=term,secid='',category='',trade='',seDate=period,sortName='',sortType='',isHLtitle='false')
    req=urllib.request.Request('https://www.cninfo.com.cn/new/hisAnnouncement/query',data=urlencode(params).encode(),headers={'User-Agent':'Mozilla/5.0','Referer':'https://www.cninfo.com.cn/'})
    with urllib.request.urlopen(req,timeout=20) as f:return json.load(f)

def extract(term,period):
    key=term+period
    if path('公告',key).exists():return load('公告',key)
    items={}
    for page in range(1,101):
        for retry in range(4):
            try:
                x=fetch(term,period,page)
                if 'totalAnnouncement' not in x:raise ValueError('缺少分页总数')
                break
            except Exception:
                if retry==3:raise
                time.sleep(3**retry)
        time.sleep(.65)
        for r in x['announcements'] or []:
            code=r['secCode']
            stamp=dt.datetime.fromtimestamp(r['announcementTime']/1000,dt.timezone(dt.timedelta(hours=8)))
            date=str(stamp.date())
            i=bisect_right(dates,date)
            items[r['announcementId']]=[code,date,dates[i] if i<len(dates) else None,re.sub('<[^>]*>','',r['announcementTitle']),'https://static.cninfo.com.cn/'+r['adjunctUrl']]
        if page*30>=x['totalAnnouncement']:break
    if len(items)!=x['totalAnnouncement']:raise ValueError(f'{key} 分页不完整 {len(items)}/{x["totalAnnouncement"]}')
    write('公告',key,items)
    return items

if __name__=='__main__':
    items={}
    months=sorted(set(d[:7] for d in dates))
    import calendar
    for term in ['合同','订单','提价','调价','价格调整','涨价']:
        for m in months:
            last=calendar.monthrange(*map(int,m.split('-')))[1]
            period=max(m+'-01',dates[0])+'~'+min(m+'-'+str(last),END)
            try:
                found=extract(term,period)
                items.update({k:v for k,v in found.items() if re.fullmatch(r'(00|30|60|68|92)\d{4}',v[0])})
                write('统计','公告索引',items)
                print(term,m,len(found),len(items))
            except Exception as e:print('失败',term,m,e)
