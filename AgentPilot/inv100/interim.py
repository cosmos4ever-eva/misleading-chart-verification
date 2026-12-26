from score import *
import collections
jobs=['direct','reflect','extract','table','read','verify']
vv=[];missing=[];cache={};rs=[]
for m in models:
 for i in g:
  for c in 'CM':
   flags=[]
   for k in jobs:
    f=Path(m)/(c+i+'_'+k+'.json')
    if not f.exists():
     missing.append(dict(model=m,id=i,cond=c,method=k));continue
    a=read(f)
    flags.append(a.get('recovery',False) or a.get('repair',False) or a['attempt']>1)
    vv.append(dict(model=m,id=i,cond=c,method=k,repair=int(a.get('recovery',False) or a.get('repair',False)),retry=int(a['attempt']>1),changed=int(a.get('sent',a['prompt'])!=a['prompt']),length=int(a.get('finish','stop')!='stop'),tokens=a['usage']['total_tokens'],seconds=a['elapsed']))
   if len(flags)==6:
    x=get(m,i,c);x['retried']=int(any(flags));cache[m,i,c]=x
export('requests',vv)
if missing:export('missing',missing)
export('audit',[*cache.values()])
common={c:[i for i in g if all((m,i,c) in cache for m in models)] for c in 'CM'}
ids=[i for i in common['M'] if i in common['C']]
for m in models:
 for i in ids:rs.append([cache[m,i,c] for c in 'CM'])
print('common',len(ids),len(common['C']),len(common['M']),Counter(g[i] for i in ids))
counts=[]
for m in models:
 v=[a for a in vv if a['model']==m]
 n=sum(all((m,i,c) in cache for c in 'CM') for i in g)
 counts.append(dict(model=m,valid=len(v),missing=1200-len(v),images=sum(x[0]==m for x in cache),pairs=n,**{k:sum(r[k] for r in v) for k in ['repair','retry','changed','length','tokens']}))
print(counts);export('counts',counts)
ss=[stat(rs,m,k) for m in models for k in labels]
export('summary',ss)
for s in ss:print(*[s[k] for k in 'model method clean inv pair inv_dir pair_dir fixed harmed reverse neutral strength DS'.split()])
more=[]
for m in models:
 for c in 'CM':
  for k in labels:
   for kind in ['common','strict','full']:
    v=[cache[m,i,c] for i in g if (m,i,c) in cache and (kind=='full' or i in common[c]) and (kind!='strict' or not cache[m,i,c]['retried'])]
    more.append(dict(model=m,condition=c,method=k,scope=kind,n=len(v),correct=sum(x[k]==x['gold'] for x in v),direction=sum(dr(x[k])==dr(x['gold']) for x in v)))
export('sensitivity',more)
print([v for v in more if v['scope']=='strict' and v['condition']=='M' and v['method'] in ['rule','direct','verify']])
print('1071', '1071' in ids)
print('changed',[(r['model'],r['id'],r['method']) for r in vv if r['length']])
print('errors',[(b['model'],b['id'],b['gold'],b['rule'],b['verify'],b['pct']) for a,b in rs if b['rule']!=b['gold']])


export('paired',[x for z in rs for x in z]);html(rs,ss)
