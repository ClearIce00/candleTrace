"""实验入场条件只使用截至信号柱的数据。"""
import unittest
from quality import plans, confirm, support


class 入场测试(unittest.TestCase):
    def test_对照(self):
        cfg={(s,v):c for s,v,_,_,c in plans()}
        self.assertEqual(len(cfg),16)
        for s in ('G','S6','S8'):
            self.assertEqual(cfg[s,'base'],{})
        self.assertEqual(cfg['G','quality'],dict(exclude=['S6'],cooldown=5))

    def test_双确认(self):
        bars=[[100,105,99,p,1,0,100,0,0,0,0,1] for p in (101,104,105,90)]
        self.assertTrue(confirm('',0,2,bars,102))
        self.assertFalse(support('',0,1,bars,102))
        self.assertFalse(confirm('',0,2,bars,106))
        bars[2][11]=4
        self.assertFalse(confirm('',0,2,bars,102))
        self.assertTrue(support('',0,2,bars,102))
        bars[1][4]=0
        self.assertFalse(support('',0,2,bars,102))


class 验证测试(unittest.TestCase):
    def test_跨年(self):
        from quality_report import annual,CASH
        a=dict(events=[],curve=[['G','2022-12-30',CASH*2],['G','2023-01-03',CASH*1.5]])
        self.assertEqual(annual(a)[2023],(-25,25,0))

    def test_测试期不参与排名(self):
        from quality_report import folds
        data={s+'-'+v:{y:(r,2,12) for y in range(2022,2027)}
              for s in ('G','S6','S8') for v,r in [('base',1),('test',3)]}
        data['G-test'][2024]=(-99,99,0)
        chosen=[k for y,k,_,win,*_ in folds(data) if y==2024 and win]
        self.assertIn('G-test',chosen)
        self.assertIn('G-base',[k for y,k,_,win,*_ in folds(data) if y==2025 and win])

    def test_首卖信号与成交日区分(self):
        from quality_report import split
        a=dict(events=[dict(entry={}),dict(signal=0),dict(day='周一',cause='止损'),
                       dict(day='周二',signal=2),dict(day='周三',signal=2)],
               deals=[dict(buy=1,sell=4,partial=[3],day='周一',pnl=-1)])
        self.assertEqual(len(split(a)['当日亏损']),1)


if __name__=='__main__':
    unittest.main()
