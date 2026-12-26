from score import *
import collections
def main():
 vv=[]
 rr=[]
 for m in models:
  for i in g:
   both=[]
   for c in 'CM':
    for k in ['direct','reflect','extract','table','read','verify']:
     f=Path(m)/(c+i+'_'+k+'.json')
     a=read(f)
     vv.append(dict(model=m,id=i,cond=c,method=k,repair=int(a.get('recovery',False) or a.get('repair',False)),retry=int(a['attempt']>1),changed=int(a.get('sent',a['prompt'])!=a['prompt']),length=int(a.get('finish','stop')!='stop'),tokens=a['usage']['total_tokens'],seconds=a['elapsed']))
    both.append(get(m,i,c))
   if not any(r['repair'] or r['retry'] for r in vv[-12:]):rr.append(both)
 export('requests',vv)
 stats=[stat(rr,m,k) for m in models for k in labels]
 export('strict',stats)
 for m in models:
  ss=[s for s in stats if s['model']==m]
  print(m,ss[0]['n'],[s['inv'] for s in ss],{k:sum(z[k] for z in vv if z['model']==m) for k in ['repair','retry','changed','length','tokens']})
  for r in vv:
   if r['model']==m and r['length']:print('length',r)
if __name__=='__main__':main()
