"""Single-model replication with new direct answers and readings, no reused Qwen responses."""
from experiment import readcsv,src,digest,dump,load,write,outcsv,utc,fmt,seed
from pathlib import Path
import argparse, json, re, time, requests, os, base64, random, concurrent.futures as cf, threading, math
from decimal import Decimal
root=Path(__file__).resolve().parent/'deepseek'
root.mkdir(exist_ok=True)
dest=root/'responses';dest.mkdir(exist_ok=True)
stop=threading.Event();lock=threading.Lock();local=threading.local()
base=dict(model='deepseek-flash',temperature=0,thinking={'type':'disabled'},max_tokens=384)
original=readcsv(src.parent/'visdeception_meta/InvertedAxis.csv')
assert len(set(r['prompt'] for r in original))==1
q=original[0]['prompt'].split('Question: ')[1]
ids=sorted({r['id'] for r in readcsv(src/'paired.csv')},key=int)
assert len(ids)==26
rng=random.Random(seed);rng.shuffle(ids)
blocks=[];order={}
for i in ids:
 cond=list('MC');rng.shuffle(cond)
 for c in cond:
  p=c+i;blocks.append(p)
  order[p]=list('ABCD');rng.shuffle(order[p])
direct=q+'\nReturn only a JSON object with integer field "choice" (1-7) and string field "reason" (at most 20 words).'
extract='Read the y-axis numeric values for the leftmost and rightmost plotted observations and the top and bottom labeled y ticks. Check tick direction carefully. Estimate if necessary. Use the same units. Output only JSON with four numeric fields: first, last, top, bottom. Use null if unreadable. Do not choose an option.'
plan=dict(seed=seed,source='inv100/paired.csv',model_config=base,question=q,direct=direct,extract=extract,suffix=fmt,groups=order,images={p:digest((src/(p+'.png')).read_bytes()) for p in blocks})
if (root/'plan.json').exists():assert plan==load(root/'plan.json')
else:write(root/'plan.json',plan)
def log(**meta):
 with lock:
  with (root/'attempts.jsonl').open('a',encoding='utf8') as f:print(dump(meta),file=f)
def ask(p,k,prompt,online=False):
 f=dest/(p+'_'+k+'.json')
 spec=dict(params=base,prompt=prompt,image_sha256=None if k in ['A','B'] else plan['images'][p])
 if f.exists():
  r=load(f)
  assert all(r[t]==v for t,v in spec.items()) and r['actual']==base['model']
  return r['data']
 if not online or stop.is_set():return
 parts=[dict(type='text',text=prompt)]
 if spec['image_sha256']:
  img=(src/(p+'.png')).read_bytes()
  assert digest(img)==spec['image_sha256']
  parts.append(dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(img).decode())))
 body=dict(**base,messages=[dict(role='user',content=parts)])
 if not hasattr(local,'s'):local.s=requests.Session()
 for n in range(3):
  if stop.is_set():return
  start=time.monotonic();stamp=utc();usage=None;err=None;fatal=False;finish=None
  try:
   with local.s.post('https://api.deepseek.com/chat/completions',headers={'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY']},json=body,timeout=(12,80),allow_redirects=False) as r:
    if r.status_code!=200:
     try:code=str(r.json().get('error',{}).get('code',''))
     except ValueError:code=''
     err='HTTP'+str(r.status_code)+' '+(code if re.fullmatch(r'[\w.-]{1,65}',code) else '')
     fatal=400<=r.status_code<500 and r.status_code not in [408,429]
     raise ValueError()
    z=r.json();actual=z['model'];usage=z.get('usage');ch=z['choices'][0];finish=ch['finish_reason']
    if actual!=base['model']:err='wrong_model';fatal=True;raise ValueError()
    if finish!='stop' or not usage:err='incomplete';raise ValueError()
    raw=ch['message']['content']
    o=json.loads(raw[raw.index('{'):raw.rindex('}')+1])
    if k=='extract':
     if not isinstance(o,dict) or not set(o)>={'first','last','top','bottom'}:raise ValueError()
     o={key:o[key] for key in ['first','last','top','bottom']}
    else:
     if str(o.get('choice')) not in list('1234567') or not isinstance(o.get('reason'),str):raise ValueError()
     o={'choice':int(o['choice']),'reason':o['reason']}
    rec=dict(**spec,actual=actual,raw=raw,data=o,usage=usage,attempt=n+1,utc=stamp,seconds=round(time.monotonic()-start,3))
    write(f,rec)
    log(item=p,arm=k,utc=stamp,seconds=rec['seconds'],status='ok',usage=usage)
    return o
  except (requests.RequestException,ValueError,KeyError,IndexError,TypeError,AttributeError) as exc:
   err=err or type(exc).__name__
   log(item=p,arm=k,utc=stamp,seconds=round(time.monotonic()-start,3),status=err,finish=finish,usage=usage)
   print('failure',p,k,err,flush=True)
   if fatal:stop.set();return
   if n<2:stop.wait((3 if '429' in err else 1)*(2**n)+random.random())
def calculate(x):
 try:
  a,b,t,u=[Decimal(str(x[k])) for k in ['first','last','top','bottom']]
  assert all(v.is_finite() for v in (a,b,t,u))
  z=(b-a)/abs(t-u)
  step=0 if z==0 else 1 if abs(z)<Decimal('.25') else 2 if abs(z)<Decimal('.75') else 3
  rule=4+(step if z>0 else -step)
  return dict(delta=float(round(b-a,6)),span=float(abs(t-u)),signed_pct=float(round(z*100,4))),rule
 except (AssertionError,ArithmeticError,TypeError,ValueError):return {},''
def block(p,online=False):
 a=ask(p,'direct',direct,online)
 x=ask(p,'extract',extract,online)
 if not x or not a:return
 tool,rule=calculate(x)
 cand='\nCandidate: '+json.dumps(a)
 num='\nIndependent chart readings: '+json.dumps(x)+'\nPython calculations (signed_pct = 100 * (last-first) / abs(top-bottom)): '+json.dumps(tool)
 results={}
 for g in order[p]:
  prompt=q+(cand if g in 'BD' else '')+num+fmt
  results[g]=ask(p,g,prompt,online)
 return a,x,tool,rule,results
def collect():
 gold={r['sample_id']:int(r['gold_answer']) for r in original}
 rows=[]
 for p in sorted(blocks,key=lambda x:(int(x[1:]),x[0])):
  b=block(p)
  if not b:continue
  a,x,tool,rule,res=b
  r=dict(model='ds',id=p[1:],condition=p[0],gold=gold[p[1:]],direct=a['choice'],rule=rule,**x,pct=tool.get('signed_pct'),direct_reason=a['reason'])
  for g in 'ABCD':
   r[g]=res[g]['choice'] if res[g] else ''
   r[g+'_reason']=res[g]['reason'] if res[g] else ''
  rows.append(r)
 if rows:outcsv(root/'results.csv',rows)
 print('blocks',len(rows),'valid four-arm',sum(all(r[g] for g in 'ABCD') for r in rows),'valid numbers',sum(bool(r['rule']) for r in rows),flush=True)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('mode',choices=['collect','test','run'])
 ap.add_argument('--workers',type=int,default=10)
 args=ap.parse_args()
 if args.mode=='test':block(blocks[0],True)
 if args.mode=='run':
  with cf.ThreadPoolExecutor(args.workers) as pool:
   for j,_ in enumerate(pool.map(lambda p:block(p,True),blocks),1):
    if stop.is_set():break
    if j%5==0:print(j,'of 52',flush=True)
 collect()
 if stop.is_set():raise SystemExit(2)
if __name__=='__main__':main()

