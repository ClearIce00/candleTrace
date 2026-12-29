"""固定参数的单因素实验及早退交叉对照。"""
from duo import ROOT,HERE,part,windows,FIRST,LAST,TAGS,EXTRA_DAY,OUT,read
import subprocess,sys

DEST=ROOT/'交叉验证'
PLANS={'S7':{'原预算':{},'早退':dict(fragile=True),'不加仓':dict(no_add=True),
             '确认':dict(quality_add=True),'承接':dict(support7=True),'等待':dict(delay_exit=True),
             **{'早退'+k:dict(fragile=True,**{v:True}) for k,v in
                [('不加仓','no_add'),('确认','quality_add'),('承接','support7'),('等待','delay_exit')]}},
       'S78':{'原预算':{},'早退':dict(fragile=True),'动态':dict(allocation=20,reduce=True),
              '动态早退':dict(allocation=20,reduce=True,fragile=True)}}


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


if __name__=='__main__':
    if len(sys.argv)>1:run(*sys.argv[1:])
    else:
        prior=''
        periods=[*windows(FIRST,LAST),('2026-12-19',TAGS[-1])]
        if (HERE/'全市场'/'模拟'/('行情'+EXTRA_DAY+'.json.gz')).exists():
            periods.append((EXTRA_DAY,EXTRA_DAY))
        if any(not (OUT/(b+'.gz')).exists() for _,b in periods):
            raise SystemExit('需要配对的三席基线，请先执行 py start.py --duo')
        for a,b in periods:
            subprocess.run([sys.executable,'-u',HERE/'cross.py',a,b,prior],check=True)
            prior=b
        from cross_report import build
        build(prior==EXTRA_DAY)
