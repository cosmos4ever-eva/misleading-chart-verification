"""Fetch official files only. Resume in 32 MiB ranges, verify against the pinned HF revision."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, time, requests, os, json
ROOT=Path(__file__).resolve().parent
MODEL='Qwen/Qwen3-VL-2B-Instruct'
REV='89644892e4d85e24eaac8bacfd4f463576704203'
WEIGHTS='7de1838c87a5349b016c26a1c3f7d2bc400a3d485f95ef39a7059ffd734977a0'
OUT=Path(os.environ.get('VIS_QWEN_CACHE',str(Path.home()/'.cache'/'vis_repro'/REV)))
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base=f'https://huggingface.co/{MODEL}/resolve/{REV}/'
    api=requests.get(f'https://huggingface.co/api/models/{MODEL}/revision/{REV}?blobs=true',timeout=35)
    api.raise_for_status()
    assert api.json()['sha']==REV
    files={item['rfilename']:item for item in api.json()['siblings'] if item['rfilename'].endswith(('.txt','.json','.safetensors'))}
    fn='model.safetensors'
    assert files[fn]['lfs']['sha256']==WEIGHTS
    size=files[fn]['size']
    chunk=32*1024**2
    def fetch(task):
        name,lo,hi=task
        partial=lo is not None
        dest=OUT/(f'part-{lo:010d}' if partial else name)
        expected=hi-lo+1 if partial else files[name]['size']
        def verify(data):
            assert len(data)==expected
            if not partial:
                assert hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==files[name]['blobId']
        if dest.exists():
            verify(dest.read_bytes())
            return
        for attempt in range(6):
            try:
                u=base+name if attempt%2==0 else f'https://modelscope.cn/models/{MODEL}/resolve/master/{name}'
                headers={'Range':f'bytes={lo}-{hi}'} if partial else {}
                with requests.get(u,headers=headers,timeout=(12,70),stream=True) as r:
                    r.raise_for_status()
                    if partial:assert r.status_code==206 and r.headers.get('Content-Range')==f'bytes {lo}-{hi}/{size}'
                    data=r.content
                verify(data)
                dest.with_suffix('.tmp').write_bytes(data)
                dest.with_suffix('.tmp').replace(dest)
                return
            except Exception as e:
                print('retry',name,lo,attempt,type(e).__name__,flush=True)
                if attempt==5:raise RuntimeError(f'download {name} {lo}') from None
                time.sleep(1+attempt)
    todo=[(name,None,None) for name in files if name!=fn]
    chunks=[(fn,n,min(n+chunk,size)-1) for n in range(0,size,chunk)]
    wt=OUT/fn
    if not wt.exists():todo+=chunks
    start=time.time()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i,_ in enumerate(pool.map(fetch,todo)):
            if (i+1)%10==0:print(i+1,'/',len(todo),int(time.time()-start),'s',flush=True)
    if not wt.exists():
        digest=hashlib.sha256()
        tmp=OUT/'weights.partial'
        with tmp.open('wb') as f:
            for _,lo,_ in chunks:
                data=(OUT/f'part-{lo:010d}').read_bytes()
                digest.update(data)
                f.write(data)
        assert digest.hexdigest()==WEIGHTS
        tmp.replace(wt)
        for _,lo,_ in chunks:(OUT/f'part-{lo:010d}').unlink()
    else:
        with wt.open('rb') as f:
            digest=hashlib.sha256()
            for data in iter(lambda:f.read(1024**2*8),b''):digest.update(data)
            assert digest.hexdigest()==WEIGHTS
    (ROOT/'weights.json').write_text(json.dumps(dict(model=MODEL,revision=REV,files=files),indent=2),'utf8')
    print('verified',wt.stat().st_size,flush=True)
if __name__=='__main__':main()
