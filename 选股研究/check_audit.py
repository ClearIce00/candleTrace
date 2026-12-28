"""审计版费用、成交边界与跨年断点等价性。"""
from unittest import TestCase,main
from check_backtest import fixture
from backtest import ALL,simulate,audited_fill
from dashboard import Rows


class AuditTest(TestCase):
    def test_confirmed(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from audit_run import confirmed
        with TemporaryDirectory() as folder:
            p=Path(folder)/'样本.csv'
            header='日期,代码,换手率,开板次数,来源\n'
            row='2022-01-04,000001,6.3,3,人工核对\n'
            k='2022-01-04','000001'
            p.write_text(header+row,'utf8')
            self.assertEqual(confirmed(p,2022,{k})[k],(6.3,3))
            p.write_text(header+row+row,'utf8')
            with self.assertRaises(ValueError):confirmed(p,2022,{k})

    def test_ticks(self):
        self.assertEqual(audited_fill(10,10,9,11,9,True,.001),10)
        self.assertEqual(audited_fill(10,11,10,11,9,False,.001),10)
        self.assertEqual(audited_fill(10,11,9,11,9,False,.001),9.99)

    def test_resume(self):
        _,days,minutes=fixture()
        dates=['2022-12-29','2022-12-30','2023-01-03','2023-01-04']
        convert={str(d):a for (d,_,_),a in zip(days,dates)}
        for r in minutes:r['日期']=convert[r['日期']]
        from backtest import bars
        market={d:bars([r for r in minutes if r['日期']==d]) for d in dates[1:]}
        seq=[(a,p,s) for a,(_,p,s) in zip(dates,days)]
        for k in ALL:
            def play(batch,state=None):
                fills,curve=Rows(),Rows()
                ledger={}
                stats=simulate(k,batch,[],fills,curve,markets=market,config=dict(audit=True,resume=state,ledger=ledger))
                return fills,curve,stats,ledger
            full=play(seq)
            a=play(seq[:2])
            b=play(seq[1:],a[3])
            self.assertEqual(full,(a[0]+b[0],a[1]+b[1],*b[2:]))
            for row in full[0]:
                value=row[6]*row[7]
                self.assertAlmostEqual(row[8],round(max(5,value*.0003),2)+(round(value*.001,2) if row[4]=='卖' else 0))


if __name__=='__main__':
    main()
