"""核心策略固定对照。追加已完成的实时采样日，不使用模拟资金。"""
from collections import defaultdict
from core_run import DEST,TAGS,END,EXTRA_DAY,PLANS,read
from cross import DEST as OLD
from advance_report import actions,metrics,verify_limit,explain,walk,publish
from cross_report import timing


def control(k):
    return k[:6]+'基线'


def runner_control(k):
    if k=='S78-动态等待':return 'S78-固定等待'
    return k[:6]+('不加仓' if '单次' in k else '等待')


def build(end=END,runner=False,transfer=False):
    folder,plans,baseline=DEST,PLANS,control
    if runner:
        from runner import DEST as folder,PLANS as plans
        baseline=runner_control
    if transfer:
        from transfer import DEST as folder,PLANS as plans
        baseline=lambda k:'S78-迁移基线'
    divs=actions(end>=EXTRA_DAY)
    tags=list(TAGS)
    if end>=EXTRA_DAY:tags.append(EXTRA_DAY)
    if end==END:
        from market_sync import load
        tags.append(END)
        divs[END]=load('模拟','行情'+END)['actions']
    paths=defaultdict(lambda:([],[]))
    for tag in tags:
        batch=read(tag,folder)
        if set(batch)!={'S78-'+k for k in plans['S78']}:raise ValueError('账户不全')
        if transfer:
            old=read(tag,DEST)
            for field in ('curve','fills'):
                if batch['S78-迁移基线'][field]!=old['S78-早退基线'][field]:raise ValueError('迁移基线不一致')
        elif runner:
            old=read(tag,DEST)
            for k,v in [('固定等待','早退高开等待'),('动态等待','动态高开等待')]:
                for field in ('curve','fills'):
                    if batch['S78-'+k][field]!=old['S78-'+v][field]:raise ValueError('等待基线不同 '+tag+k)
        elif tag!=END:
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
        base=baseline(k)
        rows[k]=dict(base=base,metrics=metrics(c,f),groups=explain(c,f,divs),
                     adds=sum(r[9]=='趋势加仓' for r in f))
        if not runner and k.endswith('等待'):rows[k]['timing']=timing(paths[base],paths[k])
        if runner and k.endswith(('分时','续持','移动')):
            from runner import compare
            rows[k]['timing']=compare(paths[base][1],f,divs)
        print(k,*(round(v,2) for v in rows[k]['metrics']['全期'].values()),
              [round(rows[k]['metrics'][str(y)]['ret'],2) for y in (2024,2025,2026)],rows[k].get('timing'))
    publish(dict(rows=rows,end=end,days=len(days),tests=walk(rows,baseline)),field='transfer' if transfer else 'runner' if runner else 'core')


if __name__=='__main__':build()
