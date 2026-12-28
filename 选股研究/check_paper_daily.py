"""日报测试使用内存账本，确保不会写入模拟账户。"""
import sys
import unittest
from unittest.mock import Mock,patch
import paper_daily as report


class 日报测试(unittest.TestCase):
    def test_成交柱开盘起算(self):
        bars=[{'000001':[0,0,0,100+i]} for i in range(48)]
        self.assertEqual(report.movement(100,'000001',bars,22),[24,27,47])
        self.assertEqual(report.movement(100,'000001',bars,46),[None,None,47])
        bars[24]={}
        self.assertEqual(report.movement(100,'000001',bars,22),[None,27,47])

    def test_几何收益(self):
        self.assertAlmostEqual(report.geometric(21,2),10)
        self.assertAlmostEqual(report.geometric(-19,2),-10)

    def test_日结门槛跨日和次日跟踪(self):
        d='2026-12-29'
        prior='2026-12-28'
        e=dict(day=d,kind='成交',code='000001',index=2,side='卖',price=100,qty=100,fee=5,cause='卖出')
        a=dict(curve=[['G',prior,900000],['G',d,990000]],events=[dict(e,day=prior),e],stats=['G',2,-1,10])
        book=dict(completed=48,ledger=dict(held={},pending={},cash=990000,pause=0),accounts={'G':a})
        state=dict(last=d,bars=47,rows=[['G-base']],watch={'G-base':[]})
        meta=dict(prior=prior,actions={},warnings=[])
        cache={('日结'+d,'账户'):state,('日结'+d,'G-base'):book,('模拟','行情'+d):meta,
               ('模拟','选股'+d):dict(daily=[d,[],'震荡']),('日报',prior):dict(rows=[dict(key='G-base',fills=[[0,'0935','000001','买',80]])])}
        market=Mock()
        market.load.side_effect=lambda g,k:{'000001':[100,101,100,100]} if g=='模拟柱' else cache[g,k]
        paper=Mock(live_accounts=[('G','base')])
        paper.candidates.return_value={'G-base':[]}
        with patch.dict(sys.modules,market_sync=market,paper=paper),patch.object(report,'baseline',return_value={}):
            with self.assertRaises(ValueError):report.build(d)
            market.write.assert_not_called()
            state['bars']=48
            row=report.build(d)['rows'][0]
            self.assertAlmostEqual(row['daily'],10)
            self.assertAlmostEqual(row['total'],-1)
            self.assertEqual(row['fees'],5)
            self.assertEqual(row['follow'][0][-1],25)
            self.assertIsNone(row['gap'])
            meta['actions']['000001']=[1,1]
            self.assertIsNone(report.build(d)['rows'][0]['follow'][0][-1])


if __name__=='__main__':
    unittest.main()
