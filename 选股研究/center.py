"""本地数据任务。仅接受固定命令，子进程不接收网页参数。"""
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


def start(job):
    global process
    if job not in ('increment','update','reproduce'):
        raise ValueError('未知任务')
    with lock:
        if process and process.poll() is None:
            raise ValueError('已有任务在运行')
        ROOT.mkdir(exist_ok=True,parents=True)
        with log.open('wb') as f:
            process = subprocess.Popen([sys.executable,'-u',HERE.parent/'start.py','--'+job],
                env=dict(os.environ,PYTHONUTF8='1'),stdout=f,stderr=f,cwd=HERE.parent)


def result():
    p = ROOT/'完成.json'
    return json.loads(p.read_text(encoding='utf8')) if p.exists() else {}


def status():
    days = sorted((DAILY/'逐日').glob('????-??-??.json'))
    files = []
    for name,(size,sha) in SPEC['files'].items():
        path = ROOT/name
        if not path.exists():
            path = path.with_suffix('.part')
        files.append([name,size,path.stat().st_size if path.exists() else 0])
    lines = log.read_text(encoding='utf8',errors='replace').strip().splitlines() if log.exists() else []
    code = process.poll() if process else None
    return dict(files=files,days=len(days),latest=days[-1].stem if days else '未初始化',
                watch=len(list(DAILY.glob('??????.json'))),pack=(DAILY/'hsjday.zip').exists(),
                progress=lines[-1][-200:] if lines else '',busy=bool(process and code is None),
                failed=bool(code),**result())
