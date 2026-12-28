"""冻结 2025-12-25 已知沪深300电子行业子样本，行业等权代理单独报告。"""
import json,gzip,csv,sys
from collections import Counter,defaultdict
from statistics import fmean
from decimal import Decimal,ROUND_HALF_UP
from bisect import bisect_right
from math import isfinite
from history import ROOT,CACHE,ASOF,END,save,query
from screeners import replay,BASE,EXTRA
from backtest import TIMES
from dashboard import evaluate

OUT=ROOT/'年度结果'
def bounds(k,p):
    rate=Decimal('.20' if k.startswith(('30','68')) else '.10')
    return [float((Decimal(str(p))*(1+r)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) for r in (rate,-rate)]

def statements(dates):
    reports=defaultdict(list)
    notices={}
    raw=save('财报')
    lookup={(r['SECURITY_CODE'],r['REPORT_DATE']):r for r in raw}
    for r in raw:
        k,t=r['SECURITY_CODE'],r['REPORT_DATE']
        old=lookup.get((k,str(int(t[:4])-1)+t[4:]))
        if not old:continue
        release=max(z[:10] for z in [r['NOTICE_DATE'],r['UPDATE_DATE'],old['UPDATE_DATE']] if z)
        i=bisect_right(dates,release)
        if i>=len(dates) or i==0:continue
        values=(r['TOTALOPERATEREVETZ'],r['KCFJCXSYJLR'],old['KCFJCXSYJLR'])
        if None not in values:
            reports[k].append((t,dates[i],[dates[i],*values,'东财财报'+t[:10]]))
    for r in save('预告'):
        amt,base=r['PREDICT_AMT_LOWER'],r['PREYEAR_SAME_PERIOD']
        if r['PREDICT_FINANCE']!='归属于上市公司股东的净利润' or r['PREDICT_TYPE']!='预增':continue
        if not amt or not base or base<=0 or amt<base*1.3:continue
        i=bisect_right(dates,r['NOTICE_DATE'][:10])
        if 0<i<len(dates):
            notices[dates[i],r['SECURITY_CODE']]=['预增',round((amt/base-1)*100,4),'东财预告'+r['NOTICE_DATE'][:10]]
    return reports,notices

def inputs(codes,audit=None):
    dates=save('日历')
    if dates[-1]!=END or dates!=sorted(set(dates)):raise ValueError('日历未覆盖')
    start=dates.index(ASOF)
    boards={d:save('涨停'+d) for d in dates[start-8:]}
    breadth={}
    level={}
    for d,items in boards.items():
        old={k for k,x in level.items() if x>=2}
        level={k:level.get(k,0)+1 for k in items}
        breadth[d]=(len(old),len(old.intersection(items)),max(level.values(),default=0))
    reports,notices=statements(dates)
    stats=Counter()
    daily=defaultdict(list)
    quotes=defaultdict(dict)
    actions={}
    for r in save('分红'):
        d=r['EX_DIVIDEND_DATE']
        if d and r['ASSIGN_PROGRESS']=='实施分配':
            actions[d[:10],r['SECURITY_CODE']]=((r['PRETAX_BONUS_RMB'] or 0)/10,1+(r['BONUS_IT_RATIO'] or 0)/10)
    for code in codes:
        k=code[3:]
        series=save('日'+code)
        if [r[0] for r in series]!=dates:raise ValueError('日线缺口 '+k)
        adj=[]
        factor=1
        for j,(d,o,h,l,c,prev,v,a,t,trade,st) in enumerate(series):
            p,c,h=float(prev),float(c),float(h)
            if j:factor=adj[-1]/p
            ma5=fmean(adj[-5:])/factor if adj else p
            ma20=fmean(adj[-20:])/factor if adj else p
            adj.append(c*factor)
            if j<start-24:continue
            upper,lower=bounds(k,p)
            if st!='0':raise ValueError('需复核风险警示 '+d+k)
            valid=trade=='1' and float(v or 0)>0
            quotes[d][k]=(p,upper,lower,ma5,ma20,c,valid)
            z=valid and c==upper
            seal=boards.get(d,{}).get(k)
            if z and not seal and j>=start:stats['涨停首封缺报']+=1
            if z and seal and abs(seal[4]-c)>.011:raise ValueError('封板价不一致 '+d+k)
            first,opens=seal[:2] if z and seal else ('','')
            row=dict.fromkeys(BASE+EXTRA,'')
            row.update(dict(zip(BASE,[d,k,str(int(valid)),str(int(not k.startswith(('30','68')))),adj[-1],h*factor,a,str(int(z)),t,first,opens if opens is not None else '','C39电子行业样本'])))
            available=[r for r in reports[k] if r[1]<=d]
            if available:row.update(zip(EXTRA[:5],max(available)[2]))
            if (d,k) in notices:row.update(zip(EXTRA[8:],notices[d,k]))
            daily[d].append(row)
    daily=list(replay((row for d in sorted(daily) for row in daily[d]),breadth,audit))
    return daily,quotes,actions,stats

def assemble(codes,quotes,stats):
    market={d:{} for d in quotes if d>ASOF}
    for code in codes:
        k=code[3:]
        groups=defaultdict(list)
        for d,t,*values in save('分钟'+code):
            if d<=ASOF:continue
            seq=groups[d]
            if len(seq)>=48 or t[8:12]!=TIMES[len(seq)] or t[:8]!=d.replace('-',''):
                raise ValueError('时间戳错位 '+d+k)
            seq.append(tuple(map(float,values)))
        for d in market:
            p,u,b,m,f,close,valid=quotes[d][k]
            if not valid:
                stats['停牌日']+=1
                market[d][k]=[(p,p,p,p,0,0,p,u,b,m,f)]*48
                continue
            rows=groups[d]
            if len(rows)!=48:raise ValueError(f'{d} {k} 只有 {len(rows)} 根')
            if rows[-1][3]!=close:
                # 部分尾柱缺集合竞价收盘。只在 15:00 用当日日线收盘更新收盘和极值。
                stats['尾柱使用日线收盘']+=1
                o,h,l,c,v,a=rows[-1]
                rows[-1]=(o,max(h,close),min(l,close),close,v,a)
            dest=[]
            for o,h,l,c,v,a in rows:
                if not (b<=l<=min(o,c)<=max(o,c)<=h<=u and v>=0 and a>=0 and isfinite(a)):
                    raise ValueError(f'{d} {k} 价格或交易量异常 {o,h,l,c,v,a,b,u}')
                if v and not l-.011<=a/v<=h+.011:
                    stats['柱均价超出高低价一分']+=1
                    stats['超出幅度最大万分比']=max(stats['超出幅度最大万分比'],round(max(l-a/v,a/v-h)/c*10000,2))
                dest.append((o,h,l,c,v,a,p,u,b,m,f))
            market[d][k]=dest
            stats['五分钟柱']+=48
    for d,stocks in market.items():
        for i in range(48):
            group=round(fmean((r[i][3]/r[i][6]-1)*100 for k,r in stocks.items() if quotes[d][k][6]),6)
            for k,seq in stocks.items():seq[i]=seq[i]+(group,)
    return market

def bench():
    code='sh000300'
    raw=save('沪深300',lambda:query('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000300,day,,,300,qfq')['data'][code]['day'])
    q={r[0]:float(r[2]) for r in raw}
    return {d:q[d]/q[ASOF] for d in save('日历') if d>ASOF}

def prepare(audit=None):
    codes=save('需要分钟')
    sector={r[1] for r in save("行业") if r[0]<=ASOF and r[3].startswith("C39")}
    fixed={k for d,k,_ in save("样本") if d<=ASOF and k in sector}
    if set(codes)!=fixed or len(codes)!=46:raise ValueError("期初股票池不符")
    daily,quotes,actions,stats=inputs(codes,audit)
    market=assemble(codes,quotes,stats)
    return daily,market,actions,stats

def write_result(result):
    OUT.mkdir(exist_ok=True)
    def write(filename,obj):
        tmp=OUT/(filename+'.tmp')
        payload=json.dumps(obj,ensure_ascii=False,default=str,allow_nan=False,separators=(',',':')).encode()
        tmp.write_bytes(gzip.compress(payload,compresslevel=3,mtime=0))
        tmp.replace(OUT/(filename+'.json.gz'))
    for k,ds in result['prices'].items():
        write(k,{d:[x[:7] for x in seq] for d,seq in ds.items()})
    result['prices']={k:{'last':list(ds.values())[-1][-1][:7]} for k,ds in result['prices'].items()}
    write('annual',result)
    for key in ['events','picks','curve','deals']:
        with (OUT/(dict(events='操作',picks='选股',curve='每日净值',deals='平仓')[key]+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            if key=='curve':
                w.writerow('策略 日期 权益 现金 持股数 回撤百分比 暂停余日 未决退出'.split())
                for a in result['accounts'].values():w.writerows(a[key])
            else:
                rows=[dict(策略=s,**r) for s,a in result['accounts'].items() for r in a[key]]
                fields=list(dict.fromkeys(k for r in rows for k in r))
                labels=dict(drawdown='触发回撤%',day='日期',code='代码',index='五分钟序号从零',kind='事件',side='方向',route='路线',cause='触发原因',
                       detail='说明',position='持仓快照',note='入池依据',selected='入池日期',avg='均价',at='柱参考价',checks='规则明细',
                       signal='信号编号',id='账户内编号',price='成交价',qty='股数',fee='费用',cash='成交后现金',budget='预算',
                       end='受阻末柱序号',phase='情绪',credit='分红入账',trade='交易日',rank='排名',status='状态',event='成交编号',
                       after='后续1、3、5、10日涨跌幅%',buy='开仓编号',sell='卖出编号',cost='总成本',pnl='净盈亏',ret='净收益率%',
                       days='持仓交易日',exit='平仓原因',mfe='最高浮盈%',mae='最大浮亏%',post='卖出当日至第三日涨跌幅%')
                w.writerow([labels.get(k,k) for k in fields])
                w.writerows([r.get(k,'') for k in fields] for r in rows)

if __name__=='__main__':
    audit={}
    daily,market,actions,stats=prepare(audit)
    result=evaluate(daily,market,actions)
    result.update(diagnostics=audit,annual=True,names={k[3:]:name for _,k,name in save('样本')},benchmark=bench(),audit=dict(stats))
    print(stats)
    for a in result['accounts'].values():print(a['stats'],len(a['picks']))
    write_result(result)


