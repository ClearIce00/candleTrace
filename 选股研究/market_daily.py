"""从通达信沪深京日线包提取逐日截面。保留原始价格整数分，另存跨源差异。"""
import zipfile,struct,re,hashlib
from collections import Counter,defaultdict
from market_sync import BASE,dates,ASOF,END,load,write,path,save,CACHE

def extract():
    source=BASE/'hsjday.zip'
    digest=hashlib.sha256()
    with source.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):digest.update(chunk)
    bydate={int(d.replace('-','')):{} for d in dates}
    counts=Counter()
    with zipfile.ZipFile(source) as z:
        for file in z.namelist():
            code=file.split('/')[-1].split('.')[0]
            if not re.fullmatch(r'(sh(?:60|68)|sz(?:00|30)|bj92)\d{4}',code):continue
            raw=z.read(file)
            if len(raw)%32:raise ValueError(file)
            last=0
            found=False
            for n,(d,o,h,l,c,a,v,_) in enumerate(struct.iter_unpack('<IIIIIfII',raw[-32*(len(dates)+6):])):
                if d in bydate:
                    if code[2:] in bydate[d] or not (0<l<=min(o,c)<=max(o,c)<=h and a>=0):
                        raise ValueError((d,code,o,h,l,c,a))
                    bydate[d][code[2:]]=[o,h,l,c,round(a),v,last,n]
                    found=True
                last=c
            if found:counts[code[:2]]+=1
    for d,stocks in zip(dates,bydate.values()):
        if len(stocks)<4500:raise ValueError(d)
        write('沪深京',d,stocks)
    meta=dict(start=dates[0],end=END,sha256=digest.hexdigest(),codes=counts,
              days=len(dates),sessions=len(dates)-25,rows=sum(map(len,bydate.values())),
              traded=sum(v[5]>0 for d,stocks in zip(dates,bydate.values()) if d>ASOF for v in stocks.values()))
    write('统计','行情',meta)
    print(meta)

def verify():
    agg=Counter()
    for d in dates:
        if not path('日线',d).exists():continue
        t=load('沪深京',d)
        b=load('日线',d)
        diff=Counter()
        extra=[]
        for row in b['data']:
            k=row[1][3:]
            if row[11]!='1' or not float(row[7] or 0):continue
            diff['成交行']+=1
            if k not in t:
                extra.append(k)
                diff['证券宝独有']+=1
            elif t[k][:4]!=[round(float(x)*100) for x in row[2:6]]:diff['价格差异']+=1
        diff['核对日']+=1
        agg.update(diff)
        write('核对',d,dict(counts=diff,extra=extra))
    print(agg)
    write('统计','核对',agg)

def seals():
    coverage=Counter()
    for d in dates:
        if not (CACHE/('涨停'+d+'.json')).exists():continue
        items=save('涨停'+d)
        coverage['天数']+=1
        for k,(first,opened,name,reason,price) in items.items():
            coverage['记录']+=1
            if first:coverage['首封']+=1
            if opened is not None:coverage['开板']+=1
            if reason:coverage['原因']+=1
    write('统计','涨停',coverage)
    print(coverage)

if __name__=='__main__':
    if not path('统计','行情').exists():extract()
    verify()
    seals()
