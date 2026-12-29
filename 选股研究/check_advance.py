"""独立开关、成交时点及冻结样本口径检查。"""
import json
import unittest
from duo import HERE,Rows,TIMES,simulate
from advance_report import walk,next_open


def replay(**options):
    def bar(c):
        return (10,10.5,9.9,c,1000,10000,10,11,9,10,10,0)
    seq=[('甲',[('S7',1,'000001','业绩')],''),('乙',[],''),('丙',[],'')]
    bars=[bar(10.1)]*3+[bar(9.95)]*45
    market={'乙':{'000001':bars},'丙':{'000001':[bar(10)]*48}}
    fills=Rows()
    # 次日昨收与日末标记保持连续。
    bars[-1]=bar(10)
    simulate('S7',seq,[],fills,Rows(),markets=market,config=dict(options,three_only=True))
    return fills


class 验证(unittest.TestCase):
    def test_建仓和冻结(self):
        a=replay()
        small=replay(probe=True)
        self.assertLessEqual(abs(a[0][6]-2*small[0][6]),100)
        early=replay(fragile=True)
        self.assertEqual(early[1][1:3],['丙',TIMES[0]])
        self.assertEqual(early[1][9],'首三柱承接失败')
        self.assertEqual(len(a),1)
        self.assertEqual(next_open(['乙','丙'],early),[1,1])
        self.assertEqual(next_open(['乙','丙'],a),[0,1])

    def test_归档(self):
        result=json.loads((HERE.parent/'docs'/'duo.json').read_text('utf8'))
        self.assertNotIn('follow',result)
        data=result['advance']
        rows=data['rows']
        self.assertEqual(len(rows),7)
        self.assertEqual(len(data['tests']),15)
        self.assertEqual(rows['S7-不加仓']['adds'],0)
        self.assertGreater(rows['S7-早退']['early'],0)
        for k in ('S7-原预算','S78-动态'):
            self.assertEqual(rows[k]['metrics'],result['rows'][k]['metrics'])
        for r in rows.values():
            self.assertLessEqual(r['metrics']['全期']['peak'],3)
            r['metrics']['2026']['ret']=999
        self.assertEqual(walk(rows),data['tests'])


if __name__=='__main__':unittest.main()
