"""核对固定季度的逐笔成交、每日权益和结果汇总。"""
import gzip
import hashlib
import json
from pathlib import Path
from center import ROOT, result


def fingerprints(meta=None, charts=True):
    out = {}
    meta = meta or result()
    folder = ROOT/meta['folder']
    for row in meta['rows']:
        key = row[0]
        with gzip.open(folder/(key+'.json.gz'),'rt',encoding='utf8') as f:
            item = json.load(f)
        acc = item['accounts'][key.split('-')[0]]
        fills = [[e[k] for k in ('day','index','code','side','price','qty','fee')] for e in acc['events'] if e.get('price')]
        if len(fills)!=row[3] or len(acc['curve'])!=meta['stats']['days']:
            raise ValueError('成交或权益数量异常 '+key)
        if charts and any(not (folder/(code+'.json.gz')).exists() for code in item['prices']):
            raise ValueError('缺少图表 '+key)
        payload = json.dumps([row,acc['curve'],fills],separators=(',',':'))
        out[key] = hashlib.sha256(payload.encode()).hexdigest()
    return out


if __name__=='__main__':
    expected = json.loads(Path(__file__).with_name('benchmark.json').read_text(encoding='utf8'))
    actual = fingerprints()
    diff = [k for k in expected.keys()|actual.keys() if expected.get(k)!=actual.get(k)]
    if diff:
        raise SystemExit('复现不一致 '+','.join(sorted(diff)))
    print(len(actual),'组汇总、每日权益与逐笔成交一致')
