"""按月取得月初已公布的主行业，只供分时等权计算使用。"""
from market_sync import dates,write,save,bs,rows,path,load,socket,sys,ASOF
def collect(part,total):
    targets=[min(d for d in dates if d.startswith(month)) for month in sorted(set(d[:7] for d in dates if d>ASOF and d[:4]=='2026'))]
    write('主行业',ASOF,save('行业'))
    socket.setdefaulttimeout(75)
    if bs.login().error_code!='0':raise ValueError('行业服务登录失败')
    for d in targets[part::total]:
        if path('主行业',d).exists():continue
        try:
            data=rows(bs.query_stock_industry(date=d))
            if len(data)<5000 or max(r[0] for r in data)>d:raise ValueError('数据不完整或未来行业')
            write('主行业',d,data)
            print(d,len(data),data[0][0],flush=True)
        except Exception as e:
            if '黑名单' in str(e) or '权限' in str(e):raise
            print(d,e,flush=True)
            if bs.login().error_code!='0':raise RuntimeError('行情登录失败')
    bs.logout()
if __name__=='__main__':collect(*map(int,sys.argv[1:]))
