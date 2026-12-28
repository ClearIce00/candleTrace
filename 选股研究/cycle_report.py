"""前两年滚动择优，保留独立账户和未获准上线的结果。"""
from sw_report import select_pair,years
from research import save,load,out
from market_sync import write
from statistics import mean
from collections import defaultdict
import csv
def read(name):
    with (out/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.reader(f))[1:]
def report():
    data={}
    alltrades=[]
    marks=[]
    for y in [*years,'recent2026']:
        key=str(y)
        rows=[load('申万','汇总'+key)[0],*load('申万','周期'+key)]
        if y=='recent2026':rows[0][2]='近期基准'
        data[y]={r[1]:r for r in rows}
        if y!='recent2026':alltrades.extend(load('申万','早期'+key))
        for r in rows[1:]:
            a=load('扩年',str(r[0])+'-'+('recent' if key.startswith('recent') else '')+r[1])['accounts']['G']
            for i,e in enumerate(a['events']):
                if e['route']=='S6' and (e['kind']=='续持' or (e['kind']=='信号' and e['cause']=='早期失效')):
                    marks.append([y,r[1],e['code'],e['day'],e['kind'],e['cause'],i])
    strict={y:{k:r for k,r in data[y].items() if k not in ('cytag','cylag')} for y in years}
    rolls=[]
    for y in years[2:]:
        k=select_pair([strict[y-2],strict[y-1]])
        a,b=strict[y][k],strict[y]['swbase']
        rolls.append([y-2,y-1,y,k,a[2],b[7],a[7],round(a[7]-b[7],4),a[8],b[8]])
    passing=[]
    summary=[]
    recent=data['recent2026']
    for k,r in recent.items():
        if k=='swbase':continue
        n=sum(data[y][k][7]>data[y]['swbase'][7] for y in years[2:])
        worst=max(data[y][k][8] for y in years[2:])
        allowed=k in strict[2026] and n>=2 and worst<=max(data[y]['swbase'][8] for y in years[2:]) and r[7]>recent['swbase'][7] and r[8]<=recent['swbase'][8]
        if allowed:passing.append(k)
        summary.append([k,r[2],n,worst,r[7],r[8],int(allowed)])
    early=[]
    for y in [0,*years]:
        sample=[r for r in alltrades if not y or y==r[0]]
        for tag,items in [('盈',[r for r in sample if r[4]>0]),('亏',[r for r in sample if r[4]<0])]:
            early.append([y or '合计',tag,len(items),*[mean(r[j] for r in items)*(100 if j>=7 else 1) for j in range(5,10)]])
    rows=[r for y in years for r in data[y].values()]
    save('周期回测','年 版本 名称 起日 末日 S6平仓 成交 收益 回撤 持股',rows+list(recent.values()))
    save('周期滚动','训练始 训练末 测试年 版本 名称 基准收益 测试收益 超额 回撤 基准回撤',rolls)
    save('模拟准入','版本 名称 三年胜出 最差回撤 近期收益 近期回撤 入选',summary)
    save('早期节点','年度 版本 股票 日期 节点 原因 索引',marks)
    save('早期特征','年度 日期 股票 柱 盈亏 三柱收益 超额 破均价 弱于行业 双弱 买节点 卖节点',alltrades)
    save('失败特征分组','年度 分组 笔数 三柱收益 超额 破均价 弱于行业 双弱',early)
    daily=read('市场情绪周期')
    stages=defaultdict(list)
    for d,t,a,b,s in read('题材生命周期'):
        if s!='零散':stages[d].append([t,a,b,s])
    write('扩年','2026-cycles',dict(rows=rows,recent=list(recent.values()),roll=rolls,early=early,days=daily,topics=stages,marks=marks,passing=passing,risk=read('失败率对照'),paths=[r for r in read('退出路径对照') if r[0]=='2024' and r[1]=='cyhold' and r[2] in ('000595','300124','300724','300623') and r[3].startswith('2024-09')]))
    print('成交',sum(r[6] for r in rows if r[1]!='swbase'),rolls,summary,early[:2],len(marks))
if __name__=='__main__':report()
