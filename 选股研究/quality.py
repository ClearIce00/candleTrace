"""P0.7 固定对照。禁止根据测试年度的结果回填入场参数。"""
import json
import subprocess
import sys
from pathlib import Path
from cycle_rules import leading


def support(d,k,i,bars,avg):
    if i<2 or avg<=0:
        return False
    a,b,c=bars[i-2:i+1]
    return min(a[4],b[4],c[4])>0 and c[3]>=b[3]>=a[3] and c[3]>=avg and c[3]>c[0]


def strength(d,k,i,bars,avg):
    return leading(bars,i)


def confirm(*args):
    return strength(*args) and support(*args)


# 每行依次为账户、版本、说明、盘前过滤和盘中参数。
def plans():
    cool=dict(cooldown=5)
    for s in ('G','S6','S8'):
        yield s,'base','原始规则','base',{}
        yield s,'coolfive','退出后冷却五个交易日','base',cool
    for route in ('S6','S3','S7'):
        yield 'G',{'S6':'nosix','S3':'nothree','S7':'noseven'}[route],'禁止执行'+route,'base',dict(exclude=[route])
    yield 'G','quality','G-Quality · 禁用S6执行并冷却五日','base',dict(cool,exclude=['S6'])
    yield 'S6','relative','连续两柱行业非负、超额至少两点且不减','base',dict(entry_check=strength)
    yield 'S6','support','三柱有量收盘不降、末柱收阳站上均价','base',dict(entry_check=support)
    yield 'S6','confirm','相对强度与承接双确认','base',dict(entry_check=confirm)
    yield 'S6','rebuild','S6-Rebuild · 双确认并冷却五日','base',dict(cool,entry_check=confirm)
    yield 'S8','regime','两日上涨占比过半且非退潮','regime',{}
    yield 'S8','core','S8-Core · 环境过滤并冷却五日','regime',cool


def run(refresh=False):
    from snapshot import ROOT
    prior=''
    keys={s+'-'+v for s,v,*_ in plans()}
    from windows_run import FIRST,LAST,windows
    periods=[('study',a,b) for a,b in windows(FIRST,LAST)]
    periods.append(('final','2026-12-19','2026-12-25'))
    for mode,a,b in periods:
        folder=ROOT/(mode+a[:4])
        index=folder/'汇总.json'
        if not index.exists() or any(not (folder/(k+'.json.gz')).exists() for k in keys):
            refresh=True
        if prior and index.exists() and index.stat().st_mtime_ns<(ROOT/prior/'汇总.json').stat().st_mtime_ns:
            refresh=True
        if refresh:
            subprocess.run([sys.executable,'-u',Path(__file__).resolve(),'part',mode,a,b,prior],check=True)
        if {r[0] for r in json.loads(index.read_text('utf8'))['rows']}!=keys:
            raise ValueError('实验账户不完整，请使用 --refresh')
        prior=folder.name


if __name__=='__main__':
    if sys.argv[1:2]==['part']:
        import reproduce
        reproduce.run(sys.argv[3:5],sys.argv[2],sys.argv[5] or None)
    else:
        run('--refresh' in sys.argv)
        from quality_report import build
        build()
