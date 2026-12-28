"""固定原成交序列的成本分解，不模拟去成本后的订单变化。"""
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from snapshot import ROOT, HERE
from windows_run import FIRST,LAST,windows
from backtest import CASH


def account(folder,key):
    with gzip.open(ROOT/folder/(key+'.json.gz'),'rt',encoding='utf8') as f:
        return json.load(f)['accounts'][key.split('-')[0]]


def measure(acc):
    fees=slippage=turn=0
    buys=fast=large=0
    for e in acc['events']:
        if e['kind']!='成交':continue
        buy=e['side']=='买'
        fees+=e['fee']
        slippage+=(e['price']-e['at'])*(1 if buy else -1)*e['qty']
        turn+=e['price']*e['qty']
        if 'volume' in e:
            large+=e['qty']>e['volume']*.1
            if not e['low']<=e['price']<=e['high']:raise ValueError('越界成交')
        q=acc['events'][e['signal']]
        if (q['day'],q['index']) >= (e['day'],e['index']):raise ValueError('信号未延迟')
        if buy:buys+=1
        elif q.get('position',{}).get('locked')==q['day']:fast+=1
    net=acc['curve'][-1][2]-CASH
    return [round(x,4) if x!='' else '' for x in ((net+fees+slippage)/10000,fees/10000,slippage/10000,net/10000,turn/CASH,
            buys,fast,large if any('volume' in e for e in acc['events']) else '',acc['stats'][3])]


