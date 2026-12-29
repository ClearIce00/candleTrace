"""验证信号因果性、成交纪律和公开回放完整性。"""
import json,unittest
from pathlib import Path
from zd import Account,entries,eligible,PLANS
from advance_report import walk


class 检查(unittest.TestCase):
    def test_成交(self):
        self.assertTrue(eligible(10,9.8))
        self.assertFalse(eligible(10,9.79))
        self.assertFalse(eligible(10,10))
        peers=list('abcdefghij')
        bars={k:([10,11,9],[[10,10.2,10,10.1,100,1000]]*48) for k in peers}
        pool={'a':['测试',peers,True,False,[10]*9,10,500]}
        orders=entries(pool,bars,False)
        bars['a'][1][1:]=[[10.1,10.2,9.6,9.7,100,1000]]*47
        self.assertEqual(orders,entries(pool,bars,False))
        b=Account('Base')
        b.day('2025-01-02',pool,[],bars,{},orders)
        self.assertEqual(len(b.fills),1)
        self.assertEqual(b.nodes[0][1],'0940')
        self.assertIn('exit',b.book['a'])
        b.day('2025-01-03',{},[],bars,{}, {})
        self.assertFalse(b.book)
        self.assertEqual(b.nodes[1][1],'0935')

    def test_报告(self):
        data=json.loads((Path(__file__).resolve().parents[1]/'docs'/'duo.json').read_text('utf8'))
        self.assertNotIn('follow',data)
        z=data['zd']
        self.assertEqual(len(z['tests']),15)
        self.assertEqual(len(z['rows']),10)
        for label in PLANS:
            r=z['rows']['ZD-'+label]
            self.assertEqual(len(r['nodes']),r['metrics']['全期']['count'])
            held={}
            for d,t,k,side,qty,price,*_ in r['nodes']:
                bar=z['charts'][d+k][z['times'].index(t)]
                self.assertTrue(bar[2]<=price<=bar[1])
                if side=='买':
                    self.assertNotIn(k,held)
                    held[k]=d
                else:self.assertLess(held.pop(k),d)
                self.assertLessEqual(len(held),3)
        rows={k:v for k,v in z['rows'].items() if k.startswith('ZD') or k=='S78-早退基线'}
        for r in rows.values():r['metrics']['2026']['ret']=999
        self.assertEqual(z['tests'],walk(rows,lambda k:'S78-早退基线' if k in ('ZD-Base','S78-早退基线') else 'ZD-Base'))


if __name__=='__main__':unittest.main()
