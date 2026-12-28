"""审计版单年独立与连续账户共用撮合逻辑。"""
import json
import subprocess
import sys
from snapshot import ROOT,HERE


def confirmed(path,year,boards):
    """仅在已核实的涨停日允许真实开板次数替换代理。"""
    import csv
    from datetime import date
    result={}
    if not path.exists():return result
    with path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            d=date.fromisoformat(row['日期'])
            if d.year!=year:continue
            key=str(d),row['代码']
            turn,opens=float(row['换手率']),int(row['开板次数'])
            if key not in boards or key in result or not 0<=turn<=1000 or opens<0 or not row['来源'].strip():
                raise ValueError('首板补录无效或重复 '+str(key))
            result[key]=(turn,opens)
    return result


def recover(db,m,year,boards):
    # 首封所在柱内无法识别二次开板，只统计此后完整五分钟柱。
    sql=f"""
    with z as (
        select 代码 k,日期::date d,coalesce(涨停价,收盘价) u,是否回封 flag,
        greatest(0,ceil((epoch(首次封板时间::time)-34200)/300)) n
        from {m.board_sql} where year(日期)={year} and 首次封板时间 between '09:25:00' and '11:30:00'
    ), bars as (
        select stock_code k,date d,low,volume,
        (hour(datetime)*60+minute(datetime)-570-if(hour(datetime)>=13,90,0))//5 i
        from '{m.source}/5min_clean/year={year}/part-0.parquet'
    ), stable as (
        select z.k,z.d,z.flag from z join bars using(k,d)
        where i>n group by z.k,z.d,z.flag,n,u
        having count(*)=48-n and min(low)>=u-.001 and min(volume)>0
    )
    select s.k,s.d,s.flag,v.turn from stable s join '{m.source}/valuation.parquet' v
        on s.k=v.stock_code and s.d=v.date where v.turn>0
    """
    proxies=set()
    verified=wrong=0
    for k,d,flag,turn in db.sql(sql).fetchall():
        key=str(d),k
        if flag is None:
            boards[key]=(turn,False)
            proxies.add(key)
        else:
            verified+=1
            wrong+=int(flag)
    return proxies,dict(inferred=len(proxies),checked=verified,reopened=wrong)


def run(mode,refresh=False):
    from windows_run import FIRST,LAST,windows
    if mode not in ('reset','carry'):raise ValueError('无效审计模式')
    prior=None
    rebuild=refresh
    for a,b in windows(FIRST,LAST):
        if mode=='reset' and a[:4]=='2022':
            # 第一年的两个账户完全相同，共用一份档案。
            continue
        key=mode+a[:4]
        folder=ROOT/key
        index=folder/'汇总.json'
        if (not index.exists() or len(list(folder.glob('*.json.gz')))!=88 or
                (prior and index.stat().st_mtime<(ROOT/prior/'汇总.json').stat().st_mtime)):
            rebuild=True
        if rebuild:
            subprocess.run([sys.executable,'-u',HERE/'audit_run.py','part',mode,a,b,prior or ''],check=True,cwd=HERE)
        if len(json.loads(index.read_text('utf8'))['rows'])!=88:
            raise ValueError('账户数量不完整')
        if mode=='carry':
            prior=key
        else:
            rebuild=refresh


if __name__=='__main__':
    if sys.argv[1]=='part':
        import reproduce
        reproduce.run(sys.argv[3:5],sys.argv[2],sys.argv[5] if sys.argv[2] in ('carry','latest','extend') and len(sys.argv)>5 and sys.argv[5] else None)
    else:
        fresh='--refresh' in sys.argv
        if sys.argv[1]=='all':
            run('carry',fresh)
            run('reset',fresh)
            for target,base in [('latest','carry2026'),('extend','reset2026')]:
                folder=ROOT/(target+'2026')
                meta=folder/'汇总.json'
                if (fresh or not meta.exists() or len(list(folder.glob('*.json.gz')))!=88 or
                        meta.stat().st_mtime<(ROOT/base/'汇总.json').stat().st_mtime):
                    subprocess.run([sys.executable,'-u',HERE/'audit_run.py','part',target,'2026-12-19','2026-12-25',base],check=True,cwd=HERE)
            from diagnosis import compare
            compare()
        else:
            run(sys.argv[1],fresh)
