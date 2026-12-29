"""按年缓存候选、参照组及持仓所需的真实分钟柱。"""
import gzip,json
from snapshot import ROOT
from cap_report import TAGS
DEST=ROOT/'ZD分钟'


def read(tag):
    with gzip.open(DEST/(tag+'.gz'),'rt',encoding='utf8') as f:return json.load(f)


def run(a,b,prior,data):
    (market,idx,daily,cash,*_),topics=data
    old=read(prior)['tail'] if prior else {}
    recent=old.get('recent',[])
    out=[]
    for j,(d,_,_) in enumerate(daily[1:],6):
        prev=daily[j-6][0]
        p,top=topics.days[prev]
        if j==6 and prior:
            if prev!=old['day']:raise ValueError('候选跨年断档')
            p,top=old['pool']
        recent=recent[-14:]+[p]
        codes={k for pool in recent for k in pool}
        codes.update(k for pool in recent[-2:] for x in pool.values() for k in x[1])
        bars={}
        for k in sorted(codes):
            if k not in idx or market.refs[j,idx[k],0]<=0:continue
            seq=market[d][k]
            bars[k]=[seq[0][6:9],[x[:6] for x in seq]]
        out.append([d,p,top,bars])
    tail=dict(day=d,recent=recent,pool=topics.days[d])
    DEST.mkdir(exist_ok=True)
    dest=DEST/(b+'.gz')
    with gzip.open(dest.with_suffix('.tmp'),'wt',encoding='utf8',compresslevel=2) as f:
        json.dump(dict(days=out,tail=tail,missing=topics.missing),f,ensure_ascii=False,allow_nan=False)
    dest.with_suffix('.tmp').replace(dest)
    print(b,'缓存完成',len(out),sum(len(x[1]) for x in out),flush=True)


if __name__=='__main__':
    from zd_data import prepare
    from duo import FIRST,LAST,windows,HERE
    import sys,subprocess
    if len(sys.argv)>1:
        a,b,prior=sys.argv[1:]
        run(a,b,prior,prepare(a,b))
    else:
        prior=''
        for a,b in [*windows(FIRST,LAST),('2026-12-19',TAGS[-1])]:
            subprocess.run([sys.executable,HERE/'zd_cache.py',a,b,prior],check=True)
            prior=b
