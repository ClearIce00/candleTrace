"""所有单因素都在 S78 早退上复验，避免按样本内结果筛选。"""
from core_run import ROOT,part,windows,FIRST,LAST,TAGS,EXTRA_DAY,END,execute
from zd import TRIALS
DEST=ROOT/'迁移验证'
PLANS={'S78':{'迁移'+k:dict(fragile=True,transfer=None if k=='基线' else k) for k in ('基线',*TRIALS)}}


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


if __name__=='__main__':
    from core_report import build
    execute('transfer.py',lambda end:build(end,transfer=True),run)
