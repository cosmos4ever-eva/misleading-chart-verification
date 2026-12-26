"""Controlled follow-up on the 26 complete VisDeception pairs. No model call without explicit run argument."""
from pathlib import Path
import argparse, csv, json, hashlib, math, time, base64, re, os, random, threading, datetime, concurrent.futures as cf
import requests
root=Path(__file__).resolve().parent
src=root.parent/'inv100'
models={'omni':'qwen3.8-omni-flash','vl':'qwen3-vl-plus','max':'qwen4-max'}
seed=20261223
base={'temperature':0,'enable_thinking':False,'max_tokens':384,'stream':True,'stream_options':{'include_usage':True}}
fmt='\nUse the available evidence to answer the question. The readings are estimates. Check for conflicts and make your own decision. Return only a JSON object with integer field "choice" (1-7) and string field "reason" (at most 20 words).'
def dump(a):return json.dumps(a,ensure_ascii=False)
def load(f):return json.loads(f.read_text('utf-8'))
def write(f,a):
 tmp=f.with_suffix('.part')
 tmp.write_text(dump(a),'utf-8')
 tmp.replace(f)
def digest(b):return hashlib.sha256(b).hexdigest()
def readcsv(f):
 with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def outcsv(f,rows):
 with f.open('w',encoding='utf-8-sig',newline='') as h:
  w=csv.DictWriter(h,rows[0].keys());w.writeheader();w.writerows(rows)
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def make():
 data=readcsv(src/'paired.csv')
 ids=sorted({x['id'] for x in data},key=int)
 assert len(ids)==26 and len(data)==156
 q=readcsv(src.parent/'visdeception_meta/InvertedAxis.csv')
 assert len({x['prompt'] for x in q})==1
 q=q[0]['prompt'].split('Question: ')[1]
 if not q.rstrip().endswith('range.'): raise ValueError(q[-80:])
 cases={}
 for row in data:
  m,c,i=row['model'],row['condition'],row['id']
  p=c+i
  def get(k):
   obj=load(src/m/(p+'_'+k+'.json'))
   assert obj['model']==models[m] and obj['image'] and obj['prompt']==obj.get('sent',obj['prompt'])
   return obj
  a,v,h=get('direct'),get('extract'),get('verify')
  assert a['prompt'].startswith(q)
  candidate=a['data'];x=v['data']
  assert set(candidate)=={'choice','reason'} and int(candidate['choice'])==int(row['direct'])
  assert candidate['reason'] and set(x)=={'first','last','top','bottom'}
  first,last,top,bottom=[float(x[k]) for k in ('first','last','top','bottom')]
  t=abs(top-bottom)
  z=(last-first)/t
  tool=dict(delta=round(last-first,6),span=t,signed_pct=round(100*z,4))
  assert all(math.isfinite(a) for a in tool.values())
  assert all(json.dumps(obj) in h['prompt'] for obj in (candidate,x,tool))
  num='\nIndependent chart readings: '+json.dumps(x)+'\nPython calculations (signed_pct = 100 * (last-first) / abs(top-bottom)): '+json.dumps(tool)
  cand='\nCandidate: '+json.dumps(candidate)
  imgsha=digest((src/(p+'.png')).read_bytes())
  for g in 'ABCD':
   prompt=q+(cand if g in 'BD' else '')+num+fmt
   # Only image presence changes in A/C and B/D. Candidate text is the sole A/B or C/D change.
   cases[(m,c,i,g)]={'model':models[m],'prompt':prompt,'image_sha256':imgsha if g in 'CD' else None,'params':base | ({'modalities':['text']} if m=='omni' else {})}
 assert len(cases)==624
 rng=random.Random(seed);rng.shuffle(ids)
 order=[]
 for i in ids:
  cond=list('MC');rng.shuffle(cond)
  for c in cond:
   groups=list('ABCD');rng.shuffle(groups)
   for g in groups:
    ms=list(models);rng.shuffle(ms)
    for m in ms:order.append((m,c,i,g))
 manifest={'seed':seed,'n':len(order),'plan':[dict(key=list(k),spec_hash=digest(dump(cases[k]).encode())) for k in order]}
 f=root/'plan.json'
 if f.exists():assert load(f)==manifest,'Plan or inputs changed; create a new run directory.'
 else:write(f,manifest)
 return cases,order,data
def dest(k):
 m,c,i,g=k
 return root/'responses'/m/(c+i+'_'+g+'.json')
def cached(k,spec):
 f=dest(k)
 if not f.exists():return
 r=load(f)
 assert all(r[a]==v for a,v in spec.items()) and r['actual']==spec['model'] and r['choice'] in range(1,8)
 return r
stop=threading.Event();local=threading.local();lock=threading.Lock()
def log(a):
 with lock:
  with (root/'attempts.jsonl').open('a',encoding='utf8') as f:print(dump(a),file=f)
