from score import *
for m in models:
 for c in 'CM':
  v=[b for i in g if (b:=get(m,i,c))]
  print(m,c,len(v),[(k,sum(r[k]==r['gold'] for r in v),sum(dr(r[k])==dr(r['gold']) for r in v)) for k in labels])
