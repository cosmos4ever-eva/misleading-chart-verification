"""Single-process, sequential offline benchmark. No inference API."""
from time import perf_counter, process_time
t0=perf_counter()
from geometry import ROOT,SRC,cv2,np,engine,measure
import json, csv, random,hashlib,platform
from datetime import datetime
t1=perf_counter()
instance=engine()
t2=perf_counter()
paths=sorted([*SRC.glob("M*.png"),*SRC.glob("C*.png")])
assert len(paths)==200
random.Random(20261224).shuffle(paths)
def run(p):
    start=perf_counter();cpu=process_time()
    raw=p.read_bytes()
    mat=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    decoded=perf_counter()
    v=measure(mat)
    elapsed=perf_counter()-start
    return v,dict(chart=p.stem,status=v['status'],ms=round(elapsed*1e3,3),
                  decode_ms=round((decoded-start)*1e3,3),cpu_ms=round(1000*(process_time()-cpu),3),
                  sha=hashlib.sha256(raw).hexdigest())
warmup=run(SRC/'M2770.png')[1]
t3=perf_counter()
observed=[]
for n,p in enumerate(paths):
    observed.append(run(p))
    if n%50==49:print(n+1,flush=True)
t4=perf_counter()
ref=json.loads((ROOT/'pixels.json').read_text('utf8'))
for v,r in observed:
    prev=ref[r['chart']]
    assert (prev['status'],prev.get('option'),prev['sha256'])==(v['status'],v.get('option'),r['sha'])
rows=[r for _,r in observed]
def stats(r):
    x=np.array([v['ms'] for v in r])
    return dict(n=len(r),mean_ms=round(float(x.mean()),2),median_ms=round(float(np.median(x)),2),
        p95_ms=round(float(np.percentile(x,95)),2),total_s=round(float(sum(x)/1000),3),
        cpu_s=round(sum(v['cpu_ms'] for v in r)/1000,3))
summary=dict(when=datetime.now().astimezone().isoformat(),import_s=round(t1-t0,3),engine_s=round(t2-t1,3),
  init_through_first_s=round(t3-t0,3),first_img_ms=warmup['ms'],batch_s=round(t4-t3,3),
  opencv=cv2.__version__,python=platform.python_version(),all=stats(rows),
  accepted=stats([r for r in rows if r['status']=='ok']),
  rejected=stats([r for r in rows if r['status']!='ok']))
with (ROOT/'latency.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
(ROOT/'latency.json').write_text(json.dumps(summary,indent=2),'utf8')
print(summary)
