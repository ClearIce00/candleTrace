"""续持与对应未续持版本按同股、同买入日和同柱配对。"""
from market_run import load,write,days,actions
from research import save
from statistics import mean,median
from versions import first_g as gtests
def run(rows=None,cases=None):
    corp=actions()
    if rows is None:rows,cases=load('独立实验','G汇总')[:2]
    acc={v:load('独立实验','G-'+v)['accounts']['G'] for v in ('retest',*gtests)}
    pairs=[]
    examples=[]
    for v,a in acc.items():
        for level in (16,8,12):
            for i,e in enumerate(a['events']):
                if e['kind']=='成交' and e['side']=='买' and a['events'][e['signal']].get('limits',[12])[0]==level:
                    examples.append([v,level,e['code'],i,e['day']])
                    break
    for v,base in [('ride','retest'),('sizeride','sizing'),('climateride','climate'),('joint','sizeclimate')]:
        b=acc[base]
        events=acc[v]['events']
        original={(t['code'],t['day'],b['events'][t['buy']]['index']):t for t in b['deals']}
        changes=[]
        for key,k,d,h,cause,buy,sell in cases:
            if v!=key or sell is None:continue
            x,z=events[buy],events[sell]
            prev=original.get((k,x['day'],x['index']))
            if not prev:continue
            y=b['events'][prev['sell']]
            if (y['day'],y['index'])>(z['day'],z['index']):continue
            if any((t,k) in corp for t in days if y['day']<t<=z['day']):continue
            delta=100*(z['price']/y['price']-1)
            changes.append(delta)
            pairs.append([v,base,k,d,h,cause,buy,sell,prev['sell'],y['day'],y['price'],z['day'],z['price'],delta])
        if changes:print(v,len(changes),sum(x>0 for x in changes),mean(changes),median(changes))
    save('G同买点续持对照','续持版 对照 代码 续持日 H 原因 B S2 S 对照卖日 对照价 新卖日 新卖价 变化百分比',pairs)
    write('独立实验','G汇总',[rows,cases,pairs,examples])

if __name__=='__main__':run()
