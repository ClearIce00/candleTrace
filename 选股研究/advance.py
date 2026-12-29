"""仅供离线实验，账户与三席基准分目录存放。"""
import sys
import subprocess
from duo import ROOT,HERE,part,windows,FIRST,LAST,TAGS,EXTRA_DAY,OUT,read

DEST=ROOT/'进阶验证'
PLANS={'S7':{'原预算':{},'试探':dict(probe=True),'早退':dict(fragile=True),
             '递增':dict(ladder=True),'不加仓':dict(no_add=True)},
       'S78':{'动态':dict(allocation=20,reduce=True),
              '恢复':dict(allocation=20,reduce=True,recover=True)}}


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


if __name__=='__main__':
    if len(sys.argv)>1:
        run(*sys.argv[1:])
    else:
        prior=''
        periods=[*windows(FIRST,LAST),('2026-12-19',TAGS[-1])]
        if (HERE/'全市场'/'模拟'/('行情'+EXTRA_DAY+'.json.gz')).exists():
            periods.append((EXTRA_DAY,EXTRA_DAY))
        if any(not (OUT/(b+'.gz')).exists() for _,b in periods):
            raise SystemExit('请先执行 py start.py --duo')
        for a,b in periods:
            subprocess.run([sys.executable,'-u',HERE/'advance.py',a,b,prior],check=True)
            prior=b
        from advance_report import build
        build(prior==EXTRA_DAY)
