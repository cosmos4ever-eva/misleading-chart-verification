from verify import ROOT,read,save,inputs,LINE,ORDER,decide
import sys,csv
sys.path.insert(0,str(ROOT.parent/'upstream/src'))
from evaluate import compute_metrics
from scipy.stats import binomtest
from html import escape
g={i:set(o['misleader']) for i,o in read(ROOT/'../../dev_key.json').items()}
base={i:set(labels) for i,_,labels in inputs()}
assert len(g)==128 and set(g)==set(base)
targets={LINE,ORDER}
traces={p.stem:read(p) for p in (ROOT/'trace').glob('*.json')}
assert set(traces)=={i for i,y in base.items() if y&targets}
post=base.copy()
for i,r in traces.items():
    assert set(r['before'])==base[i] and r['id']==i
    post[i]=set(r['after'])
    assert post[i]<=base[i] and base[i]-post[i]==set(r['removed'])<=targets
def name(s):return ','.join(sorted(s)) or 'no misleader'
def assess(pred):
    m=compute_metrics([dict(predicted_misleader=name(pred[i]),true_misleader=list(g[i])) for i in g])
    def count(a,b):
        return sum(bool(a[i]) and not b[i] for i in g)
    def label(t):
        return [sum(t in pred[i]&g[i] for i in g),sum(t in pred[i]-g[i] for i in g),sum(t in g[i]-pred[i] for i in g)]
    fixed=[i for i in g if not g[i] and base[i] and not pred[i]]
    harmed=[i for i in g if g[i] and base[i] and not pred[i]]
    return dict(metrics=m,FP=count(pred,g),FN=count(g,pred),labels={t:label(t) for t in sorted(targets)},fixed=fixed,harmed=harmed,p=binomtest(len(fixed),len(fixed)+len(harmed)).pvalue if fixed or harmed else 1)
preds={'C':base,'line_only':{i:base[i]-(base[i]-post[i]).intersection({LINE}) for i in g},'order_only':{i:base[i]-(base[i]-post[i]).intersection({ORDER}) for i in g},'verify':post,'drop_both':{i:y-targets for i,y in base.items()}}
scores={k:assess(p) for k,p in preds.items()}
views=[v for r in traces.values() for v in r['views']]
scores['usage']=dict(triggered=len(traces),views=len(views),tokens=sum(v['usage']['total_tokens'] for v in views),numeric=sum(r['sequence']!='unavailable' for r in traces.values()))
save(ROOT/'scores.json',scores)
for k,s in scores.items(): print(k,{a:b for a,b in s.items() if a not in ('fixed','harmed')})
def status(i):
    if i in scores['verify']['harmed']: return '新增漏报'
    if i in scores['verify']['fixed']: return '纠正误报'
    if g[i] & (base[i]-post[i]): return '误删真标签'
    if base[i]!=post[i]:return '撤销多余标签'
    return '保留' if i in traces else '未触发'
rows=[]
for i in sorted(g):
    r=traces.get(i,{})
    d=r['views'][-1]['data'] if r else {}
    rows.append([i,status(i),name(g[i]),name(base[i]),name(post[i]),d.get('chart',''),d.get('line',''),d.get('order',''),str(d.get('ticks','')),str(d.get('positions','')),r.get('sequence',''),len(r.get('views',[])),d.get('evidence','')])
    if i in traces and (g[i] and not post[i] or (base[i]-post[i])&g[i] or base[i]&g[i]&targets):
        print(i,status(i),g[i],base[i],post[i],d)
with (ROOT/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow('样本 状态 真值 C组 核验后 图形 折线判定 排序判定 可见标签 数值 序列检测 调用数 模型证据'.split())
    w.writerows(rows)
