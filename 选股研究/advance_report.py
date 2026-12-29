"""逐年复核旧版本，每项实验仅和自己的基线做滚动选择。"""
from collections import defaultdict
import json
from duo import OUT
from duo import TIMES
from advance import DEST,PLANS,TAGS,EXTRA_DAY,read
from duo_report import actions,metrics,explain,verify_limit


def baseline(key):
    return 'S7-原预算' if key.startswith('S7-') else 'S78-动态'


def walk(rows,control=baseline):
    tests=[]
    for k in rows:
        base=control(k)
        if k==base:continue
        for y in range(2024,2027):
            def score(name):
                train=[rows[name]['metrics'][str(t)] for t in (y-2,y-1)]
                return sum(m['ret']-m['dd'] for m in train)/2
            chosen=k if score(k)>score(base) else base
            tests.append([k,y,chosen,round(score(k)-score(base),4)])
    return tests


def next_open(days,fills):
    # 只按成交时间识别，无法仅凭成交反推出当日信号。
    following=dict(zip(days,days[1:]))
    entries={}
    exits=0
    eligible=0
    for _,day,t,k,side,_,_,_,_,why,*_ in fills:
        if side=='买':
            if why!='趋势加仓':
                entries[k]=day
                eligible+=int(day in following)
        else:
            entry=entries.pop(k)
            exits+=int(t==TIMES[0] and following.get(entry)==day)
    return [exits,eligible]


def matched_exits(paths,divs):
    # 仅比较相同首笔入场、无后续加仓和公司行为的离场价格。
    def pairs(key):
        held={}
        out={}
        for r in paths[key][1]:
            _,day,t,k,side,_,_,price,_,why,_=r
            if side=='买':
                held[k]=None if why=='趋势加仓' else (day,t,k,price)
            else:
                entry=held.pop(k)
                if entry:out[entry]=(day,price,why)
        return out
    base=pairs('S7-原预算')
    changes=[]
    for entry,(day,price,why) in pairs('S7-早退').items():
        if why!='首三柱承接失败' or entry not in base:continue
        old_day,old_price,_=base[entry]
        if any(entry[0]<d<=max(day,old_day) and entry[2] in actions for d,actions in divs.items()):continue
        changes.append(100*(price-old_price)/entry[3])
    return dict(n=len(changes),better=sum(x>0 for x in changes),worse=sum(x<0 for x in changes),
                mean=sum(changes)/len(changes) if changes else None)


def collect(extra,folder,plans,controls):
    divs=actions(extra)
    paths=defaultdict(lambda:([],[]))
    for tag in TAGS+([EXTRA_DAY] if extra else []):
        data=read(tag,folder)
        old=read(tag)
        if set(data)!={s+'-'+v for s,p in plans.items() for v in p}:raise ValueError('实验缺失')
        for k,item in data.items():
            for field in ('curve','fills'):
                if k in controls and item[field]!=old[k][field]:raise ValueError('基线不符 '+k+tag)
            c,f=paths[k]
            c.extend(item['curve'])
            f.extend(item['fills'])
    rows={}
    for k,(c,f) in paths.items():
        days=[r[1] for r in c]
        if len(days)!=1207+int(extra) or days!=sorted(set(days)):raise ValueError('日历不完整')
        verify_limit(c,f)
        rows[k]=dict(opening=next_open(days,f),metrics=metrics(c,f),groups=explain(c,f,divs),
                     adds=sum(x[9]=='趋势加仓' for x in f),early=sum(x[9]=='首三柱承接失败' for x in f))
        print(k,rows[k]['metrics']['全期'],rows[k]['adds'],rows[k]['early'])
    return paths,rows,divs,days[-1]


def build(extra=True):
    paths,rows,divs,end=collect(extra,DEST,PLANS,{'S7-原预算','S78-动态'})
    if rows['S7-不加仓']['adds'] or not rows['S7-早退']['early']:
        raise ValueError('实验开关未生效')
    for k,(_,fills) in paths.items():
        if k!=baseline(k) and fills==paths[baseline(k)][1]:
            raise ValueError('实验未改变成交 '+k)
    report=dict(matched=matched_exits(paths,divs),end=end,rows=rows,tests=walk(rows))
    tmp=DEST/'研究.tmp'
    tmp.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False),'utf8')
    tmp.replace(DEST/'研究.json')
    publish(report)


def publish(report,follow=None,field='advance'):
    # 只更新展示缓存，所有分区成交与原版统计保持原样。
    dest=OUT/'研究.json'
    data=json.loads(dest.read_text('utf8'))
    data[field]=report
    if follow is not None:data['follow']=follow
    tmp=dest.with_suffix('.advance.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),'utf8')
    tmp.replace(dest)


if __name__=='__main__':build()