def original():
    import duckdb
    db=duckdb.connect(config={'threads':2,'memory_limit':'1GB'})
    records=[]
    grouped=defaultdict(list)
    for a,b in windows(FIRST,LAST):
        folder=a+'_'+b
        y=a[:4]
        rows=json.loads((ROOT/folder/'汇总.json').read_text('utf8'))['rows']
        tmp=ROOT/'待核对.csv'
        with tmp.open('w',encoding='utf8',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(['strategy','day','code','idx','price'])
            for key,*_ in rows:
                acc=account(folder,key)
                records.append([y,key,*measure(acc)])
                if not key.endswith('-base'):continue
                for e in acc['events']:
                    if e.get('price'):writer.writerow([key,e['day'],e['code'],e['index'],e['price']])
                for deal in acc['deals']:
                    grouped[key,deal['exit']].append(deal['pnl'])
        bars=(ROOT/f'5min_clean/year={y}/part-0.parquet').as_posix().replace("'","''")
        counts=dict(db.execute(f"""select strategy,count(*) filter(where price::double<low-.00001 or price::double>high+.00001)
            from read_csv(?,all_varchar=true) join '{bars}'
            on code=stock_code and day::date=date and idx::int=(hour(datetime)*60+minute(datetime)-575-if(hour(datetime)>=13,90,0))//5
            group by strategy""",[str(tmp)]).fetchall())
        for r in records:
            if r[0]==y:r.append(counts.get(r[1],0) if r[1].endswith('-base') else '')
        print(y,counts,flush=True)
        tmp.unlink()
    export('旧版诊断','年度 账户 固定成交毛收益 费用拖累 滑点拖累 净收益 双边成交额倍数 买单 当天触发退出 超柱量一成 最大回撤 原版越界成交',records)
    export('旧版退出','账户 退出原因 平仓数 盈利数 已实现盈亏元',
           [[k,c,len(v),sum(p>0 for p in v),round(sum(v),2)] for (k,c),v in sorted(grouped.items())])


def export(name,header,rows):
    with (ROOT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header.split())
        w.writerows(rows)




def compare():
    # 逐年比较相同本金起点，连续收益另列，禁止把累计收益当作年度收益。
    with (HERE.parent/'docs'/'annual.csv').open(encoding='utf-8-sig') as f:
        old={(r['起日'][:4],r['策略']):r for r in csv.DictReader(f)}
    rows=[]
    costs=[]
    for a,b in windows(FIRST,LAST):
        year=a[:4]
        reset='reset'+year if year!='2022' else 'carry2022'
        carry='carry'+year
        def read(folder):
            meta=json.loads((ROOT/folder/'汇总.json').read_text('utf8'))
            return {r[0]:r for r in meta['rows']}
        one,alltime=read(reset),read(carry)
        if len(one)!=88 or one.keys()!=alltime.keys():raise ValueError('账户不全')
        for k,r in one.items():
            x=old[year,k]
            valid=x['覆盖']!='首板字段缺失'
            diff=round(r[4]-float(x['收益']),4) if valid else ''
            rows.append([year,k,x['成交'],x['收益'] if valid else '',x['回撤'] if valid else '',*r[3:6],
                         diff,*alltime[k][3:6],x['覆盖']])
            acc=account(reset,k)
            if sum(bool(e.get('price')) for e in acc['events'])!=r[3]:raise ValueError('成交计数异常')
            costs.append([year,k,*measure(acc)])
        print('已核验',year,len(one),flush=True)
    latest=read('latest2026')
    extended=read('extend2026')
    if latest.keys()!=one.keys() or extended.keys()!=one.keys():raise ValueError('增量账户缺失')
    summary=[]
    for k in latest:
        acc=account('latest2026',k)
        curve=acc['curve']
        if len(curve)!=1207 or curve[-1][1]!='2026-12-25' or len(set(r[1] for r in curve))!=len(curve):
            raise ValueError('连续日历不完整 '+k)
        before=[r for r in curve if r[1]<='2026-12-18'][-1]
        if abs(before[2]/10000-100-alltime[k][4])>.0001:raise ValueError('续算断点权益不符')
        if sum(bool(e.get('price')) for e in acc['events'])!=latest[k][3]:raise ValueError('累计成交数量错误')
        stats=measure(acc)
        summary.append([k,*extended[k][3:6],*latest[k][3:7],stats[7]])
    export('最新账户','账户 年初重置成交 年初重置收益 年初重置回撤 连续成交 连续收益 连续回撤 持股数 超柱量一成',summary)
    export('审计对照','年度 账户 旧成交 旧收益 旧回撤 新成交 新收益 新回撤 收益变化百分点 连续累计成交 连续累计收益 连续最大回撤 旧覆盖',rows)
    export('审计成本','年度 账户 固定成交毛收益 费用拖累 滑点拖累 净收益 双边成交额倍数 买单 当天触发退出 超柱量一成 最大回撤',costs)


def failure_paths():
    # 逐笔归因仅分析平仓交易。信号到成交的价差未扣滑点和费用。
    groups=defaultdict(lambda:[0,0,0,0,0,0,0])
    for a,b in windows(FIRST,LAST):
        for code in ('S1','S2','S3','S4','S5','S6','S7','S8','G'):
            acc=account(a+'_'+b,code+'-base')
            for t in acc['deals']:
                e=acc['events'][t['sell']]
                signal=acc['events'][e['signal']]
                frozen=signal['position']['locked']==signal['day']
                gap=e['qty']*(e['at']-signal['at'])
                for name in ('全部',t['route'] if code=='G' else t['exit']):
                    r=groups[code,name,'当日冻结' if frozen else '可卖']
                    for i,value in enumerate([1,t['pnl']>0,t['pnl'],gap,t['days'],t['cost'],e['qty']*signal['at']]):
                        r[i]+=value

    export('退出路径','账户 路线或原因 触发时状态 平仓数 胜率百分比 盈亏元 信号至执行开盘价差元 平均持有天数 成本收益率百分比 价差率百分比',
        [[*key,n,round(100*w/n,2),round(p,2),round(g,2),round(days/n,2),round(100*p/cost,3),round(100*g/value,3)]
        for key,(n,w,p,g,days,cost,value) in sorted(groups.items())])


if __name__=='__main__':
    original()
    failure_paths()
