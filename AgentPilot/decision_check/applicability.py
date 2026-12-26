"""Descriptive tool applicability on Misviz val only, with no tuning, no input labels beyond chart type."""
from geometry import ROOT,measure,cv2,np
from collections import Counter
import csv, json
base=ROOT.parents[1]/'Misviz'
inventory=json.loads((base/'inventory.json').read_text('utf8'))
dev=set(json.loads((base/'dev_key.json').read_text('utf8')))
counts=Counter(x.get('pixel_hash') for x in inventory if x['available'])
selected=[x for x in inventory if x['split']=='val' and x['available'] and counts[x['pixel_hash']]==1 and not x['box_warning'] and x['chart_type']==['line chart'] and x['id'] not in dev]
print('val, line chart, unique, outside dev',len(selected),flush=True)
rows=[]
for r in selected:
    img=cv2.imdecode(np.frombuffer((base/r['image_path']).read_bytes(),dtype=np.uint8),cv2.IMREAD_COLOR)
    if img is None:out={'status':'decode_failed'}
    else:
        try:out=measure(img)
        except (IndexError,cv2.error,TypeError,OverflowError) as e:out={'status':'error_'+type(e).__name__}
    rows.append(dict(id=r['id'],file=r['image_path'],width=r['w'],height=r['h'],status=out['status']))
with (ROOT/'misviz_applicability.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
print('statuses, not accuracy',Counter(r['status'] for r in rows))

