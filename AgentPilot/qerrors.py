from qcompare import *
for n in names:
 for t,c,d in runlist(n):
  g=a['tasks'][t['task_id']]['correct_action_id']
  v=''.join(rdata(d,k)['data']['action'] if (d/(k+'.json')).exists() else '-' for k in modes)
  if v.strip(g+'-'):
   print(n,d.name,g,v)
   for k,x in zip(modes,v):
    if x not in (g,'-'):print(k,rdata(d,k)['data']['evidence'][:180])
   if (d/'tool.json').exists():print(rdata(d,'tool'))
