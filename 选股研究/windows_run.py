"""按自然年独立起算，使用两个完整训练年选定下一年的版本。"""
import json
import csv
import sys
import subprocess
from datetime import date
from snapshot import ROOT, HERE
from check_replica import fingerprints

FIRST = date(2022,1,1)
LAST = date(2026,12,18)


def windows(begin, end):
    if not FIRST <= begin <= end <= LAST:
        raise ValueError(f'分钟快照可选范围为 {FIRST} 至 {LAST}')
    for y in range(begin.year,end.year+1):
        a=max(begin,date(y,1,1))
        b=min(end,date(y,12,31))
        yield str(a),str(b)


def walk(parts):
    """训练指标为两年平均收益减平均回撤。排除单例和首发时间未经核验的标签。"""
    folds=[]
    for i in range(2,len(parts)):
        first,second,test=parts[i-2:i+1]
        if int(first['begin'][:4])+2!=int(test['begin'][:4]):
            continue
        if any(not p['begin'].endswith('01-01') or not p['end'].endswith('12-31') for p in [first,second]):
            continue
        a,b,c=[{r[0]:r for r in p['rows']} for p in (first,second,test)]
        for family in ('S7','S8','G'):
            keys=[k for k in a if k.startswith(family+'-') and k in b and
                  k.split('-')[1] not in ('cytag','cylag','order') and min(a[k][3],b[k][3])>=10]
            if not keys:
                continue
            def score(k):
                return (a[k][4]-a[k][5]+b[k][4]-b[k][5])/2
            winner=min(keys,key=lambda k:(-score(k),k))
            folds.append([first['begin'],second['end'],test['begin'],test['end'],winner,
                          round(score(winner),4),*c[winner][3:6],*c[family+'-base'][4:6]])
    return folds


def coverage(key,begin,end):
    if begin<'2025-11-28':
        if key=='S1-base':
            return '首板字段缺失' if end<'2025-11-28' else '首板字段部分缺失'
        if key.startswith('G-'):
            return '首板投票受限'
    return '常规'


def publish(parts):
    data=dict(parts=parts,folds=walk(parts))
    for name,cols,rows in [
        ('年度','起日 末日 策略 条件 候选 成交 收益 回撤 期末持股 覆盖',
         [[p['stats']['start'],p['stats']['end'],*r,coverage(r[0],p['stats']['start'],p['stats']['end'])] for p in parts for r in p['rows']]),
        ('滚动','训练起 训练止 测试起 测试止 版本 训练得分 测试成交 测试收益 测试回撤 基准收益 基准回撤',data['folds'])]:
        tmp=ROOT/(name+'.tmp')
        with tmp.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(cols.split())
            writer.writerows(rows)
        tmp.replace(ROOT/(name+'.csv'))
    tmp=ROOT/'区间.tmp'
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf8')
    tmp.replace(ROOT/'区间.json')
    print('区间结果',ROOT,'分段',len(parts),'滚动验证',len(data['folds']))


def run(begin,end,refresh=False):
    parts=[]
    baseline=HERE/'annual_hashes.json'
    expected=json.loads(baseline.read_text('utf8')) if baseline.exists() else {}
    for a,b in windows(begin,end):
        folder=ROOT/(a+'_'+b)
        index=folder/'汇总.json'
        if index.exists() and not refresh:
            cached=json.loads(index.read_text(encoding='utf8'))
            if len(cached['rows'])!=88 or any(not (folder/(r[0]+'.json.gz')).exists() for r in cached['rows']):
                index.unlink()
        if refresh or not index.exists():
            proc=subprocess.run([sys.executable,'-u',HERE/'reproduce.py',a,b,'--refresh'],cwd=HERE)
            if proc.returncode==42:
                print('跳过无交易日区间',a,b)
                continue
            proc.check_returncode()
        payload=json.loads(index.read_text(encoding='utf8'))
        if len(payload['rows'])!=88 or any(not (folder/(r[0]+'.json.gz')).exists() for r in payload['rows']):
            raise ValueError('年度档案不完整，请附加 --refresh 重新计算')
        hashes=fingerprints(dict(folder=folder.name,**payload),charts=False)
        ref=expected.get(folder.name)
        if ref and ref!=hashes:
            diff=sorted(k for k in ref.keys()|hashes.keys() if ref.get(k)!=hashes.get(k))
            raise ValueError('与年度基准不一致 '+folder.name+' '+','.join(diff))
        print(a,b,len(hashes),'组逐笔、权益和汇总'+('与基准一致' if ref else '结构验证通过'))
        parts.append(dict(begin=a,end=b,**payload))
    if not parts:
        raise ValueError('所选区间无交易日')
    publish(parts)


if __name__=='__main__':
    run(date.fromisoformat(sys.argv[1]),date.fromisoformat(sys.argv[2]),'--refresh' in sys.argv)
