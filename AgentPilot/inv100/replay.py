from score import *
z=list(csv.DictReader(open('audit.csv',encoding='utf-8-sig')))
for r in z:
 for k in [*labels,'gold']:r[k]=int(r[k])
v={(r['model'],r['id'],r['condition']):r for r in z}
rs=[[v[m,i,c] for c in 'CM'] for m in models for i in g if all((n,i,c) in v for n in models for c in 'CM')]
export('paired',[x for z in rs for x in z])
html(rs,[stat(rs,m,k) for m in models for k in labels])
