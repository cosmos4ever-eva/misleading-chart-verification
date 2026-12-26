"""Replays an illustrative policy using cached model calls. No API access."""
from geometry import SRC,ROOT,measure,grade
from decimal import Decimal as D
import json,csv,hashlib
from collections import Counter
def data(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(name,rows):
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)

def decide(candidate,read,tool):
    # Bench-specific bins. Only use for a single linear y axis and left-to-right series.
    a,b,t,u=[D(str(read[k])) for k in ('first','last','top','bottom')]
    z=(b-a)/abs(t-u)
    # Keep Decimal comparison at exactly 25 and 75 percent.
    n=0 if z==0 else 1 if abs(z)<D('.25') else 2 if abs(z)<D('.75') else 3
    default=4+n if z>=0 else 4-n
    reasons=[]
    if candidate!=default:reasons.append('candidate_disagrees')
    if min(abs(abs(z)-d) for d in [D('0'),D('.25'),D('.75')])<=D('.05'):reasons.append('near_boundary')
    if not reasons:return dict(rule=default,trigger=0,cause='none',action='keep',chosen=default)
    geom=tool()
    if geom['status']!='ok':
        return dict(rule=default,trigger=1,cause='+'.join(reasons),action='fallback_'+geom['status'],chosen=default)
    return dict(rule=default,trigger=1,cause='+'.join(reasons),action='geometry',chosen=geom['option'])

def build():
    px=json.loads((ROOT/'pixels.json').read_text('utf8'))
    for k,v in px.items():
        assert v['sha256']==hashlib.sha256((SRC/(k+'.png')).read_bytes()).hexdigest()
    q=data(SRC/'audit.csv')
    ds=data(ROOT.parent/'factorial/deepseek/results.csv')
    assert len(q)==388 and len(ds)==52
    models=('omni','vl','max')
    keys={m:{r['condition']+r['id'] for r in q if r['model']==m} for m in models}
    common=set.intersection(*keys.values())
    paired={p[1:] for p in common if 'C'+p[1:] in common and 'M'+p[1:] in common}
    assert len(paired)==26
    results=[]
    for r in q+ds:
        p=r['condition']+r['id']
        inputs={k:r[k] for k in ['first','last','top','bottom']}
        pred=decide(int(r['direct']),inputs,lambda: px[p])
        assert pred['rule']==int(r['rule'])
        geom=px[p]
        fallback=geom['option'] if geom['status']=='ok' else pred['rule']
        results.append(dict(model=r['model'],chart=p,paired26=int(r['id'] in paired),common=int(p in common),
                            initial=int(r['direct']),**inputs,**pred,tool_status=geom['status'],tool_if_always=fallback))
    # Only the scorer sees labels, after all decisions.
    gold={r['sample_id']:int(r['gold_answer']) for r in data(SRC.parent/'visdeception_meta/InvertedAxis.csv')}
    for r in results:r['gold']=gold[r['chart'][1:]]
    save('cases.csv',results)
    summ=[]
    for m in (*models,'ds'):
        for scope in ['paired26','common']:
            if m=='ds' and scope=='common':continue
            for c in 'MC':
                vals=[r for r in results if r['model']==m and r[scope] and r['chart'][0]==c]
                def good(r,k):return r[k]==r['gold']
                summ.append(dict(model=m,scope=scope,view=c,n=len(vals),
                    **{k:sum(good(r,k) for r in vals) for k in ['initial','rule','chosen','tool_if_always']},
                    trigger=sum(r['trigger'] for r in vals),accepted=sum(r['action']=='geometry' for r in vals),
                    fixed=sum(not good(r,'rule') and good(r,'chosen') for r in vals),
                    harmed=sum(good(r,'rule') and not good(r,'chosen') for r in vals)))
    save('summary.csv',summ)
    tool_scores=[]
    for c in 'CM':
        allv=[(p,x) for p,x in px.items() if p[0]==c]
        good={p for p,x in allv if x['status']=='ok' and x['option']==gold[p[1:]]}
        tool_scores.append(dict(view=c,n=len(allv),accepted=sum(x['status']=='ok' for p,x in allv),correct=len(good)))
    save('geometry_scores.csv',tool_scores)
    print('geometry',Counter(v['status'] for v in px.values()),tool_scores)
    print(px['M2770'])
if __name__=='__main__':build()

