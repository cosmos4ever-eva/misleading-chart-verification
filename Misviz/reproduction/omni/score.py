from run_omni import *
from collections import Counter
import csv,re
sys.path.insert(0,str(ROOT.parent/'upstream/src'))
from evaluate import compute_metrics,post_process_pred
from scipy.stats import binomtest
truth=read(ROOT/'../../dev_key.json')
g={i:set(r['misleader']) for i,r in truth.items()}
assert len(g)==128
labels=set.union(*g.values())
def parse(f,expected):
    a={};tokens=0
    for i in g:
        z=read(f/(i+'.json'))
        assert z['id']==i and z['sha']==sha and z['finish']=='stop' and z['model']==expected
        if expected==model:assert z['usage']['prompt_tokens_details']['image_tokens']>0
        tokens+=z['usage']['total_tokens']
        a[i]={s.strip() for s in post_process_pred(z['predicted_misleader'].strip())}
        if a[i]-labels or len(a[i])>3: print('nonstandard',i,a[i])
    print(expected,tokens)
    return a
def name(y):return ','.join(sorted(y)) or 'no misleader'
def counts(tp,fp,fn):
    return [tp,fp,fn,round(200*tp/(2*tp+fp+fn),2) if tp+fp+fn else None]
def measure(p):
    m=compute_metrics([dict(predicted_misleader=name(p[i]),true_misleader=list(g[i])) for i in g])
    by={t:counts(sum(t in p[i]&g[i] for i in g),sum(t in p[i]-g[i] for i in g),sum(t in g[i]-p[i] for i in g)) for t in sorted(labels)}
    micro=counts(*[sum(len(op(p[i],g[i])) for i in g) for op in (set.intersection,set.difference,lambda a,b:b-a)])
    print('micro',micro,'M',by[agent.SIZE])
    return dict(metrics=m,micro=micro,by=by,fp=sum(not g[i] and bool(p[i]) for i in g),fn=sum(bool(g[i]) and not p[i] for i in g))
p={'DS':parse(ROOT.parent/'definitions','deepseek-flash'),'VL':parse(ROOT.parent/'qwen_plus/direct','qwen3-vl-plus')}
if len(list((ROOT/'direct').glob('*.json')))==128:p['Omni']=parse(ROOT/'direct',model)
v3=ROOT.parent/'verify_v3'
audit=list(csv.DictReader((v3/'audit.csv').open(encoding='utf-8-sig')))
for k in ['V2','V3','V3+']:p[k]={r['ID']:set(post_process_pred(r[k])) for r in audit}
p['V2+signal']={i:set(y) for i,y in p['V2'].items()}
for i,y in p['V2+signal'].items():
    if len(y)<3 and read(v3/'measure'/(i+'.json'))['signals']['ratio']:y.add(agent.SIZE)
out={}
for k,y in p.items():
    print(k)
    out[k]=measure(y)
    assert not set.union(*y.values())-labels
save(ROOT/'scores.json',out)
with (ROOT/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['id','truth',*p])
    for i in g:w.writerow([i,name(g[i]),*[name(y[i]) for y in p.values()]])
if 'Omni' in p:
    for k in ['DS','VL']:
        a,b=p[k],p['Omni']
        win=sum(bool(a[i])!=bool(g[i])==bool(b[i]) for i in g)
        loss=sum(bool(b[i])!=bool(g[i])==bool(a[i]) for i in g)
        print(k,win,loss,binomtest(win,win+loss).pvalue)
    for i in ['3b69f7d5d593','ba0e5f427094','05a3f2bfa3df']:print(i,p['Omni'][i])
