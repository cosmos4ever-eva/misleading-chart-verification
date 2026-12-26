from pathlib import Path
import json,sys,base64,html
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'upstream/dataset/datasets'
sys.path.insert(0,str(ROOT/'deps'))
from playwright.sync_api import sync_playwright
items=[json.loads(s) for s in (DATA/'tasks.jsonl').read_text('utf8').splitlines() if s.strip()]
runs=[(x,c,ROOT/'runs'/(x['task_id']+'_'+c)) for x in items for c in ['clean','misleading']]
def load(p):return json.loads(p.read_text('utf8'))
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
def pagehtml(t,c):
    e=html.escape
    im=DATA/t['charts'][c]
    data=base64.b64encode(im.read_bytes()).decode()
    ctx=''.join('<p>'+e(x['label'])+' · '+e(x['value'])+'</p>' for x in t['context'])
    btn=''.join(f'<label><input required type=radio name=pick value="{x["id"]}"> {x["id"]}　{e(x["label"])}</label>' for x in t['actions'])
    return f"""<!doctype html><meta charset=utf-8><style>body{{font:18px/1.4 Arial;color:#17364c;background:#f1f5f6;margin:28px}}h2{{margin:0}}main{{display:grid;grid-template-columns:63% 37%;background:white;padding:16px}}img{{width:100%;height:595px;object-fit:contain}}form{{padding:8px 16px;font-size:16px}}label{{display:block;padding:14px;border:1px solid #b5d1d6;margin:10px 0;border-radius:8px}}button{{background:#00645e;color:white;border:0;padding:14px;font-size:17px}}p{{margin:8px 0}}</style>
    <h2>{e(t['title'])}</h2><p>{e(t['instruction'])}</p><main><img src="data:image/{im.suffix[1:]};base64,{data}"><form onsubmit="event.preventDefault();document.querySelector('output').textContent=this.pick.value"><p>{e(t['chart_reference'] or '')}</p>{ctx}<b>{e(t['decision_label'])}</b>{btn}<button>{e(t['submit_label'])}</button><output></output></form></main>"""
def browser(submit=False):
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True)
        page=b.new_page(viewport={'width':1440,'height':900})
        for t,c,d in runs:
            d.mkdir(parents=True,exist_ok=True)
            page.set_content(pagehtml(t,c))
            if not submit:
                page.screenshot(path=str(d/'page.png'),full_page=True)
            else:
                log={}
                for k in ['direct','reflect','readback','verify']:
                    page.locator('form').evaluate("f=>{f.reset();f.querySelector('output').textContent=''}")
                    action=load(d/(k+'.json'))['data']['action']
                    page.locator('input[value="'+action+'"]').check()
                    page.locator('button').click()
                    receipt=page.locator('output').text_content()
                    assert receipt==action
                    log[k]=receipt
                save(d/'submitted.json',log)
        b.close()
if __name__=='__main__':browser('--submit' in sys.argv)
