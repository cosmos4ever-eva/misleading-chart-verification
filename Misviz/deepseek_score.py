from deepseek_run import *
from collections import Counter
from html import escape
def read(p):return json.loads(Path(p).read_text('utf8'))
g={k:set(v['misleader']) for k,v in read('dev_key.json').items()}
assert len(g)==128 and set(g)=={x['id'] for x in rows}
models=['deepseek-flash']
D={m:{f.stem:read(f) for f in Path('baseline',m).glob('*.json')} for m in models}
def ratio(a,b):return round(a/b,4) if b else None
def stats(tp,fp,fn):
    return dict(tp=tp,fp=fp,fn=fn,precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),f1=ratio(2*tp,2*tp+fp+fn))
def calc(d):
    ids=set(d)
    assert ids<=g.keys()
    a={i:set(y['labels']) for i,y in d.items()}
    err={i for i in ids if bool(a[i])!=bool(g[i])}
    fp=sum(not g[i] for i in err)
    tp=sum(bool(a[i]) for i in ids)-fp
    n=len(ids)
    b=stats(tp,fp,len(err)-fp)
    b.update(tn=n-len(err)-tp,acc=ratio(n-len(err),n))
    def c(t):
        return stats(sum(t in a[i]&g[i] for i in ids),sum(t in a[i]-g[i] for i in ids),sum(t in g[i]-a[i] for i in ids))
    cats={t:c(t) for t in labels}
    micro=stats(*(sum(r[k] for r in cats.values()) for k in ['tp','fp','fn']))
    high={i for i in ids if (d[i]['p'] if a[i] else 1-d[i]['p'])>=.9}
    v={i for i in ids if d[i].get('verify') is True}
    return dict(n=n,backend=Counter(y['model'] for y in d.values()),binary=b,micro=micro,exact=sum(g[i]==a[i] for i in ids),disjoint=sum(bool(a[i] and g[i] and not a[i]&g[i]) for i in ids),high=len(high),high_wrong=len(high&err),verify=len(v),verify_wrong=len(v&err),conflicts=sum(bool(a[i])!=(d[i]['p']>=.5) for i in ids),brier=round(sum((d[i]['p']-bool(g[i]))**2 for i in sorted(ids))/n,4),by_label=cats)
    
d=D[models[0]]
assert all(y['model']==models[0] and type(y['verify']) is bool for y in d.values())
s=calc(d)
pos=[i for i in d if g[i]]
b=s['binary']
s['binary_macro_f1']=sum(k/(2*k+b['fp']+b['fn']) for k in (b['tp'],b['tn']))
s['positive_exact_count']=sum(set(d[i]['labels'])==g[i] for i in pos)
s['positive_exact_rate']=s['positive_exact_count']/len(pos)
s['verify_fp']=sum(not g[i] and bool(y['labels']) and y['verify'] for i,y in d.items())
s['ids']=sorted(d)
s['missing']=sorted(g.keys()-d.keys())
s['axes']=sum(bool(g[i]&{labels[2],labels[4]}) for i in d)
print({k:v for k,v in s.items() if k not in ['ids','missing','by_label']})
print(s['by_label'][labels[4]])
Path('baseline/deepseek_results.json').write_text(json.dumps(s,indent=2),'utf8')
out='<meta charset=utf-8><style>body{font:18px/1.7 system-ui;margin:auto;max-width:930px}img{width:300px;max-height:290px;object-fit:contain;float:left;margin-right:30px}section{clear:both;padding:24px;border-top:1px solid teal}</style><h1>DeepSeek Flash / Misviz dev</h1>'+str(len(d))+' / 128'
for i in sorted(d,key=lambda i:(bool(g[i])==bool(d[i]['labels']),i)):
    y=d[i]
    out+=f"""<section><img src="../pilot/images/{i}.png">{i}<br>Gold　{', '.join(sorted(g[i])) or 'None'}<br>Prediction　{', '.join(y['labels']) or 'None'}<br>p={y['p']}　verify={y['verify']}<p>{escape(y['evidence'])}</p></section>"""
Path('baseline/deepseek.html').write_text(out,'utf8')
