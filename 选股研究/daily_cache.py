"""独立的真实日线库。保留原有固定区间研究快照。"""
import json
import math
import os
import re
import subprocess
import struct
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / '行情库'
PACK = 'https://data.tdx.com.cn/vipdoc/hsjday.zip'
DEFAULT = ['000001', '600519', '300750', '688981']


def cutoff():
    now = datetime.now(timezone(timedelta(hours=8)))
    return now.date() - timedelta(days=int(now.hour < 17))


def symbol(code):
    if not re.fullmatch(r'(60|68|00|30|92)[0-9]{4}', code):
        raise ValueError('请输入沪深京六位股票代码')
    return ('bj' if code.startswith('92') else 'sh' if code.startswith('6') else 'sz') + code


def fetch(key, first, last):
    url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={key},day,{first},{last},640,'
    for attempt in range(3):
        try:
            with urlopen(url, timeout=8) as response:
                return json.load(response)['data'][key]['day']
        except (OSError, KeyError, ValueError, TypeError):
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def validate(row):
    d, o, h, l, c, v = row
    date.fromisoformat(d)
    if not (0 < l <= min(o, c) <= max(o, c) <= h and v >= 0):
        raise ValueError(f'{d} 价格或成交量异常')


def sync(code, first, last):
    key = symbol(code)
    if key.startswith('bj'):
        raise ValueError('北交所请使用 --market')
    ROOT.mkdir(exist_ok=True)
    path = ROOT / (code + '.json')
    cache = json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    saved = cache.get('bars', [])
    begin = min(first, date.fromisoformat(cache['start'])) if saved else first
    for row in saved:
        validate(row)
    bars = {r[0]: r for r in saved}
    if saved:
        # 允许向前扩展历史，向后更新重取最近七天以吸收修订。
        if first >= date.fromisoformat(cache['start']):
            first = max(begin, date.fromisoformat(max(bars)) - timedelta(days=7))
    changed = 0
    while first <= last:
        end = min(first + timedelta(days=365), last)
        rows = fetch(key, first, end)
        batch = {}
        for raw in rows:
            d, o, c, h, l, v = raw[:6]
            if not str(first) <= d <= str(end) or d in batch:
                raise ValueError('返回日期越界或重复')
            row = [d, *(round(float(p)*100) for p in (o, h, l, c)), round(float(v)*100)]
            validate(row)
            batch[d] = row
        if not batch and (not bars or (end-first).days > 14):
            raise ValueError(f'{first} 至 {end} 无日线，请检查上市日期和代码')
        changed += sum(bars.get(d) != row for d, row in batch.items())
        bars.update(batch)
        tmp = path.with_suffix(f'.{os.getpid()}.tmp')
        # 向前扩展中断时不能把未完成区间标成已覆盖。
        start = cache['start'] if saved and end < last else str(begin)
        try:
            tmp.write_text(json.dumps(dict(start=start, bars=[bars[d] for d in sorted(bars)])), encoding='utf8')
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
        first = end + timedelta(days=1)
    print(f'{code}  共 {len(bars)} 日，新增或修订 {changed} 日，最新 {max(bars)}', flush=True)


def market():
    """整包按版本更新，校验通过后才替换旧包。"""
    ROOT.mkdir(exist_ok=True)
    path = ROOT / 'hsjday.zip'
    tag = ROOT / 'etag.txt'
    curl = ['curl.exe' if os.name == 'nt' else 'curl', '-q', '-fsS', '--connect-timeout', '15', '--max-time', '900']
    header = subprocess.check_output([*curl, '-I', PACK]).decode('latin1')
    etag = re.search(r'(?im)^etag:[ ]*("[^"\r\n]+")', header)
    length = re.search(r'(?im)^content-length:[ ]*([0-9]+)', header)
    if not etag or not length or int(length[1]) < 10000000:
        raise ValueError('未取得通达信数据包版本，请稍后重试')
    version = etag[1]
    size = int(length[1])
    if path.exists() and path.stat().st_size == size and tag.exists() and tag.read_text() == version:
        print('沪深京日线包没有更新')
        return
    tmp = ROOT / 'hsjday.part'
    marker = ROOT / 'part.txt'
    if not marker.exists() or marker.read_text() != version:
        tmp.unlink(missing_ok=True)
        marker.write_text(version)
    if not tmp.exists() or tmp.stat().st_size < size:
        print('下载沪深京日线包，请保留至少 1 GB 可用空间', flush=True)
        subprocess.run([*curl, '-H', 'If-Match: '+version, '-C', '-', '-o', tmp, PACK], check=True)
    if tmp.stat().st_size != size:
        tmp.unlink()
        raise ValueError('行情包长度不符')
    try:
        with zipfile.ZipFile(tmp) as z:
            if len(z.namelist()) < 4500 or z.testzip():
                raise ValueError('行情包不完整')
            for code in DEFAULT:
                daily_file(z, code)
    except (ValueError, KeyError, zipfile.BadZipFile):
        tmp.unlink()
        raise
    tag.unlink(missing_ok=True)
    tmp.replace(path)
    tag.write_text(version)
    marker.unlink(missing_ok=True)
    print('沪深京日线包已更新')


def daily_file(z, code):
    key = symbol(code)
    raw = z.read(f'{key[:2]}/lday/{key}.day')
    if not raw or len(raw) % 32:
        raise ValueError('日线文件长度异常')
    bars = []
    for day, o, h, l, c, amount, v, _ in struct.iter_unpack('<IIIIIfII', raw):
        d = str(day)
        row = [d[:4]+'-'+d[4:6]+'-'+d[6:], o, h, l, c, v]
        validate(row)
        if not math.isfinite(amount) or amount < 0:
            raise ValueError('成交额异常')
        bars.append([*row[:5], round(amount), v])
    return bars


def read_source(code, source):
    symbol(code)
    path = ROOT / (code+'.json')
    pack = ROOT / 'hsjday.zip'
    if path.exists() and source != 'tdx':
        rows = json.loads(path.read_text(encoding='utf8'))['bars']
        for row in rows:
            validate(row)
        return dict(source='腾讯自选股', bars=[[*r[:5], None, r[5]] for r in rows])
    if pack.exists() and source != 'qq':
        try:
            with zipfile.ZipFile(pack) as z:
                return dict(source='通达信', bars=daily_file(z, code))
        except (KeyError, zipfile.BadZipFile) as exc:
            raise ValueError('日线包缺失该股或文件损坏') from exc
    if source == 'tdx' or code.startswith('92'):
        raise ValueError('请在项目根目录运行 py start.py --market')
    raise ValueError('未找到缓存，请在项目根目录运行 py start.py --update --codes '+code)

def read_daily(code, source="auto"):
    result = read_source(code, source)
    if source == 'auto':
        last = result['bars'][-1][0]
        for p in sorted((ROOT/'逐日').glob('????-??-??.json')):
            if p.stem > last:
                row = json.loads(p.read_text(encoding='utf8'))['rows'].get(code)
                if row:
                    result['bars'].append([p.stem,*row])
        if result['bars'][-1][0] != last:
            result['source'] += ' + 逐日收盘'
    return result
