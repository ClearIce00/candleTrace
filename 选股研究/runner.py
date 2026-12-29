"""固定高开等待组，分别对照加仓与不加仓。"""
from core_run import ROOT,part,windows,FIRST,LAST,TAGS,EXTRA_DAY,END,execute

DEST=ROOT/'续持实验'
OPTIONS={'等待':{},'不加仓':dict(no_add=True),'首仓七五':dict(first_fraction=.75),
         '分时':dict(gap_strength=True),'续持':dict(hold='daily'),
         '移动':dict(hold='atr'),'限险':dict(risk_limit=.8)}
PLANS={'S78':{prefix+name:dict(fragile=True,gap_wait='高开',**budget,**cfg)
              for prefix,budget in [('固定',{}),('动态',dict(allocation=20,reduce=True))]
              for name,cfg in OPTIONS.items()}}
for prefix in ('固定','动态'):
    for name in ('首仓七五','分时','续持','移动','限险'):
        PLANS['S78'][prefix+'单次'+name]=dict(PLANS['S78'][prefix+name],no_add=True)


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


def compare(base,variant,divs):
    from advance_report import paired_sales
    prior=paired_sales(base)
    changes=[]
    for entry,(day,price,why) in paired_sales(variant).items():
        if entry not in prior:continue
        old_day,old_price,_=prior[entry]
        if (old_day,old_price)==(day,price):continue
        if any(entry[0]<d<=max(day,old_day) and entry[2] in acts for d,acts in divs.items()):continue
        changes.append(100*(price/old_price-1))
    return dict(n=len(changes),up=sum(v>0 for v in changes),down=sum(v<0 for v in changes),
                avg=sum(changes)/len(changes) if changes else None)


if __name__=='__main__':
    from core_report import build
    execute('runner.py',lambda end:build(end,True),run)
