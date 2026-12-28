"""日线缓存回归检查，不访问网络或用户行情库。"""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
import daily_cache as dc


class DailyCacheTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = patch.object(dc, 'ROOT', Path(folder.name))
        root.start()
        self.addCleanup(root.stop)
        self.path = dc.ROOT / '600519.json'

    @patch('daily_cache.fetch')
    def test_revisions(self, fetch):
        first = date(2025, 1, 1)
        row = ['2025-02-10', '10', '11', '12', '9', '200']
        fetch.return_value = [row]
        dc.sync('600519', first, date(2025, 2, 10))
        fetch.return_value = [[row[0], '10', '12', '12', '9', '220'], ['2025-02-11', *row[1:]]]
        dc.sync('600519', first, date(2025, 2, 11))
        self.assertEqual(fetch.call_args.args[1], date(2025, 2, 3))
        bars = dc.read_daily('600519')['bars']
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0][1:], [1000, 1200, 900, 1200, None, 22000])
        old = self.path.read_bytes()
        for invalid in ([row, row], [[row[0], '10', '99', '12', '9', '200']]):
            fetch.return_value = invalid
            with self.assertRaises(ValueError):
                dc.sync('600519', first, date(2025, 2, 11))
            self.assertEqual(old, self.path.read_bytes())

    @patch('daily_cache.fetch')
    def test_resume(self, fetch):
        row = ['2024-12-31', '10', '11', '12', '9', '200']
        fetch.side_effect = [[row], TimeoutError()]
        args = ('600519', date(2024, 1, 1), date(2025, 1, 3))
        with self.assertRaises(TimeoutError):
            dc.sync(*args)
        self.assertEqual(dc.read_daily('600519')['bars'][0][0], row[0])
        fetch.side_effect = None
        fetch.return_value = [row, ['2025-01-02', *row[1:]]]
        dc.sync(*args)
        self.assertEqual(fetch.call_args.args[1], date(2024, 12, 24))
        self.assertEqual(len(dc.read_daily('600519')['bars']), 2)

    def test_code(self):
        for code in ('../000001', 'abc', '123456'):
            with self.assertRaises(ValueError):
                dc.read_daily(code)


if __name__ == '__main__':
    unittest.main()
