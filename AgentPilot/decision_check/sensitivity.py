"""Post-hoc robustness & routing checks. Frozen image measurements. No API access."""
from replay import ROOT, SRC, data, save, decide, grade
import numpy as np
from pathlib import Path
import cv2,json
from collections import Counter

def scale_interpretation(img,v):
    # Compare two plausible denominators, without using gold or conditioning on chart ID.
    if v['status']!='ok':return None
    dark=img.max(axis=2)<110
    x=np.argmax(dark[:,:img.shape[1]//2].sum(axis=0))
    rows=np.where(dark[:,x])[0]
    spine=np.split(rows,np.where(np.diff(rows)>1)[0]+1)
    spine=max(spine,key=len)
    span=int(spine[-1]-spine[0])
    if not (spine[0]<=v['tick_y'][0] and v['tick_y'][-1]<=spine[-1] and span>0):return None
    z=(v['y1']-v['y0'])*np.sign(v['bottom']-v['top'])/span
    return dict(spine=span,span_pct=round(z*100,4),option=grade(z),same_bin=int(v['option']==grade(z)))

def run():
    px=json.loads((ROOT/'pixels.json').read_text('utf8'))
    checks={p:scale_interpretation(cv2.imdecode(np.frombuffer((SRC/(p+'.png')).read_bytes(),np.uint8),cv2.IMREAD_COLOR),v) for p,v in px.items()}
    raw=data(ROOT/'cases.csv')
    result=[]
    for row in raw:
        if row['model']=='ds' or row['common']!='1':continue
        p=row['chart']
        a=px[p]
        s=checks[p]
        policy=decide(int(row['initial']),row,lambda:a)
        assert int(row['chosen'])==policy['chosen']
        k=policy['rule']
        diff='candidate_disagrees' in policy['cause']
        near='near_boundary' in policy['cause']
        assert int(diff or near)==policy['trigger']
        full=a['option'] if a['status']=='ok' else k
        revised=policy['chosen'] if s and s['same_bin'] else k
        result.append(dict(chart=p,model=row['model'],rule=k,conflict_only=full if diff else k,
                       boundary_only=full if near else k,either=policy['chosen'],always=full,dual_span=revised,
                       trigger_conflict=int(diff),trigger_boundary=int(near),trigger_either=int(diff or near),
                       tick_pct=a.get('pct',''),spine_pct=s['span_pct'] if s else '',
                       flags='span_disagreement' if s and not s['same_bin'] else a['status']))
    # Post-hoc comparisons for engineering diagnosis, never a new test result.
    labels={x['sample_id']:int(x['gold_answer']) for x in data(SRC.parent/'visdeception_meta/InvertedAxis.csv')}
    for r in result:r['gold']=labels[r['chart'][1:]]
    save('sensitivity_cases.csv',result)
    totals=[]
    for m in ['omni','vl','max']:
        for c in 'MC':
            rows=[a for a in result if a['model']==m and a['chart'].startswith(c)]
            totals.append(dict(model=m,view=c,n=len(rows),**{k:sum(r[k]==r['gold'] for r in rows)
                 for k in ('rule','conflict_only','boundary_only','either','always','dual_span')},
                 **{k:sum(r[k] for r in rows) for k in ('trigger_conflict','trigger_boundary','trigger_either')},
                 changed_with_span=sum(r['either']!=r['dual_span'] for r in rows)))
    save('sensitivity_summary.csv',totals)
    print('C2150',checks['C2150'],'M2770',checks['M2770'])
    print('different bins',sum(bool(v and not v['same_bin']) for v in checks.values()))
if __name__=='__main__':run()
