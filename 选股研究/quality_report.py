"""跨年持仓不重置。按首次买入日和首次卖出信号归类已平仓交易。"""
import csv
import json
from collections import Counter, defaultdict
from statistics import mean

from diagnosis import ROOT, CASH, account, measure
from quality import plans


def annual(acc):
    by_year=defaultdict(list)
    for r in acc['curve']:
        by_year[r[1][:4]].append(r[2])
    fills=Counter(e['day'][:4] for e in acc['events'] if e['kind']=='成交')
    prev=CASH
    result={}
    for year,values in sorted(by_year.items()):
        peak=prev
        dd=0
        for v in values:
            peak=max(peak,v)
            dd=max(dd,100*(1-v/peak))
        result[int(year)]=(100*(values[-1]/prev-1),dd,fills[year])
        prev=values[-1]
    return result


def folds(series):
    for year in range(2024,2027):
        for s in ('G','S6','S8'):
            scores={}
            for k,years in series.items():
                if not k.startswith(s+'-'):continue
                train=[years[y] for y in (year-2,year-1)]
                if min(n for _,_,n in train)>=10:
                    scores[k]=mean(r-dd for r,dd,_ in train)
            base=s+'-base'
            winner=max(sorted(scores),key=scores.get) if scores else base
            for k,years in series.items():
                if k.startswith(s+'-'):
                    r,dd,n=years[year]
                    yield [year,k,scores.get(k),winner==k,r,dd,n,r-series[base][year][0]]


def split(acc):
    events=acc['events']
    groups=defaultdict(list)
    for t in acc['deals']:
        enter=events[events[t['buy']]['signal']]['entry']
        first=(t.get('partial') or [t['sell']])[0]
        q=events[events[first]['signal']]
        fast=q['day']==t['day']
        group=('当日亏损' if t['pnl']<0 else '当日非亏') if fast else '后续触发'
        groups[group].append((t,enter,q['cause']))
    return groups


def profile(items):
    n=len(items)
    reasons=Counter(reason for _,_,reason in items)
    return [n,sum(t['pnl'] for t,_,_ in items)/10000,mean(t['ret'] for t,_,_ in items),
            mean(e['premium'] for _,e,_ in items),
            *[100*mean(e[k] for _,e,_ in items) for k in ('leading','support')],
            '、'.join(f'{k} {v}' for k,v in reasons.most_common(3))]


def export(data):
    tables={
        '总表':('账户 条件 收益率% 最大回撤% 成交 双边换手倍 费用万元 滑点万元 胜率% 盈亏比 当日触发亏损数 平仓数',data['rows']),
        '归因':('账户 首卖信号分组 平仓数 损益万元 平均收益率% 均价偏离% 领涨率% 承接率% 主要原因',data['groups']),
        '滚动':('测试年 账户 训练分 入选 收益率% 最大回撤% 成交 相对原版百分点',data['folds']),
        '年度':('账户 年份 收益率% 最大回撤% 成交',([k,y,*r] for k,years in data['years'].items() for y,r in years.items()))}
    for title,(head,rows) in tables.items():
        with (ROOT/('质量'+title+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(head.split())
            for row in rows:
                writer.writerow(round(x,4) if isinstance(x,float) else x for x in row)


def build():
    rows=[]
    groups=[]
    series={}
    calendar=None
    for s,v,title,*_ in plans():
        key=s+'-'+v
        acc=account('final2026',key)
        dates=[r[1] for r in acc['curve']]
        if calendar is None:calendar=dates
        if dates!=calendar or dates!=sorted(set(dates)) or dates[-1]!='2026-12-25':
            raise ValueError('交易日不一致 '+key)
        if v=='base' and (ROOT/'latest2026'/(key+'.json.gz')).exists():
            old=account('latest2026',key)
            if (acc['curve'],acc['deals'])!=(old['curve'],old['deals']):
                raise ValueError('原始账户发生变化 '+key)
        series[key]=annual(acc)
        _,fees,slip,_,turn,*_=measure(acc)
        _,count,ret,dd,_=acc['stats']
        deals=acc['deals']
        wins=[t['ret'] for t in deals if t['ret']>0]
        losses=[-t['ret'] for t in deals if t['ret']<0]
        parts=split(acc)
        for name,items in sorted(parts.items()):
            groups.append([key,name,*profile(items)])
        avg_nav=mean(r[2] for r in acc['curve'])
        rows.append([key,title,ret,dd,count,turn*CASH/avg_nav,fees,slip,
                     100*len(wins)/len(deals) if deals else None,
                     mean(wins)/mean(losses) if wins and losses else None,
                     len(parts['当日亏损']),len(deals)])
    data=dict(rows=rows,groups=groups,folds=list(folds(series)),years=series,days=len(calendar))
    export(data)
    path=ROOT/'策略质量.json'
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf8')
    tmp.replace(path)
    print('完成策略有效性对照',len(rows),'组',len(calendar),'日')
    return data


if __name__=='__main__':
    build()
