from pathlib import Path
import os,sys,requests,json,threading,io,concurrent.futures as cf
from PIL import Image
os.chdir(Path(__file__).parent)
data=json.loads(Path('misviz.json').read_text('utf8'))
mode=sys.argv[1] if len(sys.argv)>1 else 'direct'
Path('img').mkdir(exist_ok=True)
local=threading.local()
def get(x):
    p=Path(x['image_path'])
    if p.exists():return 'cached'
    try:
        if not hasattr(local,'s'):local.s=requests.Session()
        u=x['wayback_image_url' if mode in ('archive','raw') else 'image_url']
        if mode=='raw' and u:u=u.replace('/https://','id_/https://').replace('/http://','id_/http://')
        if mode=='archive' and u:u=u.replace('/https://','im_/https://').replace('/http://','im_/http://')
        if not u:return 'missing url'
        r=local.s.get(u,timeout=(6,12))
        if r.status_code!=200:return str(r.status_code)
        im=Image.open(io.BytesIO(r.content))
        im.load()
        if im.format=='PNG':b=r.content
        else:
            f=io.BytesIO()
            im.convert('RGBA' if 'transparency' in im.info or 'A' in im.getbands() else 'RGB').save(f,'PNG',compress_level=1)
            b=f.getvalue()
        tmp=p.with_suffix('.part')
        tmp.write_bytes(b)
        tmp.replace(p)
        return 'ok'
    except Exception as e:return type(e).__name__
rows=sorted(data,key=lambda x:x['split'])
with cf.ThreadPoolExecutor(4 if mode=='raw' else 12) as ex,open(mode+'.log','a',encoding='utf8') as log:
    todo={ex.submit(get,x):x for x in rows if not Path(x['image_path']).exists()}
    for i,f in enumerate(cf.as_completed(todo),1):
        print(todo[f]['image_path'],f.result(),sep='\t',file=log,flush=True)
        if i%250==0:print(i,len(todo),flush=True)
