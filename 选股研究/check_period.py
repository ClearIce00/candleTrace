"""周期汇总、评分门槛与盘后清仓的回归测试。"""
import unittest
from paper_period import generate,diagnose,metrics
from analysis import performance


def item(r):
    return dict(ret=r,ref=[0,0,100,0],fees=1,fills=[['买',None,-1,0],['卖',0,1,0]])


def day(d,r,phase):
    return dict(day=d,phase=phase,rows={'G-base':item(r)},warnings=[],missing=0)


class 周期测试(unittest.TestCase):
    def test_同柱多笔买入(self):
        from check_backtest import quotes
        from backtest import simulate
        from io import StringIO
        import csv
        pool=[('S1',n,f'{n:06d}','入选') for n in range(1,7)]
        from datetime import date
        days=[(date(2026,12,28),pool,'强势'),(date(2026,12,29),[],'强势')]
        bars=[r for _,_,k,_ in pool for r in quotes('2026-12-29',k,10,'冲高')]
        for limited in (False,True):
            stats=simulate('S1',days,bars,csv.writer(StringIO()),csv.writer(StringIO()),
                           config={'three_only':limited})
            if limited:self.assertEqual(stats[4],3)
            else:self.assertGreater(stats[4],3)

    def test_跨月跨年(self):
        a=generate([day('2026-12-31',10,'强势'),day('2027-01-01',-10,'退潮')])
        self.assertEqual(a['weekName'],'2026-W53')
        self.assertAlmostEqual(a['week']['rows']['G-base']['ret'],-1)
        self.assertEqual(a['month']['rows']['G-base']['n'],1)
        self.assertEqual(len(a['week']['phases']),2)
        self.assertIsNone(a['rolling']['rows']['G-base']['score'])

    def test_评分与缺失(self):
        rows=[item(-1) for _ in range(20)]
        m=metrics(rows)
        self.assertEqual(m['timing']['买'][0],[None,0])
        score,alerts=diagnose(m,False)
        self.assertLess(score,40)
        self.assertIn('卖后30分钟上涨',alerts)
        self.assertIn('买后30分钟走弱',alerts)
        self.assertIsNone(diagnose(m,True)[0])
        self.assertIsNone(diagnose(metrics(rows[:-1]),False)[0])
        data=[day(f'2026-12-{i:02}',-1,'退潮') for i in range(1,21)]
        self.assertIsNone(generate(data,'2026-12-01')['rolling']['rows']['G-base']['score'])

    def test_旧仓不合并到同代码新交易(self):
        curve=[['G',str(i),1000000,1000000,0,0] for i in range(3)]
        events=[dict(note='',kind='信号',side='买',code='000001')]
        for i,p in enumerate([10,8,9]):
            events.append(dict(code='000001',kind='成交',side='买' if i<2 else '卖',
                               signal=0,day=str(i),price=p,qty=100,route='S6',fee=0,
                               reset_after=i==0,cause='核验'))
        deals,_=performance(curve,events)
        self.assertEqual(len(deals),1)
        self.assertEqual(deals[0]['pnl'],100)


if __name__=='__main__':
    unittest.main()
