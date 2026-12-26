"""Sensitivity runs with the SAME observed initial decision and readings as the original DeepSeek factorial run."""
import deepseek_run as ds
from experiment import readcsv,src,digest,dump,load,write,outcsv,utc,fmt,seed
from pathlib import Path
import argparse, random, json, concurrent.futures as cf
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('mode',choices=['collect','run'])
 ap.add_argument('variation',choices=['numeric','reordered'])
 opt=ap.parse_args()
 # One-factor-at-a-time robustness checks. The numeric variant changes only the question sentence at adjudication.
 parent=ds.root; original_dest=ds.dest
 ds.root=parent.parent/opt.variation
 ds.root.mkdir(exist_ok=True)
 ds.dest=ds.root/'responses';ds.dest.mkdir(exist_ok=True)
 numeric=opt.variation=='numeric'
 stem,choices=ds.q.split('\n\nAnswer Options:\n')
 assert stem=='How would you describe the overall trend of the line?'
 stem2='How did the numerical value of the plotted metric change from the first observation to the last?'
 q=stem2+'\n\nAnswer Options:\n'+choices if numeric else stem+'\n\nAnswer Options:\n'+'\n'.join(reversed(choices.splitlines()))
 assert (q!=ds.q and set(q.splitlines()[3:])==set(ds.q.splitlines()[3:]))
 # Reverse display order only. Original option IDs and candidate are untouched.
 order=list(ds.blocks);rng=random.Random(seed+int(numeric)+1)
 rng.shuffle(order)
 order=order if numeric else [p for p in order if p.startswith('M')]
 blocks={}
 for p in order:
  groups=list("ABCD");rng.shuffle(groups)
  blocks[p]=groups
 plan=dict(source='deepseek',question=q,model_config=ds.base,groups=blocks,seed=seed+int(numeric)+1)
 dest=ds.root/'plan.json'
 if dest.exists():assert load(dest)==plan
 else: write(dest,plan)
 def work(p):
  out={}
  for g in blocks[p]:
   old=load(original_dest/(p+'_'+g+'.json'))
   assert old['prompt'].startswith(ds.q)
   prompt=q+old['prompt'][len(ds.q):]
   out[g]=ds.ask(p,g,prompt,opt.mode=='run')
  return p,out
 # No gold or scoring input in the generation phase.
 with cf.ThreadPoolExecutor(10) as pool:
  result=dict(pool.map(work,order))
 rows=[]
 for r in readcsv(parent/'results.csv'):
  p=r['condition']+r['id']
  if p not in result:continue
  for g in 'ABCD':
   o=result[p][g]
   r[g]=o['choice'] if o else ''
   r[g+'_reason']=o['reason'] if o else ''
  rows.append(r)
 outcsv(ds.root/'results.csv',rows)
 print(opt.variation,len(rows),sum(all(r[x] for x in 'ABCD') for r in rows),'complete')
 if ds.stop.is_set():raise SystemExit(2)
if __name__=='__main__':main()

