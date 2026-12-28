"""区间切分、样本外隔离与题材缺失回归。"""
from datetime import date
from unittest import TestCase, main
from unittest.mock import patch
from windows_run import windows, walk, FIRST, LAST
from observations import timeline
from cycle_rules import setup


class Checks(TestCase):
    def test_bounds(self):
        self.assertEqual(len(list(windows(FIRST,LAST))),5)
        with self.assertRaises(ValueError):
            list(windows(LAST,FIRST))
        self.assertEqual(list(windows(date(2023,12,29),date(2024,1,5))),
                         [('2023-12-29','2023-12-31'),('2024-01-01','2024-01-05')])

    def test_future(self):
        parts=[dict(begin=f'{y}-01-01',end=f'{y}-12-31',
                    rows=[['G-'+k,k,50,n,r,4,0] for k,n,r in
                          [('base',12,5),('other',10,10),('cytag',20,80),('tiny',9,90)]])
               for y in range(2022,2025)]
        self.assertEqual(walk(parts)[0][4],'G-other')
        parts[-1]['rows'][1][4]=-40
        self.assertEqual(walk(parts)[0][4:8],['G-other',6,10,-40])
        parts[0]['begin']='2022-02-01'
        self.assertEqual(walk(parts),[])

    def test_missing(self):
        tags=dict.fromkeys('abc',['汽车',0])
        raw={'a':tags,'b':{'a':['汽车',0]},'c':{},'d':tags}
        with patch('observations.fetch',raw.get):
            weak,coverage=timeline(list(raw),{d:set(tags) for d in raw})
        self.assertEqual(weak,[None,set(tags),None,None])
        self.assertEqual(coverage,dict(days=3,labels=7))
        gate=setup('cytag',{'d':['',None,set()]})['entry_check']
        self.assertFalse(gate('d','a',0,[],0))


if __name__=='__main__':
    main()
