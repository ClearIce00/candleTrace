"""核验固定版本的旧期分钟和封板分区，不读取当前行业成分。"""
from market_bulk import download
from market_sync import load,BASE
from hashlib import sha256
files={x['rfilename']:x for x in load('统计','批量来源')['siblings']}
for year in (2024,2023,2022):
    for filename in (f'base/limit_up/{year}/limit_up.parquet',f'base/5min_clean/year={year}/part-0.parquet'):
        item=files[filename]
        download(item)
        h=sha256()
        with (BASE/filename).open('rb') as f:
            for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
        assert h.hexdigest()==item['lfs']['sha256']
        print(filename,'核验通过',flush=True)
