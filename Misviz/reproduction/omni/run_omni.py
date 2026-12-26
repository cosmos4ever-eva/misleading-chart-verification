from pathlib import Path
import sys,requests,os,json,time,hashlib,concurrent.futures as cf,threading
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'verify_v2'))
import agent
from common import inputs,read,save
from PIL import Image
model='qwen3.8-omni-flash'
prompt=(ROOT.parent/'definitions/prompt.txt').read_bytes().decode()
sha=hashlib.sha256(prompt.encode()).hexdigest()
stop=threading.Event()
def run(job):
    i,path,_=job
    out=ROOT/'direct'/(i+'.json')
    if out.exists():return
    _,env,ep=agent.resolve('qwen')
    p=agent.payload('qwen',prompt,[Image.open(path).convert('RGB')])
    p.update(model=model,enable_thinking=False,modalities=['text'],stream=True,stream_options={'include_usage':True},max_tokens=200)
    for j in range(4):
        if stop.is_set():return
        try:
            with requests.post(ep,headers={'Authorization':'Bearer '+os.environ[env]},json=p,timeout=90,stream=True,allow_redirects=False) as r:
                if r.status_code in (400,401,402,403,404):
                    stop.set()
                    print(r.status_code,r.text.replace(os.environ[env],'KEY').replace(os.environ['DASHSCOPE_WORKSPACE_ID'],'WS')[:230]);return
                r.raise_for_status()
                raw=''; usage=None;finish=None
                for line in r.iter_lines():
                    if not line.startswith(b'data:'):continue
                    part=line[5:].strip()
                    if part==b'[DONE]':break
                    z=json.loads(part)
                    if z.get('usage'):usage=z['usage']
                    if z.get('choices'):
                        c=z['choices'][0];raw+=c['delta'].get('content') or ''
                        finish=c.get('finish_reason') or finish
                assert raw.strip() and finish=='stop' and usage
                save(out,dict(id=i,model=z['model'],predicted_misleader=raw,finish=finish,usage=usage,sha=sha))
                return
        except Exception as e:
            print(i,type(e).__name__,flush=True)
            time.sleep(2**j)
if __name__=='__main__':
    (ROOT/'direct').mkdir(exist_ok=True)
    items=list(inputs())
    run(items[0])
    f=ROOT/'direct'/(items[0][0]+'.json')
    if not f.exists():sys.exit(1)
    print(read(f),flush=True)
    with cf.ThreadPoolExecutor(4) as pool:
        for n,_ in enumerate(pool.map(run,items),1):
            if n%32==0:print(n,flush=True)
