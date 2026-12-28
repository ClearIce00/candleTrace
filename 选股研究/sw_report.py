"""滚动选择仅接收两个训练年份，下一年独立账户直接作为测试。"""
from statistics import mean,median
from research import save,load
from market_sync import write
import csv
years=list(range(2022,2027))
def select_pair(train):
    assert len(train)==2
    candidates=[]
    for key in train[0]:
        delta=[r[key][7]-r['swbase'][7] for r in train]
        if min(delta)>0 and max(r[key][8] for r in train)<=max(r['swbase'][8] for r in train):
            candidates.append((min(delta),key))
    return max(candidates,default=(0,'swbase'))[1]
def run():
    tables={y:{r[1]:r for r in load('申万','汇总'+str(y))} for y in years}
    rows=[r for t in tables.values() for r in t.values()]
    assert len(rows)==25
    recent=load('申万','汇总recent2026')
    recent[0][2]='近期基准'
    roll=[]
    for y in years[2:]:
        key=select_pair([tables[y-2],tables[y-1]])
        base=tables[y]['swbase']
        r=tables[y][key]
        roll.append([y-2,y-1,y,key,r[2],base[7],r[7],r[7]-base[7],r[8],base[8]])
    trades=[t for y in years for t in load('申万','特征'+str(y))]
    metrics='偏离均价 行业涨幅 超额涨幅 行业广度 涨幅排名百分位 成交额排名百分位 阳线比例 持续比例 广度达标 领涨比例'.split()
    features=[]
    groups=[]
    for y in [0,*years]:
        part=[t for t in trades if not y or t[0]==y]
        pos=[t for t in part if t[4]>0]
        neg=[t for t in part if t[4]<0]
        for label,data in [('盈利',pos),('亏损',neg)]:
            groups.append([y or '合计',label,len(data),sum(t[4] for t in data),mean(t[5] for t in data),median(t[5] for t in data)])
        for i,name in enumerate(metrics,7):
            a,b=[mean(t[i] for t in s)*(100 if i>=13 else 1) for s in (pos,neg)]
            features.append([y or '合计',name,a,b,a-b])
    for r in features[:10]:
        r.append(sum((x[4]*r[4]>0) for x in features[10:] if x[1]==r[1]))
    save('申万独立','年度 版本 名称 起日 截止 S6平仓 成交 收益 回撤 期末持股',rows)
    save('近期入场','年度 版本 名称 起日 截止 S6平仓 成交 收益 回撤 期末持股',recent)
    save('滚动验证','训练始 训练末 测试年 版本 名称 基准收益 测试收益 超额 回撤 基准回撤',roll)
    save('胜负特征','年度 特征 盈利均值 亏损均值 差值 同向年数', [r if len(r)==6 else r+[''] for r in features])
    save('胜负分组','年度 分组 笔数 净损益 平均收益率 中位收益率',groups)
    save('S6信号特征','年度 股票 信号日 柱 净损益 收益率 退出 '+' '.join(metrics)+' 买节点 卖节点',trades)
    cover=[]
    for y in years:
        with open(f'归因研究/申万覆盖{y}.csv',encoding='utf-8-sig') as f:
            sample=[r for r in list(csv.reader(f))[1:] if r[0].startswith(str(y))]
        cover.append([y,len(sample),min(int(r[2]) for r in sample),max(int(r[2]) for r in sample),sum(int(r[3]) for r in sample),sum(r[0]!=r[1] for r in sample)])
    write('扩年','2026-swreport',dict(rows=rows,recent=recent,roll=roll,features=features[:10],groups=groups,cover=cover))
    print(sum(r[6] for r in rows),roll,groups[:2],features[:10],cover)
if __name__=='__main__':run()
