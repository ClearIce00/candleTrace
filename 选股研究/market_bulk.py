"""公共行情分区断点下载。固定快照版本，核对长度与发布摘要。"""
import urllib.request as http,hashlib,shutil
from market_sync import BASE,time,write
from history import query
repo='CryUshio/ashare-market-base'
version='7943d4c4460117f7e6e933384e286b5e52c88afa'
def download(item,source=repo,revision=version):
    name=item['rfilename']
    dest=BASE/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():return
    tmp=dest.with_suffix('.part')
    size=item['size']
    for wait in (2,6,15,30):
        offset=tmp.stat().st_size if tmp.exists() else 0
        if offset==size:break
        if shutil.disk_usage(BASE).free<size-offset+2_000_000_000:raise OSError('磁盘空间不足')
        try:
            url=f'https://huggingface.co/datasets/{source}/resolve/{revision}/{name}'
            req=http.Request(url,headers={'Range':f'bytes={offset}-'} if offset else {})
            with http.urlopen(req,timeout=60) as r:
                if r.status==206 and not r.headers['Content-Range'].startswith(f'bytes {offset}-'):raise ValueError('续传起点不匹配')
                with tmp.open('ab' if r.status==206 else 'wb') as f:shutil.copyfileobj(r,f,1024*1024)
            if tmp.stat().st_size==size:break
        except OSError as e:
            print(name,str(e)[:100])
            time.sleep(wait)
    if not tmp.exists() or tmp.stat().st_size!=size:raise ValueError('下载不完整 '+name)
    digest=hashlib.sha256()
    with tmp.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):digest.update(chunk)
    if digest.hexdigest()!=item['lfs']['sha256']:raise ValueError('摘要不符 '+name)
    tmp.replace(dest)
    print(name,size)
if __name__=='__main__':
    meta=query(f'https://huggingface.co/api/datasets/{repo}/revision/{version}?blobs=true')
    write('统计','批量来源',meta)
    files={r['rfilename']:r for r in meta['siblings']}
    for key in ['stock_concept','limit_up/2026/limit_up','limit_up/2025/limit_up','stock_basic','5min_clean/year=2026/part-0','5min_clean/year=2025/part-0','valuation','daily','fundamentals']:
        download(files['base/'+key+'.parquet'])
    source='dwjoeikr/cn-ashare-1min'
    revision='872912736ee7ff2925d3cb4dc382838877505d9f'
    meta=query(f'https://huggingface.co/api/datasets/{source}/revision/{revision}?blobs=true')
    write('统计','dwjoeikr',meta)
    for item in meta['siblings']:
        if '/BJ/' in item['rfilename']:download(item,source,revision)
