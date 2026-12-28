"""仅分段读取行业目录，逐文件对照发布清单。"""
from pathlib import Path
import json,struct,zlib,hashlib,subprocess
base=Path('全市场')
def fetch(part,out):
    subprocess.run(['curl.exe','-fsSL','--max-time','45','--max-filesize','2000000','-r',part,'https://huggingface.co/datasets/joshuaxql/qlib_data/resolve/main/cn_data.zip','-o',str(out)],check=True)
def download():
    info=json.loads((base/'qlib.json').read_text(encoding='utf8'))
    hashes={r['path']:r['sha256'] for r in info['files'] if r['path'].startswith('cn_data/industry')}
    data=(base/'end.zip').read_bytes()
    entries={}
    for b in data.split(b'PK\x01\x02')[1:]:
        fields=struct.unpack('<6H3L5H2L',b[:42])
        name=b[42:42+fields[9]].decode()
        if name in hashes:entries[name]=(fields[-1],fields[7])
    assert len(entries)==len(hashes)==33
    start=min(x[0] for x in entries.values())
    end=max(x+y+256 for x,y in entries.values())
    fetch(f'{start}-{end}',base/'sw.part')
    data=(base/'sw.part').read_bytes()
    out=base/'申万历史'
    out.mkdir(exist_ok=True)
    for name,(off,n) in entries.items():
        b=data[off-start:]
        assert b[:4]==b'PK\x03\x04'
        j=30+sum(struct.unpack('<HH',b[26:30]))
        raw=zlib.decompress(b[j:j+n],-15)
        assert hashlib.sha256(raw).hexdigest()==hashes[name]
        (out/Path(name).name).write_bytes(raw)
    print(len(entries))
if __name__=='__main__':download()
