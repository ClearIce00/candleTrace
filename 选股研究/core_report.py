"""核心策略固定对照。追加已完成的实时采样日，不使用模拟资金。"""
from collections import defaultdict
from core_run import DEST,TAGS,END,EXTRA_DAY,PLANS,read
from cross import DEST as OLD
from advance_report import actions,metrics,verify_limit,explain,walk,publish
from cross_report import timing


def control(k):
    return k[:6]+'基线'


def build(end=END):
    divs=actions(end>=EXTRA_DAY)
    tags=list(TAGS)
    if end>=EXTRA_DAY:tags.append(EXTRA_DAY)
    if end==END:
        from market_sync import load
        tags.append(END)
        divs[END]=load('模拟','行情'+END)['actions']
    paths=defaultdict(lambda:([],[]))
    for tag in tags:
        batch=read(tag,DEST)
        if set(batch)!={'S78-'+k for k in PLANS['S78']}:raise ValueError('账户不全')
        if tag!=END:
            old=read(tag,OLD)
            for k,v in [('早退基线','早退'),('动态基线','动态早退')]:
                for field in ('curve','fills'):
                    if batch['S78-'+k][field]!=old['S78-'+v][field]:raise ValueError('基线不同 '+tag+k)
        for k,item in batch.items():
            c,f=paths[k]
            c.extend(item['curve'])
            f.extend(item['fills'])
    rows={}
    for k,(c,f) in paths.items():
        days=[r[1] for r in c]
        if days!=sorted(set(days)) or len(days)!=1207+len(tags)-len(TAGS) or days[-1]!=end:
            raise ValueError('交易日不连续')
        verify_limit(c,f)
        base=control(k)
        rows[k]=dict(base=base,metrics=metrics(c,f),groups=explain(c,f,divs),
                     adds=sum(r[9]=='趋势加仓' for r in f))
        if k.endswith('等待'):rows[k]['timing']=timing(paths[base],paths[k])
        print(k,*(round(v,2) for v in rows[k]['metrics']['全期'].values()),
              [round(rows[k]['metrics'][str(y)]['ret'],2) for y in (2024,2025,2026)],rows[k].get('timing'))
    publish(dict(rows=rows,end=end,days=len(days),tests=walk(rows,control)),field='core')


if __name__=='__main__':build()
