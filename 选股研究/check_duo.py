"""三席排序、降仓和冻结的滚动验证规则。"""
import json
import unittest
from duo import HERE,Rows,simulate
from duo_report import walk


def run(**options):
    watch=[('S8',n,str(n),'事件') for n in range(1,5)]
    market={k:[(10,11,10,10+n/10,10000,100000,10,11,9,10,10,0)]*48 for _,n,k,_ in watch}
    cfg=dict(options,three_only=True,ledger={})
    if options.get('reduce'):
        # 只改变高水位，以相同资金测试降档。
        simulate('S78',[('甲',[],'')],[],Rows(),Rows(),markets={},config=cfg)
        cfg['resume']=dict(cfg['ledger'],highwater=1100000)
    fills=Rows()
    simulate('S78',[('甲',watch,''),('乙',[],'')],[],fills,Rows(),markets={'乙':market},config=cfg)
    return fills


class 实验(unittest.TestCase):
    def test_排序和预算(self):
        a=run(allocation=20)
        b=run(allocation=20,relative_rank=True)
        c=run(allocation=20,reduce=True)
        self.assertEqual([x[3] for x in a],list('123'))
        self.assertEqual([x[3] for x in b],list('432'))
        self.assertLessEqual(abs(a[0][6]-2*c[0][6]),100)

    def test_历史报告(self):
        docs=HERE.parent/'docs'
        data=json.loads((docs/'duo.json').read_text('utf8'))
        rows=data['rows']
        self.assertEqual(len(rows),18)
        self.assertEqual(data['tests'],walk(rows))
        base=json.loads((docs/'cap.json').read_text('utf8'))['periods']['全期']
        for k,v in rows.items():
            m=v['metrics']
            total=1
            for y in range(2022,2027):total*=1+m[str(y)]['ret']/100
            self.assertAlmostEqual((total-1)*100,m['全期']['ret'],4)
            self.assertLessEqual(m['全期']['peak'],3)
            if k in ('S7-原预算','S8-原预算'):
                old=base['S7-regime' if k.startswith('S7') else 'S8-core'][1]
                for field,value in m['全期'].items():self.assertAlmostEqual(value,old[field],5)
        for k in rows:rows[k]['metrics']['2026']['ret']=10000
        self.assertEqual(data['tests'],walk(rows))


if __name__=='__main__':unittest.main()
