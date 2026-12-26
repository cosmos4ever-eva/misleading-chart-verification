from pathlib import Path
import os,json
os.chdir(Path(__file__).parent)
def read(p):return json.loads(Path(p).read_text('utf8'))
g=read('dev_key.json')
s=read('baseline/results.json')['models']
page=Path('baseline/report.html').read_text('utf8')
assert page.count('<article ')==128
for m,v in s.items():
    y={i:read('baseline/'+m+'/'+i+'.json') for i in g}
    a={(i,t) for i,r in y.items() for t in r['labels']}
    b={(i,t) for i,r in g.items() for t in r['misleader']}
    for u,w,k in [(a,b,'micro'),({i for i,_ in a},{i for i,_ in b},'binary')]:
        r=v[k]
        assert (len(u&w),len(u-w),len(w-u))==(r['tp'],r['fp'],r['fn'])
        assert round(2*len(u&w)/(len(u)+len(w)),4)==r['f1']
    assert all('images/'+i+'.png' in page and Path('pilot/images/'+i+'.png').exists() for i in y)
    print(m,'verified',len(a),len(b),sum(not g[i]['misleader'] and 'inappropriate item order' in r['labels'] for i,r in y.items()))
