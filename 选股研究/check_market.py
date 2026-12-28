"""逐笔对账、核验五分钟成交并发布对照报告。"""
from market_minutes import days,BASE,idx,matrix,load,write,dates,np
from market_sync import ROOT
from backtest import ALL,CASH,TIMES
from collections import defaultdict,Counter
import csv,gzip,json,sys

def check(s,a,prices,refs):
    cash=CASH
    pos={}
    ledger=defaultdict(list)
    for i,e in enumerate(a['events']):
        q=a['events'][e['signal']]
        assert e['code']==q['code'] and q['checks']
        if e['kind']=='成交':
            assert q['kind']=='信号' and (e['day'],e['index'])>(q['day'],q['index'])
            assert q['route']==e['route']
            raw=prices[days.index(e['day']),idx[e['code']],e['index']]
            assert raw[4]>0 and raw[5]>0 and raw[0]==e['at']
        ledger[e['day']].append(e)
    assert [r[1] for r in a['curve']]==days
    for _,d,nav,balance,count,*_ in a['curve']:
        for e in ledger[d]:
            k=e['code']
            if e['kind']=='权益':
                cash+=e['credit']
                pos[k]=e['position']['qty']
            if e['kind']!='成交':continue
            sign=1 if e['side']=='买' else -1
            if sign<0:
                assert d>a['events'][e['signal']]['position']['locked'] and pos[k]==e['qty']
            pos[k]=pos.get(k,0)+sign*e['qty']
            if pos[k]==0:del pos[k]
            v=e['price']*e['qty']
            fee=max(5,.0003*v)+(.0005*v if sign<0 else 0)
            assert abs(e['fee']-fee)<=.00501
            cash-=sign*v+fee
            assert abs(cash-e['cash'])<.006
        assert count==len(pos) and abs(cash-balance)<.006
        assert abs(nav-cash-sum(n*refs[days.index(d),idx[k],5] for k,n in pos.items()))<.006
    assert a['stats'][1]==sum(e['kind']=='成交' for e in a['events'])
    assert len(a['deals'])==sum(e['kind']=='成交' and e['side']=='卖' for e in a['events'])
    print(s,len(days),'日通过，成交',a['stats'][1],'笔',flush=True)

def report(publish):
    result=load('统计','试算')
    assert set(result)==set(ALL) and len(days)==242
    old=json.loads(gzip.decompress((ROOT/'年度结果'/'annual.json.gz').read_bytes()))['accounts']
    prices=matrix()
    refs=np.load(BASE/'参考矩阵.npy',mmap_mode='r')
    coverage=load('统计','分时核验')
    stats=load('统计','筛选质量')
    rows=[]
    with (BASE/'成交核查.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('策略 日期 代码 方向 路线 信号日期 信号柱末 成交柱末 成交价 股数 费用 触发原因 入选依据 逐条核验'.split())
        for s in ALL:
            a=load('试算',s)['accounts'][s]
            check(s,a,prices,refs)
            for e in a['events']:
                if e['kind']!='成交':continue
                q=a['events'][e['signal']]
                w.writerow([s,e['day'],e['code'],e['side'],e['route'],q['day'],TIMES[q['index']],TIMES[e['index']],e['price'],e['qty'],e['fee'],e['cause'],q.get('note',''),json.dumps(q['checks'],ensure_ascii=False)])
            prev=old[s]['stats']
            _,n,r,dd,held=a['stats']
            c=result[s]['coverage']
            assert a['stats']==result[s]['stats'] and c['候选']==load('统计','筛选')[s]
            rows.append([s,f'{prev[2]:.2f}%',f'{r:.2f}%',f'{r-prev[2]:+.2f}',f'{prev[3]:.2f}%',f'{dd:.2f}%',prev[1],n,c['候选'],c.get('无成交柱',0),c.get('成交额不全',0),c.get('无题材涨幅',0),held])
    header='策略 样本收益 试算收益 差值百分点 样本回撤 试算回撤 样本成交 试算成交 试算候选 无柱 缺额 无行业 期末持股'.split()
    with (BASE/'同期对照.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerows([header,*rows])
    text=['# 沪深京公开数据覆盖试算与 46 股样本对照','',
          '2025-12-26 至 2026-12-25，242 个交易日。期初各 100 万，净值含费用和未卖出持仓。收益差直接用未展示舍入前的账户收益计算。覆盖试算存在数据缺口，不能视作完整原版或实盘收益。','',
          '| '+' | '.join(header)+' |','|'+'---|'*len(header)]
    text.extend('| '+' | '.join(map(str,r))+' |' for r in rows)
    text.extend(['','[打开全市场页](http://127.0.0.1:8766/#market) · [逐笔成交和交易逻辑](全市场/成交核查.csv) · [同期对照表](全市场/同期对照.csv) · [口径和复现](全市场说明.md)','',
        f"日线包覆盖 5,615 个代码，基础筛选通过 {stats['入池基础股日']:,} 股日，有历史原因标签 {stats['有标签股日']:,} 股日，均含预热。共 {stats['无风险警示字段']:,} 股日缺少风险警示字段。推断未开板 {stats['由未回封推断零开板']:,} 条，开板数缺报 {stats['开板缺报']:,} 条，未匹配封板记录 {stats['涨停无匹配']:,} 条。",'',
        f"已映射 {coverage['实柱']:,} 根五分钟柱，{coverage['缺分时股日']:,} 股日有日线成交但无分时，{coverage['缺成交额股日']:,} 股日缺部分成交额。表内缺口按候选人次统计，允许重叠，无行业只统计需要板块涨幅的策略。",'',
        '主行业分组使用已知快照日期 '+ '、'.join(coverage['行业快照'])+'。题材来自近 60 日涨停原因。S7 仅财报，S8 仅预增。收益变化同时受股票池与字段覆盖变化影响。','',
        '已核验各账户每日现金、持仓股数、收盘权益、成交时序、T+1、成交柱开盘价、手续费及交易逻辑关联。'])
    (ROOT/'全市场试算记录.md').write_text('\n'.join(text),encoding='utf8')
    if publish:write('统计','发布',result)

if __name__=='__main__':report('--publish' in sys.argv)
