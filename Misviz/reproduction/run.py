from pathlib import Path
import ast,re,os,sys,json,base64,time,io,requests,threading,concurrent.futures as cf,hashlib
from PIL import Image
os.chdir(Path(__file__).resolve().parent)
source=Path('upstream/src/mllm_inference/misleader_detection_MLLM.py').read_text('utf8')
full=next(n.value.value for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='prompt' and isinstance(n.value,ast.Constant))
defs=re.sub(r', e\.g\., [^\n]+?\.(?= *\n)', '.',full)
names=re.sub(r'(?m)^([ ]+- [^:\n]+):.*$',r'\1',full)
check=full.replace('Provide only the final answer, without additional explanation.',"""Before deciding, check for each candidate whether the chart type and variable make the rule applicable. Identify the visible labels or geometry supporting the claim. Check for a conventional explanation that would invalidate it. If evidence is missing, do not flag that candidate. Provide only the final answer, without additional explanation.""")
prompts=dict(default=full,names=names,definitions=defs,check=check)
assert len(set(prompts.values()))==4
rows=json.loads(Path('../pilot/inputs.json').read_text())
assert len(rows)==len(set(r['id'] for r in rows))==128
stop=threading.Event()
def run(item):
    k,x=item
    path=Path(k,x['id']+'.json')
    if stop.is_set() or path.exists():return
    im=Image.open(Path('../pilot')/x['image']).convert('RGB')
    im.thumbnail((1536,1536))
    b=io.BytesIO()
    im.save(b,'JPEG',quality=94)
    url='data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()
    payload=dict(model='deepseek-flash',messages=[dict(role='user',content=[dict(type='text',text=prompts[k]),dict(type='image_url',image_url=dict(url=url))])],temperature=0,max_tokens=200,stream=False,thinking=dict(type='disabled'))
    for n in range(4):
        if stop.is_set():return
        try:
            r=requests.post('https://api.deepseek.com/chat/completions',headers={'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY']},json=payload,timeout=80)
            if r.status_code in [400,401,402,403]:
                print(r.status_code,flush=True);stop.set();return
            r.raise_for_status()
            z=r.json();c=z['choices'][0]
            assert c['message']['content'].strip() and z['model']=='deepseek-flash'
            path.write_text(json.dumps(dict(id=x['id'],predicted_misleader=c['message']['content'],finish=c['finish_reason'],model=z['model'],usage=z['usage'],sha=hashlib.sha256(prompts[k].encode()).hexdigest()),ensure_ascii=False),'utf8')
            return
        except Exception as e:
            print(k,x['id'],type(e).__name__,flush=True)
            time.sleep(2**(n+1))
if __name__=='__main__':
    jobs=[]
    for k in sys.argv[1:] or prompts:
        Path(k).mkdir(exist_ok=True)
        f=Path(k,'prompt.txt')
        if f.exists():assert f.read_bytes()==prompts[k].encode()
        f.write_bytes(prompts[k].encode())
        jobs.extend((k,x) for x in rows if not Path(k,x['id']+'.json').exists())
    with cf.ThreadPoolExecutor(4) as pool:
        for i,_ in enumerate(pool.map(run,jobs),1):
            if i%32==0:print(i,len(jobs),flush=True)
