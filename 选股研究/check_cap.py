"""合成指标校验与公开三股报告复核，不依赖盘中账户。"""
import json
import unittest
from cap_report import measure,verify_limit
from cap_run import HERE,jobs


class 复算验证(unittest.TestCase):
    def test_口径(self):
        curve=[['G','甲',80,40,2],['G','乙',120,120,0]]
        fills=[['G','甲','0935','000001','买','S6',10,4,5,'首次确认',1]]
        m=measure(curve,fills,100)
        self.assertAlmostEqual(m['dd'],20)
        self.assertAlmostEqual(m['ret'],20)
        self.assertEqual(m['use'],25)
        self.assertEqual(m['peak'],2)
        self.assertEqual(m['cost'],6)
        self.assertEqual(m['empty'],1)
        self.assertAlmostEqual(m['turn'],.4)

    def test_盘中第四只即使日末平仓也报错(self):
        buys=[['G','甲','0935',str(k),'买','S6',100,10,5,'首次确认',1] for k in range(4)]
        sell=['G','甲','1000','0','卖','S6',100,10,5,'退出',1]
        with self.assertRaises(ValueError):verify_limit([['G','甲',10000,0,3]],buys+[sell])

    def test_全量档案(self):
        data=json.loads((HERE.parent/'docs'/'cap.json').read_text('utf8'))
        keys={s+'-'+v for s,v,_ in jobs()}
        self.assertEqual(len(keys),79)
        self.assertEqual(data['matched'],78)
        for rows in data['periods'].values():
            self.assertEqual(keys,set(rows))
            for old,new in rows.values():
                self.assertLessEqual(new['peak'],3)
                for m in (old,new):
                    self.assertAlmostEqual(m['fees']+m['slip'],m['cost'],places=4)
                    self.assertTrue(0<=m['use']<=100)
        for k in keys:
            for i in (0,1):
                total=1
                cost=0
                for y in range(2022,2027):
                    row=data['periods'][str(y)][k][i]
                    total*=1+row['ret']/100
                    cost+=row['cost']
                overall=data['periods']['全期'][k][i]
                self.assertAlmostEqual((total-1)*100,overall['ret'],places=4)
                self.assertAlmostEqual(cost,overall['cost'],places=4)


if __name__=='__main__':
    unittest.main()
