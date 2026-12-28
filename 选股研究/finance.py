"""按公告日获取业绩、预告，原始字段与回测输入隔离。"""
from history import save,query
from urllib.parse import urlencode

def finance(codes,kind):
    fields='SECURITY_CODE,NOTICE_DATE,REPORT_DATE,'
    fields+=('UPDATE_DATE,TOTALOPERATEREVETZ,KCFJCXSYJLR' if kind.startswith('RPT_F') else 'PREDICT_FINANCE,PREDICT_AMT_LOWER,PREDICT_TYPE,PREYEAR_SAME_PERIOD,PREDICT_RATIO_LOWER')
    if kind=='RPT_SHAREBONUS_DET':
        fields='SECURITY_CODE,EX_DIVIDEND_DATE,BONUS_IT_RATIO,PRETAX_BONUS_RMB,ASSIGN_PROGRESS'
    filt='(SECURITY_CODE in ('+','.join('"'+c[3:]+'"' for c in codes)+"))(REPORT_DATE>'2024-01-01')"
    data=[]
    page=1
    while True:
        url='https://datacenter-web.eastmoney.com/api/data/v1/get?'+urlencode(dict(reportName=kind,columns='ALL',pageSize=50,pageNumber=page,sortColumns='NOTICE_DATE',sortTypes=-1,source='WEB',client='WEB',filter=filt))
        r=query(url)
        if r.get('code')==9201:return []
        if not r.get('result'): raise ValueError(str(r)[:200])
        data.extend({k:x[k] for k in fields.split(',')} for x in r['result']['data'])
        if page>=r['result']['pages']:break
        page+=1
    return data

if __name__=='__main__':
    codes=save('需要分钟')
    for key,kind in [('财报','RPT_F10_FINANCE_MAINFINADATA'),('预告','RPT_PUBLIC_OP_NEWPREDICT'),('分红','RPT_SHAREBONUS_DET')]:
        data=save(key,lambda:[r for i in range(0,len(codes),4) for r in finance(codes[i:i+4],kind)])
        print(data[0])

