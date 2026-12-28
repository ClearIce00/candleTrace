"""历史涨停原因单独归档。当前概念字段存在回填，不采集。"""
from market_sync import path,load,write,dates
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
import json,time,urllib.request
def fetch(d):
    if path('历史涨停原因',d).exists():return
    out={}
    try:
        for i in range(0,6000,50):
            data=f'a=HisDaBanList&c=HisHomeDingPan&Order=1&st=50&Index={i}&Is_st=1&PidType=4&Type=6&FilterMotherboard=0&Filter=0&FilterTIB=0&FilterGem=0&Day={d}&apiv=w45'
            x=json.load(urllib.request.urlopen('https://apphis.kaipanhong.com/w1/api/index.php',data.encode(),timeout=10))
            assert x['errcode']=='0' and x['day']==d
            for row in x['list']:
                k=row[0]
                assert k not in out and len(k)==6
                if row[6]:assert str(datetime.fromtimestamp(int(row[6]),timezone(timedelta(hours=8))).date())==d
                out[k]=[row[16],row[6]]
            time.sleep(.12)
            if len(x['list'])<50:break
        else:raise ValueError('未完整分页')
        assert out
        write('历史涨停原因',d,out)
    except Exception as e:print(d,type(e).__name__,str(e),flush=True)
if __name__=='__main__':
    days=sorted(set(dates)|{r[0] for y in range(2022,2027) for r in load('扩年',str(y))[0][1:]})
    with ThreadPoolExecutor(3) as pool:
        for i,_ in enumerate(pool.map(fetch,days)):
            if i%100==0:print(i,days[i],flush=True)
