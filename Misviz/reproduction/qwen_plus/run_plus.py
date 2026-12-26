from pathlib import Path
import sys,os,json,time,requests,hashlib,threading,concurrent.futures as cf
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'verify_v2'))
import agent
from common import inputs,save,read,jobs
from PIL import Image
MODEL='qwen3-vl-plus'
agent.apis['qwen']=(MODEL,*agent.apis['qwen'][1:])
prompt=(ROOT.parent/'definitions/prompt.txt').read_bytes().decode()
sha=hashlib.sha256(prompt.encode()).hexdigest()
stop=threading.Event()
def api(provider,p,images):
    body=original(provider,p,images)
    if provider=='qwen':body['enable_thinking']=False
    return body
original=agent.payload
agent.payload=api
def run(job):
    i,path,_=job
    out=ROOT/'direct'/(i+'.json')
    if out.exists():
        d=read(out)
        assert d['sha']==sha and d['model']==MODEL and d['finish']=='stop'
        return
    model,env,ep=agent.resolve('qwen')
    body=api('qwen',prompt,[Image.open(path).convert('RGB')])
    body['max_tokens']=200
    for n in range(5):
        if stop.is_set():return
        try:
            r=requests.post(ep,headers={'Authorization':'Bearer '+os.environ[env]},json=body,timeout=100,allow_redirects=False)
            if r.status_code in (400,401,402,403,404):
                stop.set()
                raise RuntimeError(str(r.status_code)+' '+str(r.json().get('error',{}).get('code')))
            r.raise_for_status()
            z=r.json(); c=z['choices'][0]
            raw=c['message']['content']
            assert raw.strip() and c['finish_reason']=='stop' and z['model']==MODEL
            save(out,dict(id=i,predicted_misleader=raw,finish=c['finish_reason'],model=z['model'],usage=z['usage'],sha=sha,created=z.get('created')))
            return
        except (requests.RequestException,ValueError,AssertionError,KeyError) as e:
            print(i,type(e).__name__,flush=True)
            if n==4:raise
            time.sleep(2**(n+1))
def hybrid(job):
    try:
        agent.run(job,'qwen','all')
    except Exception as e:
        print('pending',job[0],type(e).__name__,flush=True)
if __name__=='__main__':
    (ROOT/'direct').mkdir(exist_ok=True)
    mode=sys.argv[1]
    if mode=='direct': items=list(inputs());worker=run
    elif mode=='hybrid':
        import shutil
        (ROOT/'ocr').mkdir(exist_ok=True)
        for i,_,_ in jobs():
            shutil.copyfile(agent.ROOT/'ocr'/(i+'.json'),ROOT/'ocr'/(i+'.json'))
        agent.ROOT=ROOT
        items=list(jobs());worker=hybrid
    else:raise ValueError(mode)
    with cf.ThreadPoolExecutor(4) as pool:
        for n,_ in enumerate(pool.map(worker,items),1):
            if n%16==0:print(mode,n,flush=True)
