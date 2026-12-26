from pathlib import Path
import json,os,requests,base64,sys,io,time,concurrent.futures as cf
from PIL import Image
os.chdir(Path(__file__).parent)
labels=['misrepresentation','3d','truncated axis','inappropriate use of pie chart','inconsistent tick intervals','dual axis','inconsistent binning size','discretized continuous variable','inappropriate use of line chart','inappropriate item order','inverted axis','inappropriate axis range']
prompt="""Inspect this chart image for misleading visualization design. Use only the visible chart. Select ALL applicable risk labels from """+json.dumps(labels)+""". Use [] if none. Give p as your estimated probability from 0 to 1 that at least one risk is present (>=0.5 if you select labels). Return only a JSON object with fields labels (array), p (number), evidence (brief Chinese explanation naming visible elements), ticks (string with relevant observed axis values or unknown), verify (boolean indicating need for further verification). Avoid guessing unreadable values."""
rows=json.loads(Path('pilot/inputs.json').read_text())
import threading
halt=threading.Event()
def run(x):
    if halt.is_set():return
    path=folder/(x['id']+'.json')
    if path.exists():return
    im=Image.open(Path('pilot')/x['image']).convert('RGB')
    im.thumbnail((1536,1536))
    b=io.BytesIO()
    im.save(b,'JPEG',quality=94)
    url='data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()
    payload=dict(model=model,messages=[dict(role='user',content=[dict(type='text',text=prompt),dict(type='image_url',image_url=dict(url=url))])],temperature=0,max_tokens=1200,stream=False,thinking=dict(type='disabled'))
    for i in range(3):
        if halt.is_set():return
        try:
            r=requests.post('https://api.deepseek.com/chat/completions',headers={'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY']},json=payload,timeout=110)
            if not r.ok:
                print(r.status_code,r.json().get('error',{}).get('type'),flush=True)
                if r.status_code in (401,402,403):halt.set()
                if r.status_code in (400,401,402,403):return
                r.raise_for_status()
            obj=r.json()
            raw=obj['choices'][0]['message']['content']
            out=json.loads(raw[raw.index('{'):raw.rindex('}')+1])
            assert isinstance(out['labels'],list) and set(out['labels'])<=set(labels) and 0<=out['p']<=1
            path.write_text(json.dumps(dict(**out,raw=raw,model=obj.get('model'),usage=obj.get('usage')),ensure_ascii=False),encoding='utf8')
            print(x['id'],raw[:300] if limit==1 else 'ok',flush=True)
            return
        except Exception as e:
            print(x['id'],type(e).__name__,locals().get('raw','')[-120:],flush=True)
            time.sleep(3*(i+1))
if __name__=='__main__':
    model=sys.argv[1]
    assert model=='deepseek-flash'
    limit=int(sys.argv[2])
    folder=Path('baseline')/model
    folder.mkdir(parents=True,exist_ok=True)
    with cf.ThreadPoolExecutor(3) as pool:list(pool.map(run,rows[:limit]))
