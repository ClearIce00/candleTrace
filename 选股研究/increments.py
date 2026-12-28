"""全市场收盘分区。优先补最新交易日，历史断档改用通达信整包。"""
import json
import os
import re
import struct
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from daily_cache import ROOT, market, daily_file, cutoff, fetch, validate
from quote_batch import batch

DAYS = ROOT/'逐日'
PACK = ROOT/'hsjday.zip'


def publish(d, rows, source, expected):
    # 整包包含长期无交易的退市代码。使用近期有效数核验，同时保留整包下限。
    past=sorted(p for p in DAYS.glob('????-??-??.json') if p.stem<d)[-5:]
    peak=max((json.loads(p.read_text('utf8'))['count'] for p in past),default=0)
    required=max(4500,expected*.90,peak*.99 if peak else expected*.93)
    if len(rows)<required:
        raise ValueError(f'{d} 有效代码不足 {len(rows)}/{expected}')
    for k,row in rows.items():
        validate([d,*row[:4],row[-1]])
    data = dict(date=d,source=source,expected=expected,previous_peak=peak,count=len(rows),rows=rows)
    tmp = DAYS/f'{d}.{os.getpid()}.tmp'
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    tmp.replace(DAYS/(d+'.json'))
    print(d,source,len(rows),'个代码',flush=True)


def files(z):
    return sorted({n.split('/')[-1][2:8] for n in z.namelist()
                   if re.fullmatch(r'(sh|sz|bj)/lday/(sh(60|68)|sz(00|30)|bj92)[0-9]{4}\.day',n)})


def latest(codes, d):
    rows = {}
    with ThreadPoolExecutor(3) as pool:
        for quotes,error in pool.map(batch,[codes[i:i+200] for i in range(0,len(codes),200)]):
            if error:
                raise ValueError(error)
            for k,r in quotes.items():
                _,day,t,c,_,o,h,l,v,a,*_ = r
                if day==d and t>='150000' and v>0 and min(o,h,l,c)>0:
                    rows[k] = [*(round(x*100) for x in (o,h,l,c)),round(a),v]
    publish(d,rows,'腾讯收盘快照',len(codes))


def calendar(z, first, end):
    raw = z.read('sh/lday/sh000001.day')
    return [f'{n//10000:04d}-{n//100%100:02d}-{n%100:02d}' for n,*_ in struct.iter_unpack('<8I',raw)
            if int(first.strftime('%Y%m%d'))<=n<=int(end.strftime('%Y%m%d'))]


def update():
    DAYS.mkdir(parents=True,exist_ok=True)
    if not PACK.exists():
        market()
    done = sorted(p.stem for p in DAYS.glob('????-??-??.json'))
    end = cutoff()
    first = date.fromisoformat(done[-1])+timedelta(days=1) if done else end-timedelta(days=8)
    if first>end:
        print('收盘分区已更新')
        return
    with zipfile.ZipFile(PACK) as z:
        codes = files(z)
        base = calendar(z, first, end)
    try:
        dates = [r[0] for r in fetch('sh000001',first,end)]
    except (OSError,KeyError,ValueError,TypeError):
        print('指数日历不可用，切换通达信')
        market()
        with zipfile.ZipFile(PACK) as z:
            dates = calendar(z, first, end)
    if not dates:
        print('没有新增交易日')
        return
    if len(dates)==1 and dates[0] not in base:
        try:
            latest(codes,dates[0])
            return
        except (ValueError,OSError) as exc:
            print('收盘快照不足，切换通达信',exc)
    if not set(dates)<=set(base):
        market()
    missing = set(dates)
    buckets = defaultdict(dict)
    with zipfile.ZipFile(PACK) as z:
        codes = files(z)
        for k in codes:
            key = ('bj' if k.startswith('92') else 'sh' if k.startswith('6') else 'sz')+k
            raw = z.read(f'{key[:2]}/lday/{key}.day')
            if not raw:
                continue
            for n,o,h,l,c,a,v,_ in struct.iter_unpack('<IIIIIfII',raw[-32*(len(dates)+10):]):
                s = str(n)
                d = s[:4]+'-'+s[4:6]+'-'+s[6:]
                if d in missing and v>0:
                    buckets[d][k] = [o,h,l,c,round(a),v]
    for d in sorted(missing):
        publish(d,buckets[d],'通达信',len(codes))
