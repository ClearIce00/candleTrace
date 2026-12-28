"""分批采集东财原表，按报告期与代码核对分页。"""
from market_sync import path,load,write,time,END,dates
from finance import query,urlencode

def fetch(group,kind,filt,fields='ALL',size=500):
    if path('披露',group).exists():return
    result=[]
    page=1
    while True:
        key=f'{group}-{page}'
        if not path('披露分页',key).exists():
            args=dict(reportName=kind,columns=fields,pageSize=size,pageNumber=page,sortColumns='SECURITY_CODE,REPORT_DATE,NOTICE_DATE',sortTypes='1,1,1',source='WEB',client='WEB',filter=filt)
            if group=='分红':
                args.update(sortColumns='SECURITY_CODE,REPORT_DATE,EX_DIVIDEND_DATE')
            for delay in [1,3,8,20]:
                try:
                    x=query('https://datacenter-web.eastmoney.com/api/data/v1/get?'+urlencode(args))
                    if not x.get('result'):raise ValueError(x.get('message'))
                    write('披露分页',key,x['result'])
                    time.sleep(.35)
                    break
                except Exception as e:
                    print(key,e,flush=True)
                    time.sleep(delay)
            else:raise RuntimeError(key)
        x=load('披露分页',key)
        result.extend(x['data'])
        if page>=x['pages']:break
        page+=1
    if len(result)!=x['count']:raise ValueError('分页数量变化')
    result=[r for r in result if r['SECUCODE'].endswith(('.SH','.SZ','.BJ'))]
    if group.startswith('财报') and len(set(r['SECUCODE'] for r in result))!=len(result):
        raise ValueError('财报重号')
    write('披露',group,result)
    print(group,len(result),flush=True)

if __name__=='__main__':
    fetch('预告','RPT_PUBLIC_OP_NEWPREDICT',f"""(NOTICE_DATE>='{dates[0]}')(NOTICE_DATE<='{END}')(PREDICT_TYPE="预增")(PREDICT_FINANCE="归属于上市公司股东的净利润")""")
    fetch('分红','RPT_SHAREBONUS_DET',f"(EX_DIVIDEND_DATE>='{dates[0]}')(EX_DIVIDEND_DATE<='{END}')")
    for d in ['2025-09-30','2024-09-30','2025-12-31','2024-12-31','2026-03-31','2025-03-31','2026-06-30','2025-06-30','2026-09-30','2024-06-30']:
        fetch('财报'+d,'RPT_F10_FINANCE_MAINFINADATA',f"""(REPORT_DATE='{d}')(SECURITY_TYPE_CODE in ("058001001","058001008"))""",'SECUCODE,SECURITY_CODE,SECURITY_NAME_ABBR,NOTICE_DATE,REPORT_DATE,UPDATE_DATE,TOTALOPERATEREVETZ,KCFJCXSYJLR',50)
