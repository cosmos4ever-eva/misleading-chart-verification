from webtask import *
import requests,os,time,concurrent.futures as cf,statistics,random
MODEL='deepseek-flash'
direct="""You operate this dashboard. Follow the user's task, choose the single best available action to submit. Return only a JSON object {"action":"A or B or C","evidence":"brief observable reason up to 35 words"}."""
reflect="""Before submitting, double-check your candidate decision against the dashboard. The chart could be accurate or misleading. Keep or revise the choice. Return only a JSON object {"action":"A or B or C","evidence":"brief observable reason up to 35 words"}."""
extract="""Inspect the chart for the user task without choosing an action. Extract the relevant series in actual chronological order for dates or in displayed order for categories. Prefer numerical labels and tick scales over visual sizes or summary annotations. Ignore aggregate/reference lines when extracting observations. Read axis direction carefully. Use the same units for every entry. Use estimates if necessary, flag them. Return only JSON {"values":[["category",number]],"quality":"exact or estimated or unreadable","caveat":"short note on scale, uncertainty or conflict"}. If unreadable give an empty list."""
verify="""Before submitting, verify the candidate using the dashboard, an independent visual extraction and Python calculations. They may contain reading errors. Check the task criterion and scope. Resolve conflicts using visible evidence; don't change a supported answer just because you are checking. Return only JSON {"action":"A or B or C","evidence":"brief observable reason up to 35 words"}."""
def call(d,k,prompt,paths):
    f=d/(k+'.json')
    if f.exists():return load(f)['data']
    content=[dict(type='text',text=prompt)]
    for path in paths:
        s=base64.b64encode(path.read_bytes()).decode()
        content.append(dict(type='image_url',image_url=dict(url='data:image/'+path.suffix[1:]+';base64,'+s)))
    payload=dict(model=MODEL,messages=[dict(role='user',content=content)],temperature=0,thinking=dict(type='disabled'),max_tokens=700)
    for n in range(4):
        try:
            start=time.time()
            r=requests.post('https://api.deepseek.com/chat/completions',headers={'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY']},json=payload,timeout=80)
            if r.status_code in (400,401,402,403):raise RuntimeError(r.status_code)
            r.raise_for_status()
            z=r.json();c=z['choices'][0];txt=c['message']['content']
            a=json.loads(txt[txt.index('{'):txt.rindex('}')+1])
            assert z['model']==MODEL and c['finish_reason']=='stop'
            if k=='extract': assert isinstance(a['values'],list)
            else: assert a['action'] in ['A','B','C']
            save(f,dict(model=MODEL,data=a,usage=z['usage'],prompt=prompt,elapsed=round(time.time()-start,2),attempt=n+1))
            return a
        except (requests.RequestException,ValueError,KeyError,AssertionError,TypeError):
            if n==3:raise
            time.sleep(2**n)
def calculate(v):
    pairs=[r for r in v if isinstance(r,list) and len(r)==2 and type(r[1]) in [int,float]]
    if len(pairs)<2:return {}
    return dict(mean=round(statistics.mean(r[1] for r in pairs),4),maximum=max(pairs,key=lambda x:x[1]),first=pairs[0],last=pairs[-1],last_minus_first=round(pairs[-1][1]-pairs[0][1],4))
def work(job):
    t,c,d=job
    screen=[d/'page.png']
    task='\nTask: '+t['instruction']+' '+(t['chart_reference'] or '')
    a=call(d,'direct',direct+task,screen)
    context=task+'\nCandidate: '+json.dumps(a)
    call(d,'reflect',reflect+context,screen)
    e=call(d,'extract',extract+task,[DATA/t['charts'][c]])
    tool=calculate(e['values']);save(d/'tool.json',tool)
    call(d,'readback',verify.replace('an independent visual extraction and Python calculations','an independent visual extraction')+context+'\nEvidence: '+json.dumps(e),screen)
    call(d,'verify',verify+context+'\nEvidence: '+json.dumps(e)+'\nComputed: '+json.dumps(tool),screen)
    print(d.name,flush=True)
if __name__=='__main__':
    random.Random(42).shuffle(runs)
    with cf.ThreadPoolExecutor(5) as pool:list(pool.map(work,runs))
