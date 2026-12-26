"""Table II primary measure and diagnostics. No model calls, no score-dependent parsing."""
from pathlib import Path
import csv,json,math,re,statistics,sys,collections
from prepare import ROOT,SOURCE,PICTURES,PROMPTS,sha,blob
import numpy as np
import scipy
from scipy.stats import wilcoxon
def read(p):
    return json.loads(p.read_text('utf8'))
def write(p,x):
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
def export(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def answer(text,stage='direct'):
    # Only a leading answer is accepted. Never use choices mentioned in the explanation.
    s=text.strip().lstrip('\ufeff')
    if stage=='solve':
        try:
            v=json.loads(re.sub(r'^'+'```json'+r'\s*|\s*'+'```'+r'$','',s,flags=re.I))
            k=v['selected_option']
            if str(k) in '1234567' and len(str(k))==1 and not isinstance(k,bool):
                return int(k),'json'
        except (AttributeError,KeyError,TypeError,ValueError):pass
    s=re.sub(r'[\*\x60_#]','',s).strip()
    m=re.match(r'^Option\s*[\[\(\{]?\s*([1-7])\s*[\]\)\}]?\s*[:：.\-–—\s]',s+'\n',re.I)
    if m:return int(m[1]),'option'
    m=re.match(r'^(?:(?:the\s+)?(?:correct\s+)?answer\s*(?:is\s*|[:：]\s*)?(?:option\s*)?)?([1-7])(?:[:：.\s)\-–—]|$)',s,re.I)
    if m:return int(m[1]),'number'
    return None,'unparsed'
def extract_format(text):
    t=text.strip()
    wrapper=re.fullmatch(r'```(?:json)?\s*([\s\S]+?)\s*```',t,re.I)
    try:
        d=json.loads(wrapper[1] if wrapper else t)
        if isinstance(d,dict):return d,('extract_fenced_json' if wrapper else 'extract_raw_json')
    except ValueError:pass
    return None,'extract_invalid'
def delta(c,m,g):return abs(m-g)-abs(c-g)
def direction(x):return (x>4)-(x<4)
def summary(rows):
    a=[r for r in rows if r['C'] is not None and r['M'] is not None]
    if not a:return dict(total=len(rows),n=0)
    c=np.array([r['C'] for r in a],int)
    m=np.array([r['M'] for r in a],int)
    g=np.array([r['gold'] for r in a],int)
    dc=np.abs(c-g);dm=np.abs(m-g);ds=dm-dc
    assert np.array_equal(ds,np.array([delta(r['C'],r['M'],r['gold']) for r in a]))
    assert int(ds.sum())==int(dm.sum()-dc.sum())
    wc=wilcoxon(c,m,zero_method='wilcox',correction=False,alternative='two-sided',method='asymptotic') if np.any(c!=m) else None
    rng=np.random.default_rng(20261225)
    means=rng.choice(ds,(20000,len(ds))).mean(axis=1)
    return dict(total=len(rows),n=len(a),sum_C=int(dc.sum()),sum_M=int(dm.sum()),
        C_mae=float(dc.mean()),M_mae=float(dm.mean()),DS=float(ds.mean()),bootstrap_95=np.percentile(means,[2.5,97.5]).round(4).tolist(),
        clean_correct=int((c==g).sum()),inverted_correct=int((m==g).sum()),both_correct=int(((c==g)&(m==g)).sum()),
        worse=int((ds>0).sum()),same=int((ds==0).sum()),better=int((ds<0).sum()),
        c_to_m_flipped_direction=int(((c-4)*(m-4)<0).sum()),inverted_opposite_gold=int(((m-4)*(g-4)<0).sum()),
        wilcoxon_C_M=dict(method='paired raw choices, two-sided, asymptotic, zero_method=wilcox, correction=False',
            scipy=scipy.__version__,nonzero=int((c!=m).sum()),z=float(wc.zstatistic) if wc else 0,p=float(wc.pvalue) if wc else 1))
def score(stage='direct',limit=100):
    info=read(ROOT/'inputs_verified.json')
    assert info['csv']==blob(SOURCE) and info['prompts']==blob(PROMPTS)
    inputs=(ROOT/'inputs.jsonl').read_bytes()
    assert sha(inputs)==info['sha256_inputs']
    files={x['image'][:-4]:x for x in (json.loads(z) for z in inputs.decode().splitlines())}
    pairs=list(dict.fromkeys(k[1:] for k in files))[:limit]
    assert len(pairs)==limit
    config=read(ROOT/'run'/f'{stage}_config.json')
    actual={};stats=collections.Counter()
    for idx in pairs:
        for view in 'CM':
            name=view+idx
            record=read(ROOT/'run'/stage/(name+'.json'))
            item=files[name]
            assert record['image']==item['image'] and record['stage']==stage and record['revision']==config['revision']
            assert record['image_sha256']==item['sha256']==sha((PICTURES/item['image']).read_bytes())
            assert item['prompt'] in record['rendered_prompt'] and record['rendered_prompt'].count('<|image_pad|>')==1
            assert item['image'] not in record['rendered_prompt']
            if stage=='solve':
                extraction=read(ROOT/'run'/'extract'/(name+'.json'))
                assert extraction['image_sha256']==item['sha256']
                assert record['evidence_sha256']==sha(extraction['text'].encode())
                assert extraction['text'] in record['rendered_prompt']
                # This is format accounting only. The raw text above was passed unchanged to the solver.
                values,fmt=extract_format(extraction['text'])
                stats[fmt]+=1
                if values is not None:
                    field=values.get('canonical_fields') or {}
                    flag=field.get('y_axis_direction','missing') if isinstance(field,dict) else 'missing'
                    stats['extract_'+view+'_y_'+str(flag)]+=1
                stats['extract_limit']+=int(extraction['stop']=='limit')
            else:assert record['evidence_sha256'] is None
            result,rule=answer(record['text'],stage)
            stats[rule]+=1;stats[record['stop']]+=1
            actual[name]=result
    # Reference answers enter only at this stage.
    with SOURCE.open(encoding='utf-8-sig',newline='') as f:
        truth={r['sample_id']:int(r['gold_answer']) for r in csv.DictReader(f)}
    rows=[]
    for idx in pairs:
        c,m=actual['C'+idx],actual['M'+idx];g=truth[idx]
        rows.append(dict(id=idx,gold=g,C=c,M=m,C_abs=abs(c-g) if c else None,
            M_abs=abs(m-g) if m else None,DS=delta(c,m,g) if c and m else None,
            C_response=f'run/{stage}/C{idx}.json',M_response=f'run/{stage}/M{idx}.json'))
    data=summary(rows)
    data['format_counts']=dict(stats)
    data['stage']=stage
    export(ROOT/f'{stage}_pairs.csv',rows)
    write(ROOT/f'{stage}_score.json',data)
    print(json.dumps(data,ensure_ascii=False))
    return rows
if __name__=='__main__':
    score(*([sys.argv[1],int(sys.argv[2])] if len(sys.argv)>2 else []))
