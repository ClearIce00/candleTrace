"""显式执行盘后模拟清仓。操作前关闭本地行情服务，保留原始日结及日报。"""
from market_sync import load,write,path
from paper import live_accounts


def flatten(day):
    group='空仓'+day
    state=load('盘中模拟','账户')
    if state['last']!=day or state['bars']!=48 or not path('日报',day).exists():
        raise ValueError('仅可清理已经生成日报的最后一个完整交易日')
    if load('模拟','交易日')[-1]!=day or path(group,'账户').exists():
        raise ValueError('日期不匹配或已有空仓基准')
    if state!=load('日结'+day,'账户'):
        raise ValueError('当前账户与日结不一致')
    keys={s+'-'+v for s,v in live_accounts}
    if keys!={r[0] for r in state['rows']}:raise ValueError('账户不完整')
    for row in state['rows']:
        key=row[0]
        book=load('日结'+day,key)
        if book!=load('盘中模拟',key):raise ValueError('账户有未归档变动 '+key)
        ledger=book['ledger']
        acc=book['accounts'][key.split('-')[0]]
        last=acc['curve'][-1]
        nav=last[2]
        if abs(ledger['cash']+sum(p['qty']*p['mark'] for p in ledger['held'].values())-nav)>.02:
            raise ValueError('净值不平 '+key)
        ledger.update(cash=nav,last=nav,held={},pending={})
        if acc['events']:acc['events'][-1]['reset_after']=True
        last[3],last[4],last[7]=nav,0,''
        acc['stats'][4]=0
        row[3],row[4],row[5]=acc['stats'],last,0
        write(group,key,book)
    state.update(flat=day,signals=[])
    write(group,'账户',state)
    write('模拟','空仓基准',day)
    for key in sorted(keys):
        write('盘中模拟',key,load(group,key))
    write('盘中模拟','账户',state)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--day',required=True)
    flatten(parser.parse_args().day)
