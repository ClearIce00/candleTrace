"""每个仓位组与自己的早退基线配对。"""
from duo import ROOT,HERE,part,windows,FIRST,LAST,TAGS,EXTRA_DAY,read
import subprocess,sys

DEST=ROOT/'核心验证'
END='2026-12-29'
OPTIONS={'基线':{},'不加仓':dict(no_add=True),'低开等待':dict(gap_wait='低开'),
         '高开等待':dict(gap_wait='高开'),'缩量':dict(dry=True),'贴线':dict(near20=True),
         '缩量贴线':dict(dry=True,near20=True)}
PLANS={'S78':{prefix+name:dict(fragile=True,**budget,**cfg)
              for prefix,budget in [('早退',{}),('动态',dict(allocation=20,reduce=True))]
              for name,cfg in OPTIONS.items()}}


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


def execute(script,build,worker=run):
    if len(sys.argv)>1:worker(*sys.argv[1:])
    else:
        prior=''
        periods=[*windows(FIRST,LAST),('2026-12-19',TAGS[-1])]
        for day in (EXTRA_DAY,END):
            if not (HERE/'全市场'/'模拟'/('行情'+day+'.json.gz')).exists():break
            periods.append((day,day))
        if script in ('runner.py','transfer.py','life.py','edge.py','timing.py'):
            old=DEST
            required='core'
        else:
            from cross import DEST as old
            required='cross'
        if any(not (old/(b+'.gz')).exists() for _,b in periods if b!=END or required=='core'):
            raise SystemExit('需要前置基线，请先运行 py start.py --'+required)
        if script in ('edge.py','timing.py'):
            import life,transfer,edge
            if script=='timing.py' and any(not (edge.DEST/(b+'.gz')).exists() for _,b in periods):
                raise SystemExit('需要前置对照，请先运行 py start.py --edge')
            for option,folder in [('transfer',transfer.DEST),('life',life.DEST)]:
                if any(not (folder/(b+'.gz')).exists() for _,b in periods):
                    raise SystemExit('缺少历史对照，请先运行 py start.py --'+option)
        for a,b in periods:
            subprocess.run([sys.executable,'-u',HERE/script,a,b,prior],check=True)
            prior=b

        build(prior)


if __name__=='__main__':
    from core_report import build
    execute('core_run.py',build)
