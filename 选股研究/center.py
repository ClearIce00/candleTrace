"""本地数据任务。仅接受固定命令，区间日期先解析后传入子进程。"""
import json
import os
import subprocess
import sys
from threading import Lock
from daily_cache import ROOT as DAILY
from snapshot import ROOT, HERE, SPEC

lock = Lock()
process = None
log = ROOT/'进度.log'


def start(job, dates=()):
    global process
    if job not in ('increment','update','reproduce','years','daily','audit','quality'):
        raise ValueError('未知任务')
    extra=[]
    if dates:
        from datetime import date
        from windows_run import windows
        a,b=map(date.fromisoformat,dates)
        list(windows(a,b))
        extra=['--start',str(a),'--end',str(b)]
    with lock:
        if process and process.poll() is None:
            raise ValueError('已有任务在运行')
        ROOT.mkdir(exist_ok=True,parents=True)
        with log.open('wb') as f:
            process = subprocess.Popen([sys.executable,'-u',HERE.parent/'start.py','--'+job,*extra],
                env=dict(os.environ,PYTHONUTF8='1'),stdout=f,stderr=f,cwd=HERE.parent)
            return process


def result():
    p = ROOT/'完成.json'
    return json.loads(p.read_text(encoding='utf8')) if p.exists() else {}


def status():
    days = sorted((DAILY/'逐日').glob('????-??-??.json'))
    files = []
    manifest=SPEC['files'] | json.loads((HERE/'years.json').read_text('utf8'))
    for name,(size,sha) in manifest.items():
        path = ROOT/name
        if not path.exists():
            path = path.with_suffix('.part')
        files.append([name,size,path.stat().st_size if path.exists() else 0])
    lines = log.read_text(encoding='utf8',errors='replace').strip().splitlines() if log.exists() else []
    code = process.poll() if process else None
    report=ROOT/'区间.json'
    years=json.loads(report.read_text(encoding='utf8')) if report.exists() else None
    from audit_view import report as audit_report
    quality=ROOT/'策略质量.json'
    return dict(quality=json.loads(quality.read_text('utf8')) if quality.exists() else None,
                audit=audit_report(),years=years,files=files,days=len(days),latest=days[-1].stem if days else '未初始化',
                watch=len(list(DAILY.glob('??????.json'))),pack=(DAILY/'hsjday.zip').exists(),
                progress=lines[-1][-200:] if lines else '',busy=bool(process and code is None),
                failed=bool(code),**result())


def automatic():
    # 仅对已初始化的用户启动。服务重启后用本地日期标记防止重复同步。
    from datetime import datetime,timezone,timedelta
    from time import sleep
    marker=DAILY/'每日完成.txt'
    while True:
        now=datetime.now(timezone(timedelta(hours=8)))
        today=str(now.date())
        if now.weekday()<5 and now.hour>=17 and (DAILY/'hsjday.zip').exists() and (
                not marker.exists() or marker.read_text()!=today):
            try:
                task=start('daily')
                if task.wait()==0:
                    marker.write_text(today)
            except (OSError,ValueError) as exc:
                print('每日收盘更新延后',exc,flush=True)
        sleep(900)
