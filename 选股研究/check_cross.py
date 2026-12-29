"""复查配对、隔年时点及单项试验的约束。"""
import json
import unittest
from check_advance import replay
from cross import HERE,PLANS
from cross_report import walk,control,timing


class 交叉检查(unittest.TestCase):
    def test_等待(self):
        base=replay(fragile=True)
        wait=replay(fragile=True,delay_exit=True)
        self.assertEqual(base[0],wait[0])
        self.assertEqual(base[1][1:3],['丙','0935'])
        self.assertEqual(wait[1][1:3],['丙','0950'])
        self.assertEqual(replay(support7=True),[])
        dates=[[None,'乙'],[None,'丙']]
        self.assertEqual(timing((dates,base),(dates,wait))['n'],1)

    def test_归档(self):
        data=json.loads((HERE.parent/'docs'/'duo.json').read_text('utf8'))
        self.assertNotIn('follow',data)
        rows=data['cross']['rows']
        self.assertEqual(set(rows),{s+'-'+v for s,plans in PLANS.items() for v in plans})
        for k,row in rows.items():
            if k in data['advance']['rows']:
                self.assertEqual(data['advance']['rows'][k]['metrics'],row['metrics'])
            self.assertLessEqual(row['metrics']['全期']['peak'],3)
            self.assertEqual(control(k),row['base'])
            row['metrics']['2026']['ret']=-99
        self.assertEqual(len(data['cross']['tests']),33)
        self.assertEqual(walk(rows,control),data['cross']['tests'])
        self.assertEqual(rows['S7-早退不加仓']['adds'],0)
        self.assertLess(rows['S7-早退确认']['adds'],rows['S7-早退']['adds'])


if __name__=='__main__':unittest.main()
