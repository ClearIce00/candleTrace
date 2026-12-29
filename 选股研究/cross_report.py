"""所有组合与同仓位、同路线的直接对照比较。"""
from cross import DEST,PLANS
from advance_report import collect,walk,publish


def control(k):
    if k.startswith('S78-'):
        return 'S78-动态' if '动态' in k else 'S78-原预算'
    return 'S7-早退' if k.startswith('S7-早退') and k!='S7-早退' else 'S7-原预算'


def timing(before,after):
    # 只比较同股同一首笔、翌日开盘退出且延后组在同日第四柱成交的样本。
    from duo import TIMES
    def pairs(path):
        curve,fills=path
        following={a[1]:b[1] for a,b in zip(curve,curve[1:])}
        active={}
        result={}
        for _,d,t,k,side,_,_,price,_,why,*_ in fills:
            if side=='买':
                active[k]=None if why=='趋势加仓' else (d,t,k,price)
            else:
                entry=active.pop(k)
                if entry and following.get(entry[0])==d:
                    result[entry]=(t,price,why)
        return result
    a,b=pairs(before),pairs(after)
    diff=[100*(b[e][1]/a[e][1]-1) for e in a.keys()&b.keys()
          if a[e][0]==TIMES[0] and b[e][0]==TIMES[3] and a[e][2]==b[e][2]]
    return dict(n=len(diff),up=sum(x>0 for x in diff),down=sum(x<0 for x in diff),
                avg=round(sum(diff)/len(diff),4) if diff else None)


def build(extra=True):
    paths,rows,_,end=collect(extra,DEST,PLANS,{'S7-原预算','S78-动态','S78-原预算'})
    for k,row in rows.items():
        base=control(k)
        row['base']=base
        if k.endswith('等待'):row['timing']=timing(paths[base],paths[k])
        if base!=k and paths[k][1]==paths[base][1]:raise ValueError('成交未变化 '+k)
        print(k,*(round(x,2) for x in row['metrics']['全期'].values()),
              [round(row['metrics'][str(y)]['ret'],2) for y in (2024,2025,2026)],row['adds'],row['early'])
    tests=walk(rows,control)
    publish(dict(rows=rows,end=end,tests=tests),field='cross')


if __name__=='__main__':build()
