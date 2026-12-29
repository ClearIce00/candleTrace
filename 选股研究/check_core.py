"""高低开分类、观察账户隔离以及离线归档验证。"""
import json
import unittest
from core_live import start,advance
from core_report import control,walk
from core_run import HERE
from cap_run import Rows,simulate


def bars(opening=10):
    def bar(c,o=10):
        return (o,max(o,c),min(o,c),c,1000,10000,10,11,9,10,10,0)
    return {'乙':{'000001':[bar(10.1)]*3+[bar(9.95)]*44+[bar(10)]},
            '丙':{'000001':[bar(opening,opening)]+[bar(10)]*47}}


def sample():
    return dict(daily=['甲',[['S7',1,'000001','业绩']],'平稳'],breadth=[.6,.6])


class 核心(unittest.TestCase):
    def test_缺口分类(self):
        for mode in ('低开','高开'):
            for price in (9.2,9.9,10.1):
                fills=Rows()
                simulate('S78',[sample()['daily'],('乙',[],''),('丙',[],'')],[],fills,Rows(),
                         config=dict(fragile=True,gap_wait=mode),markets=bars(price))
                wait=price>9.3 and (price<10)==(mode=='低开')
                self.assertEqual(fills[-1][2],'0950' if wait else '0935')

    def test_隔离与重放(self):
        item=sample()
        prev=start(item)
        meta=dict(d='乙',prior='甲',count=4,actions={})
        state=advance(prev,item,meta,bars()['乙'])
        self.assertEqual(state,advance(prev,item,meta,bars()['乙']))
        for k,r in state['rows'].items():
            self.assertFalse(prev['rows'][k]['ledger'])
            self.assertEqual(len(r['ledger']['held']),1)
            self.assertEqual(len(r['ledger']['pending']),1)
        meta.update(count=48)
        close=advance(prev,item,meta,bars()['乙'])
        item['daily']=['乙',[],'平稳']
        after=advance(close,item,dict(d='丙',prior='乙',count=1,actions={}),bars()['丙'])
        for k,r in after['rows'].items():
            self.assertEqual(bool(r['ledger']['held']),k.endswith('高开等待'))
        later=advance(close,item,dict(d='丙',prior='乙',count=4,actions={}),bars()['丙'])
        self.assertTrue(all(not r['ledger']['held'] for r in later['rows'].values()))

    def test_归档(self):
        data=json.loads((HERE.parent/'docs'/'duo.json').read_text('utf8'))
        self.assertNotIn('follow',data)
        rows=data['core']['rows']
        self.assertEqual(len(rows),14)
        self.assertEqual(len(data['core']['tests']),36)
        for k,r in rows.items():
            self.assertLessEqual(r['metrics']['全期']['peak'],3)
            if k.endswith('不加仓'):self.assertEqual(r['adds'],0)
            r['metrics']['2026']['ret']=999
        self.assertEqual(walk(rows,control),data['core']['tests'])


if __name__=='__main__':unittest.main()
