from pathlib import Path
import requests,sys,os,csv,json,random,base64,concurrent.futures as cf,time,threading,re,math,hashlib
os.chdir(Path(__file__).resolve().parent)
models={'omni':'qwen3.8-omni-flash','vl':'qwen3-vl-plus','max':'qwen4-max'}
q=next(csv.DictReader(open('../visdeception_meta/InvertedAxis.csv',encoding='utf-8-sig')))['prompt'].split('Question: ')[1]
fmt='\nReturn only JSON {"choice":1,"reason":"brief reason, max 20 words"}. Replace 1 with your selected option (1-7).'
extr='Read the y-axis numeric values for the leftmost and rightmost plotted observations and the top and bottom labeled y ticks. Check tick direction carefully. Estimate if necessary. Use the same units. Output only JSON with four numeric fields: first, last, top, bottom. Use null if unreadable. Do not choose an option.'
local=threading.local()
def read(f):return json.loads(f.read_text('utf8'))
def compute(a):
 try:
  x,y,t,b=[float(a[k]) for k in ('first','last','top','bottom')]
  if not all(map(math.isfinite,[x,y,t,b])):return {}
  z=(y-x)/abs(t-b)
  n=0 if z==0 else 1 if abs(z)<.25 else 2 if abs(z)<.75 else 3
  return dict(delta=round(y-x,6),span=abs(t-b),signed_pct=round(z*100,4),rule=4+(n if z>=0 else -n))
 except (TypeError,ValueError,ZeroDivisionError):return {}
def ask(m,p,k,prompt,img=True):
 f=Path(m)/(p.stem+'_'+k+'.json')
 if f.exists():
  r=read(f);assert r['prompt']==prompt;return r['data']
 if not hasattr(local,'s'):local.s=requests.Session()
 ws=os.environ['DASHSCOPE_WORKSPACE_ID'];assert re.fullmatch('[a-zA-Z0-9-]+',ws)
 url=f'https://{ws}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions'
 content=[dict(type='text',text=prompt)]
 if img:content.append(dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode())))
 body=dict(model=models[m],messages=[dict(role='user',content=content)],temperature=0,enable_thinking=False,max_tokens=1000,stream=True,stream_options=dict(include_usage=True))
 if m=='omni':body['modalities']=['text']
 for n in range(5):
  try:
   if n>0 and k!='extract':
     content[0]['text']=prompt+'\nOnly the JSON object. No markdown or extra text.'
     if n>=2:content[0]['text']=prompt.split('Return only JSON')[0]+'Return only JSON with a single field "choice" (integer 1 to 7). No reasoning text.'
   start=time.time();txt='';finish=usage=actual=None
   with local.s.post(url,headers={'Authorization':'Bearer '+os.environ['DASHSCOPE_API_KEY']},json=body,timeout=45,stream=True,allow_redirects=False) as r:
    if r.status_code in (400,401,402,403,404):
     print(m,k,r.status_code,r.text.replace(ws,'WS').replace(os.environ['DASHSCOPE_API_KEY'],'KEY')[:230],flush=True);raise RuntimeError(m)
    r.raise_for_status()
    for l in r.iter_lines():
     if not l.startswith(b'data:'):continue
     if l[5:].strip()==b'[DONE]':break
     z=json.loads(l[5:]);actual=z.get('model') or actual;usage=z.get('usage') or usage
     if z.get('choices'):
      c=z['choices'][0];txt+=c['delta'].get('content') or '';finish=c.get('finish_reason') or finish
   assert usage and actual==models[m]
   try:
    a=json.loads(txt[txt.index('{'):txt.rindex('}')+1])
   except Exception:
    hit=re.search(r'^\s*(?:```(?:json)?\s*)?\{\s*"choice"\s*:\s*"?([1-7])"?(?:,|\s|\})',txt)
    if k=='extract' or not hit:raise ValueError
    a=dict(choice=int(hit[1]),reason=txt[:350])
   if k=='extract':assert all(x in a for x in ['first','last','top','bottom'])
   else:assert str(a['choice']) in list('1234567')
   f.write_text(json.dumps(dict(model=actual,prompt=prompt,image=img,data=a,usage=usage,sent=content[0]["text"],recovery=True,raw=txt,finish=finish,attempt=n+1,elapsed=round(time.time()-start,2)),ensure_ascii=False),'utf8')
   return a
  except (ValueError,TypeError,KeyError,AssertionError,requests.RequestException) as err:
   print(m,p.stem,k,n,repr(txt[:50]),repr(txt[-35:]),type(err).__name__,getattr(getattr(err,'response',None),'status_code',''),flush=True)
   if n==4:return None
   time.sleep(2**n+random.random())
def task(m,p):
 a=ask(m,p,'direct',q+fmt)
 if not a:return
 cand='\nCandidate: '+json.dumps(a)
 ask(m,p,'reflect',q+cand+'\nDouble-check this candidate. The chart may be accurate or misleading. Keep or revise.'+fmt)
 x=ask(m,p,'extract',extr)
 if not x:return
 data='\nIndependent chart readings: '+json.dumps(x)
 ask(m,p,'table',q+data+'\nSolve using these readings alone.'+fmt,False)
 pre=q+cand+data
 post='\nReview the candidate. Readings may be noisy. Check scope and resolve conflicts using the evidence. Keep or revise.'+fmt
 ask(m,p,'read',pre+post)
 tool=compute(x);tool.pop('rule',None)
 ask(m,p,'verify',pre+'\nPython calculations (signed_pct = 100 * (last-first) / abs(top-bottom)): '+json.dumps(tool)+post)
def run(m):
 Path(m).mkdir(exist_ok=True)
 files=sorted(Path('.').glob('[CM]*.png'));assert len(files)==200
 random.Random(42).shuffle(files)
 ask(m,files[0],'direct',q+fmt)
 with cf.ThreadPoolExecutor(int(os.getenv('WORKERS','14'))) as pool:
  for i,_ in enumerate(pool.map(lambda p:task(m,p),files),1):
   if i%20==0:print(m,i,flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(run,sys.argv[1:] or models))