def ask(k,spec):
 if cached(k,spec):return True
 m,c,i,g=k
 if not hasattr(local,'s'):local.s=requests.Session()
 ws=os.environ['DASHSCOPE_WORKSPACE_ID'];assert re.fullmatch('[a-zA-Z0-9-]+',ws)
 url=f'https://{ws}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions'
 parts=[dict(type='text',text=spec['prompt'])]
 if spec['image_sha256']:
  raw=(src/(c+i+'.png')).read_bytes()
  assert digest(raw)==spec['image_sha256']
  parts.append(dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(raw).decode())))
 body=dict(model=spec['model'],messages=[dict(role='user',content=parts)],**spec['params'])
 for n in range(3):
  if stop.is_set():return False
  start=time.monotonic();stamp=utc();usage=None;actual=None;txt='';finish=None;err='';fatal=False
  try:
   with local.s.post(url,headers={'Authorization':'Bearer '+os.environ['DASHSCOPE_API_KEY']},json=body,timeout=(12,70),stream=True,allow_redirects=False) as r:
    if r.status_code!=200:
     try:code=str(r.json().get('error',{}).get('code',''))
     except ValueError:code=''
     err='HTTP'+str(r.status_code)+' '+(code if re.fullmatch(r'[\w.-]{1,65}',code) else '')
     fatal=400<=r.status_code<500 and r.status_code not in [408,429] or 'arrear' in code.lower()
     raise ValueError()
    for l in r.iter_lines():
     if not l.startswith(b'data:'):continue
     val=l[5:].strip()
     if val==b'[DONE]':break
     j=json.loads(val)
     if j.get('error'):raise ValueError()
     actual=j.get('model') or actual
     if j.get('usage'):usage=j['usage']
     if j.get('choices'):
      ch=j['choices'][0];txt+=ch.get('delta',{}).get('content') or ''
      finish=ch.get('finish_reason') or finish
   if actual and actual!=spec['model']:err='wrong_model';fatal=True;raise ValueError()
   if not actual or not usage or finish!='stop':err='incomplete_'+str(finish);raise ValueError()
   o=json.loads(txt[txt.index('{'):txt.rindex('}')+1])
   if not isinstance(o,dict) or str(o.get('choice')) not in list('1234567') or not isinstance(o.get('reason'),str):err='format';raise ValueError()
   rec=dict(**spec,actual=actual,choice=int(o['choice']),reason=o['reason'],raw=txt,usage=usage,attempt=n+1,utc=stamp,seconds=round(time.monotonic()-start,2))
   f=dest(k);f.parent.mkdir(exist_ok=True,parents=True);write(f,rec)
   log(dict(key=k,utc=stamp,seconds=rec['seconds'],status='ok',usage=usage))
   return True
  except (ValueError,KeyError,IndexError,TypeError,requests.RequestException) as exc:
   err=err or type(exc).__name__
   log(dict(key=k,utc=stamp,seconds=round(time.monotonic()-start,2),status=err,finish=finish,usage=usage))
   print('failure',k,err,flush=True)
   if fatal:stop.set();return False
   if n<2:stop.wait((4 if '429' in err else 1.2)*(2**n)+random.random())
 return False
def collect(cases,data):
 rows=[];n=0
 for v in data:
  item={k:v[k] for k in ['model','id','condition','gold','direct','rule','first','last','top','bottom','pct','direct_reason']}
  for g in 'ABCD':
   key=v['model'],v['condition'],v['id'],g
   result=cached(key,cases[key])
   item[g]=result['choice'] if result else ''
   item[g+'_reason']=result['reason'] if result else ''
   n+=int(bool(result))
  rows.append(item)
 outcsv(root/'results.csv',rows)
 print('valid',n,'complete quartets',sum(all(r[g] for g in 'ABCD') for r in rows),flush=True)
def main():
 arg=argparse.ArgumentParser()
 arg.add_argument('mode',choices=['collect','test','run']);arg.add_argument('--workers',type=int,default=6)
 opt=arg.parse_args()
 cases,order,data=make()
 if opt.mode=='test':
  for m in ['vl','omni','max']:
   k=next(k for k in order if k[0]==m and k[3]=='A')
   print('check',k,ask(k,cases[k]),flush=True)
   if stop.is_set():break
 if opt.mode=='run':
  seq=[k for k in order if not cached(k,cases[k])]
  def go(m):
   jobs=[k for k in seq if k[0]==m]
   with cf.ThreadPoolExecutor(opt.workers) as pool:
    for n,r in enumerate(pool.map(lambda k:ask(k,cases[k]),jobs),1):
     if stop.is_set():break
     if n%20==0 or n==len(jobs):print(m,n,len(jobs),flush=True)
  with cf.ThreadPoolExecutor(3) as pool:list(pool.map(go,models))
 collect(cases,data)
 if stop.is_set():raise SystemExit(2)
if __name__=='__main__':main()

