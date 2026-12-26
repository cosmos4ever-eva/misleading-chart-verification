"""Read-only wrt API and original experiments. Run in any directory with Python and Pillow."""
from pathlib import Path
import json,hashlib,csv,collections
from PIL import Image,ImageChops
out=Path(__file__).resolve().parent
root=out.parents[1]
data=root/'AgentPilot'
inv=data/'inv100'
mb=data/'upstream/dataset/datasets'
def ld(p):return json.loads(p.read_text('utf8'))
def table(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def write(name,rows):
 with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def git(p):
 b=p.read_bytes()
 return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
t=ld(out/'mc_tree.json')
assert not t['truncated']
mc={f['path']:f['sha'] for f in t['tree'] if f['type']=='blob' and f['path'].startswith('dataset/')}
paths={v:k for k,v in mc.items()}
types=collections.Counter(k.split('/')[2] for k in mc if k.startswith('dataset/qa/'))
print('MC tree',t['sha'],sum(types.values()),len(types))
common=[{Path(k.split('/',2)[2]).with_suffix('').as_posix() for k in mc if k.split('/')[1]==a} for a in ('data','code','figures','qa')]
print('matched stems',len(set.intersection(*common)))
assert (out/'misvis_current.jsonl').read_bytes()==(mb/'tasks.jsonl').read_bytes()
tasks=[json.loads(l) for l in (mb/'tasks.jsonl').read_text('utf8').splitlines() if l.strip()]
hits=[]
for task in tasks:
 p=mb/task['charts']['misleading']
 sha=git(p)
 hits.append(dict(demo=task['task_id'],local=str(p.relative_to(root)),git_blob=sha,MC_file=paths.get(sha,''),VD_plot_match=''))
for c,label in [('C','clean'),('M','misleading')]:
 p=mb/tasks[5]['charts'][label]
 with Image.open(p) as im,Image.open(inv/(c+'4127.png')) as orig:
  assert orig.size==im.size==(1000,600)
  bbox=ImageChops.difference(im.convert('RGB'),orig.convert('RGB')).getbbox()
  assert bbox==(87,544,910,600)
  hits[5]['VD_plot_match']+=f'{c}4127 RGB difference bounds {bbox}. '
write('source_matches.csv',hits)
print('identical',[(x['demo'],x['MC_file']) for x in hits if x['MC_file']])
con=[json.loads(l) for l in (out/'conflict.jsonl').read_text('utf8').splitlines() if l.strip()]
print('conflict',len(con),len(set(x['conflict_id'] for x in con)),len(set(x['image_file'] for x in con)),len(set(x['source_table'] for x in con)),collections.Counter(x['answer_type'] for x in con))
gold=table(data/'visdeception_meta/InvertedAxis.csv')
print('templates',len({r['prompt'] for r in gold}),collections.Counter(r['gold_answer'] for r in gold))
g={r['sample_id']:int(r['gold_answer']) for r in gold}
models=['omni','vl','max'];methods=['direct','reflect','read','table','verify','rule']
rows=table(inv/'audit.csv')
d={(x['model'],x['condition'],x['id']):x for x in rows}
sets={c:{i for i in g if all((m,c,i) in d for m in models)} for c in 'CM'}
pairs=sets['C']&sets['M']
strict={i for i in sets['M'] if all(int(d[m,'M',i]['retried'])==0 for m in models)}
print('paired',len(pairs),len(sets['M']),len(strict))
def sign(z):return (z>4)-(z<4)
new=[];cases=[]
for scope,pool in [('paired',pairs),('common_M',sets['M']),('strict_common_M',strict)]:
 for m in models:
  for c in ('CM' if scope=='paired' else 'M'):
   rs=[]
   for i in sorted(pool,key=int):
    x=d[m,c,i];y=g[i];assert y==int(x['gold'])
    v={k:int(x[k]) for k in methods}
    assert all(1<=a<=7 for a in v.values())
    s=dict(scope=scope,model=m,condition=c,id=i,gold=y,**v,axis_order=int((float(x['top'])<float(x['bottom']))==(c=='M')),rule_ok_verify_wrong=int(v['rule']==y and v['verify']!=y),rule_wrong_verify_ok=int(v['rule']!=y and v['verify']==y),rule_ok_verify_reverse=int(v['rule']==y and sign(v['verify'])==-sign(y)),verify_keeps_direct=int(v['verify']==v['direct']),direct_ok_rule_wrong=int(v['direct']==y and v['rule']!=y))
    rs.append(s);cases.append(s)
   new.append(dict(scope=scope,model=m,condition=c,n=len(rs),**{k:sum(x[k]==x['gold'] for x in rs) for k in methods},**{k:sum(x[k] for x in rs) for k in list(rs[0])[11:]}))
write('diagnostics.csv',new);write('diagnostic_cases.csv',cases)
print(*new[:6],sep='\n')
for x in table(inv/'summary.csv'):
 m,k=x['model'],x['method']
 assert int(x['n'])==len(pairs)
 assert int(x['pair'])==sum(all(int(d[m,c,i][k])==g[i] for c in 'CM') for i in pairs)
 assert int(x['inv'])==sum(int(d[m,'M',i][k])==g[i] for i in pairs)
w=table(data/'qwen10/audit.csv');assert len(w)==320
for a in table(data/'qwen10/summary.csv'):
 s=[x for x in w if x['模型']==a['模型'] and x['策略']==a['策略']]
 assert len(s)==20
 success={c:{x['ID'] for x in s if x['条件']==c and x['标准']==x['提交']} for c in ['clean','misleading']}
 assert len(success['clean'] & success['misleading'])==int(a['配对均对'])
print('validated')


import re
from decimal import Decimal
avg=[]
for f in sorted((out/'qa').glob('*.json'),key=lambda p:int(p.stem.split('_')[-1])):
 cf=out/'data'/(f.stem+'.csv');q=ld(f)
 stem='misleading_annotations/bar_chart/'+f.stem
 assert mc['dataset/qa/'+stem+'.json']==git(f) and mc['dataset/data/'+stem+'.csv']==git(cf)
 z=[Decimal(list(a.values())[-1]) for a in table(cf)]
 assert 'average' in q['question'].lower() and q['task']=='Aggregate Values'
 vals={k:Decimal(re.findall(r'-?\d+(?:\.\d+)?',str(v))[0]) for k,v in q['options'].items()}
 x=sum(z)/len(z);gap={k:abs(sum(z)-v*len(z)) for k,v in vals.items()}
 near=[k for k,v in gap.items() if v==min(gap.values())]
 matched=[]
 for s in (mb/'samples').glob('*/data.csv'):
  try: arr=[Decimal(list(row.values())[-1]) for row in table(s)]
  except:continue
  if arr==z:matched.append(s.parent.name)
 avg.append(dict(id=f.stem.split('_')[-1],values=' '.join(map(str,z)),mean=round(x,4),options=', '.join(str(k)+'='+str(v) for k,v in vals.items()),gold=q['correctAnswer'],gold_value=vals[q['correctAnswer']],closest=' '.join(near),flag=int(q['correctAnswer'] not in near),same_series=' '.join(matched),QA='https://github.com/CinderD/MisleadingChartQA/blob/'+t['sha']+'/dataset/qa/'+stem+'.json',CSV='https://github.com/CinderD/MisleadingChartQA/blob/'+t['sha']+'/dataset/data/'+stem+'.csv'))
print('avg flags',sum(r['flag'] for r in avg),'overlap',[(x['id'],x['same_series']) for x in avg if x['same_series']]);print([x['id'] for x in avg if x['flag']])
write('average_review.csv',avg)


