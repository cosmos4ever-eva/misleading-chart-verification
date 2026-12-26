import pilot as p,webtask as w,requests,time,os,re,sys,shutil,base64,json,random,concurrent.futures as cf
root=w.ROOT/'qwen10'
models={'omni':'qwen3.8-omni-flash','vl':'qwen3-vl-plus','max':'qwen4-max'}
def call(d,k,prompt,paths):
 f=d/(k+'.json')
 if f.exists():return w.load(f)['data']
 m=models[d.parent.name]
 ws=os.environ['DASHSCOPE_WORKSPACE_ID']
 assert re.fullmatch('[a-zA-Z0-9-]+',ws)
 ep=f'https://{ws}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions'
 content=[dict(type='text',text=prompt)]
 for path in paths:
  s=base64.b64encode(path.read_bytes()).decode()
  content.append(dict(type='image_url',image_url=dict(url='data:image/'+path.suffix[1:]+';base64,'+s)))
 body=dict(model=m,messages=[dict(role='user',content=content)],temperature=0,enable_thinking=False,max_tokens=700,stream=True,stream_options=dict(include_usage=True))
 if 'omni' in m:body.update(modalities=['text'])
 for n in range(4):
  try:
   t=time.time()
   with requests.post(ep,headers={'Authorization':'Bearer '+os.environ['DASHSCOPE_API_KEY']},json=body,timeout=100,stream=True,allow_redirects=False) as r:
    if r.status_code in (400,401,402,403,404):
     print(m,r.status_code,r.text.replace(ws,'WS').replace(os.environ['DASHSCOPE_API_KEY'],'KEY')[:250],flush=True);raise RuntimeError(m)
    r.raise_for_status()
    txt='';finish=usage=actual=None
    for l in r.iter_lines():
     if not l.startswith(b'data:'):continue
     if l[5:].strip()==b'[DONE]':break
     z=json.loads(l[5:]);actual=z.get('model') or actual
     usage=z.get('usage') or usage
     if z.get('choices'):
      c=z['choices'][0];txt+=c['delta'].get('content') or '';finish=c.get('finish_reason') or finish
    assert finish=='stop' and usage
    a=json.loads(txt[txt.index('{'):txt.rindex('}')+1])
    if k=='extract':assert isinstance(a['values'],list)
    else:assert a['action'] in 'ABC' and len(a['action'])==1
    w.save(f,dict(model=m,returned=actual,data=a,usage=usage,prompt=prompt,elapsed=round(time.time()-t,2),attempt=n+1))
    return a
  except (ValueError,KeyError,TypeError,AssertionError,requests.RequestException) as e:
   print(m,k,type(e).__name__,flush=True)
   if n==3:raise
   time.sleep(2**n)
def jobs(name):
 return [(t,c,root/name/d.name) for t,c,d in w.runs]
def launch(name):
 j=jobs(name)
 for t,c,d in j:
  d.mkdir(exist_ok=True,parents=True)
  shutil.copyfile(w.ROOT/'runs'/d.name/'page.png',d/'page.png')
 t,c,d=j[0]
 call(d,'direct',w.load(w.ROOT/'runs'/d.name/'direct.json')['prompt'],[d/'page.png'])
 print(name,'OK',flush=True)
 random.Random(42).shuffle(j)
 with cf.ThreadPoolExecutor(5) as pool:list(pool.map(p.work,j))
if __name__=='__main__':
 p.call=call
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(launch,sys.argv[1:] or models))

