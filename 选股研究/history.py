"""历史样本按交易日与证券缓存，支持断点续取。"""
import sys,json,time,socket,urllib.request,datetime as dt
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.local'))
CACHE=ROOT/'历史缓存'
CACHE.mkdir(exist_ok=True)
START,END,ASOF='2025-10-15','2026-12-25','2025-12-25'

def save(key,fn=None):
    p=CACHE/(key+'.json')
    if p.exists():
        return json.loads(p.read_text(encoding='utf8'))
    if not fn:raise FileNotFoundError(key)
    data=fn()
    if not data: raise ValueError('无返回 '+key)
    import os
    tmp=p.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    tmp.replace(p)
    print(key,len(data),flush=True)
    return data

def rows(x):
    data=[]
    if x.error_code!='0':raise ValueError(x.error_msg)
    while x.next():data.append(x.get_row_data())
    if x.error_code!='0' or (data and len(data)%2000==0):raise ValueError('查询可能截断')
    return data

def query(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
    return json.load(urllib.request.urlopen(req,timeout=12))

def boards(d):
    url='https://data.10jqka.com.cn/dataapi/limit_up/limit_up_pool?page=1&limit=200&field=199112,10,9001,330323,330324,330325,9002,330329,133971,133970,1968584,3475914,3541450,9003,9004&filter=HS,GEM2STAR&order_field=330324&order_type=0&date='+d.replace('-','')
    x=query(url)['data']
    for i in range(2,x['page']['count']+1):
        x['info'].extend(query(url.replace('page=1','page='+str(i)))['data']['info'])
    if x['page']['total']!=len(x['info']):raise ValueError('分页不齐')
    out={}
    for r in x['info']:
        stamp=dt.datetime.fromtimestamp(int(r['first_limit_up_time']),dt.timezone(dt.timedelta(hours=8)))
        if str(stamp.date())!=d:raise ValueError('日期不符')
        out[r['code']]=[stamp.strftime('%H%M%S'),r['open_num'],r['name'],r.get('reason_type'),r['latest']]
    return out

def collect(mode):
    if mode=='boards':
        dates=save('日历',lambda:[r[0] for r in query('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,300,qfq')['data']['sh000001']['day'] if START<=r[0]<=END])
        for d in dates[dates.index(ASOF)-8:]:
            if (CACHE/('涨停'+d+'.json')).exists():continue
            try:save('涨停'+d,lambda:boards(d))
            except Exception as ex:print(d,ex,flush=True)
            time.sleep(1)
        return
    if mode=='sample':
        groups={r[1]:r[3] for r in save('行业') if r[0]<=ASOF}
        selected=[r[1] for r in save('样本') if r[0]<=ASOF and groups.get(r[1],'').startswith('C39')]
        if len(selected)!=46 or save('需要分钟',lambda:selected)!=selected:raise ValueError('样本快照不一致')
        print(len(selected),'只股票')
        return
    if mode not in ('industry','minutes','daily'):raise ValueError('需指定 boards、industry、daily、sample 或 minutes')
    import baostock as bs
    socket.setdefaulttimeout(60)
    if bs.login().error_code!='0':raise ValueError('行情服务连接失败')
    if mode=='industry':
        save('行业',lambda:rows(bs.query_stock_industry(date=ASOF)))
        return
    universe=[r[1] for r in save('样本',lambda:rows(bs.query_hs300_stocks(ASOF)))]
    def kline(code,minute):
        fields='date,time,open,high,low,close,volume,amount' if minute else 'date,open,high,low,close,preclose,volume,amount,turn,tradestatus,isST'
        return rows(bs.query_history_k_data_plus(code,fields,start_date=START,end_date=END,frequency='5' if minute else 'd',adjustflag='3'))
    if mode=='minutes':
        universe=save('需要分钟')
        if len(sys.argv)==4:
            universe=universe[int(sys.argv[2]):int(sys.argv[3])][::-1]
    failed=[]
    for code in universe:
        for attempt in range(2):
            try:
                save(('分钟' if mode=='minutes' else '日')+code,lambda:kline(code,mode=='minutes'))
                break
            except Exception as ex:
                print(code,ex,flush=True)
                time.sleep(1)
                bs.login()
        else:failed.append(code)
    bs.logout()
    if failed:raise ValueError('重试后缺失 '+str(failed))

if __name__=='__main__':collect(sys.argv[1])



