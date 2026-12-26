from pathlib import Path
import requests,concurrent.futures as cf,csv,random,time,io
from PIL import Image
jobs=[]
for i,a,b,*_ in list(csv.reader(open('../qwen10/next100.csv',encoding='utf-8-sig')))[1:]:
 for c,url in zip('CM',[a,b]):jobs.append((Path(c+i+'.png'),url))
def get(job):
 p,url=job
 if p.exists():return
 for n in range(5):
  try:
   r=requests.get(url,timeout=20);r.raise_for_status();Image.open(io.BytesIO(r.content)).verify()
   p.with_suffix('.tmp').write_bytes(r.content);p.with_suffix('.tmp').replace(p);return
  except Exception as e:
   if n==4:print(p,type(e).__name__,flush=True)
   time.sleep(n+1)
with cf.ThreadPoolExecutor(14) as pool:list(pool.map(get,jobs))
print(len(list(Path('.').glob('*.png'))))
