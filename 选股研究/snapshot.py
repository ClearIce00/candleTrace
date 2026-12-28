"""固定分区、申万历史区间及预告的下载和校验。"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import zlib
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('CANDLETRACE_DATA', HERE.parent/'行情库')).resolve()/'复现2026Q3'
SPEC = json.loads((HERE/'snapshot.json').read_text(encoding='utf8'))
CURL = 'curl.exe' if os.name == 'nt' else 'curl'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def get_file(name, size, sha, remote, span=None,root=ROOT):
    dest = root/name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == size and digest(dest) == sha:
        return
    tmp = dest.with_suffix('.part')
    old = HERE/'全市场'/'base'/name
    if old.exists() and digest(old) == sha:
        shutil.copyfile(old, tmp)
        tmp.replace(dest)
        return
    for host in ['huggingface.co', 'hf-mirror.com']:
        print('下载', name, host, flush=True)
        if tmp.exists() and (span or tmp.stat().st_size >= size):
            tmp.unlink()
        offset = tmp.stat().st_size if tmp.exists() else 0
        if shutil.disk_usage(ROOT).free < size-offset+250000000:
            raise OSError('磁盘空间不足')
        cmd = [CURL, '-q', '-fsSL', '--connect-timeout', '15', '--max-time', '240',
               '--retry', '2', '--max-filesize', str(size), '-o', tmp]
        url = 'https://'+host+'/datasets/'+remote
        chunk = tmp.with_suffix('.chunk')
        while offset < size:
            end = min(size-1, offset+32*1024*1024-1)
            if subprocess.call(cmd[:-2]+['-o',chunk,'-r',span or f'{offset}-{end}',url]):
                break
            if chunk.stat().st_size != end-offset+1:
                break
            with chunk.open('rb') as src, tmp.open('ab') as out:
                shutil.copyfileobj(src, out)
            offset = end+1
            print(name, offset*100//size, '%', flush=True)
        chunk.unlink(missing_ok=True)
        if tmp.exists() and tmp.stat().st_size == size and digest(tmp) == sha:
            tmp.replace(dest)
            return
    raise ValueError('下载或摘要核验失败 '+name+'，请重试')


def announcements(first='2026-06-01',last='2026-09-30',name='预告.json'):
    dest = ROOT/name
    if dest.exists():
        return json.loads(dest.read_text(encoding='utf8'))
    events = []
    for page in range(1, 30):
        args = dict(reportName='RPT_PUBLIC_OP_NEWPREDICT', columns='ALL', pageSize=500,
                    pageNumber=page, sortColumns='SECURITY_CODE,REPORT_DATE,NOTICE_DATE',
                    sortTypes='1,1,1', source='WEB', client='WEB',
                    filter=f"""(NOTICE_DATE>='{first}')(NOTICE_DATE<='{last}')(PREDICT_TYPE="预增")(PREDICT_FINANCE="归属于上市公司股东的净利润")""")
        with urlopen('https://datacenter-web.eastmoney.com/api/data/v1/get?'+urlencode(args), timeout=25) as r:
            result = json.load(r)['result']
        if not result:
            raise ValueError('未取得预告')
        events.extend(result['data'])
        if page >= result['pages']:
            break
    if len(events) != result['count']:
        raise ValueError('预告分页不全')
    rows = sorted([r['NOTICE_DATE'][:10],r['SECURITY_CODE']] for r in events
                  if (r['PREYEAR_SAME_PERIOD'] or 0)>0 and (r['PREDICT_AMT_LOWER'] or 0)>=1.3*r['PREYEAR_SAME_PERIOD'])
    tmp = dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(rows), encoding='utf8')
    tmp.replace(dest)
    return rows


def prepare(years=None):
    ROOT.mkdir(parents=True, exist_ok=True)
    if years:
        events=[]
        for year in range(min(years)-1,max(years)+1):
            events.extend(announcements(f'{year}-01-01',f'{year}-12-31',f'预告{year}.json'))
    else:
        events = announcements()
        print('预增记录', len(events), digest(ROOT/'预告.json'), flush=True)
    if not years and digest(ROOT/'预告.json') != '56348c0602e9a546ff38c94e50f1ea54946f60a9ed098afc322a4e908283c369':
        raise ValueError('预告源与基准不一致，停止复现')
    first, last, sha, entries = SPEC['sw']
    get_file('申万.bin', last-first+1, sha, 'joshuaxql/qlib_data/resolve/ee0fa6b2299cb5e927d2df491888c84f6c9c027a/cn_data.zip', f'{first}-{last}')
    block = (ROOT/'申万.bin').read_bytes()
    sectors = []
    for offset, length in entries:
        b = block[offset-first:]
        n, extra = struct.unpack('<HH', b[26:30])
        name = b[30:30+n].decode().split('/')[-1]
        if name.endswith('.SI.txt'):
            start = 30+n+extra
            for line in zlib.decompress(b[start:start+length], -15).decode().splitlines():
                k,a,end = line.split()
                sectors.append((k[:6],a,end,name[:6]))
    if len({r[-1] for r in sectors}) != 31:
        raise ValueError('申万区间不全')
    files=SPEC['files'].copy()
    if years:
        files.update(json.loads((HERE/'years.json').read_text()))
    for name, (size, sha) in files.items():
        if years and '/' in name:
            year=int(name.split('/')[1].split('=')[-1])
            if year not in years and not (name.startswith('limit_up') and year==min(years)-1):
                continue
        get_file(name, size, sha, 'CryUshio/ashare-market-base/resolve/'+SPEC['revision']+'/base/'+name)
    return events, sectors


def extension():
    spec=json.loads((HERE/'extension.json').read_text('utf8'))
    folder=ROOT/'新增'
    for k,(size,sha) in spec['files'].items():
        get_file(k,size,sha,'CryUshio/ashare-market-base/resolve/'+spec['revision']+'/base/'+k,root=folder)
    return folder


if __name__ == '__main__':
    prepare()
