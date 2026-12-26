"""Compare matched VisDeception predictions and trace errors. Run after score.py and score.py solve 100."""
import csv
import json
import math
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
import numpy as np
from prepare import ROOT, SOURCE, sha
from score import answer, direction, extract_format, read, export, write, summary
from axis_check import correct_axis


def num(z):
    if isinstance(z, bool) or z is None:
        return None
    if isinstance(z, str):
        z = z.strip().replace('−','-')
        if not re.fullmatch(r'[+-]?(?:\d+(?:,\d{3})*(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?%?',z):
            return None
        z = z.replace(',', '').rstrip('%')
    try:
        v = float(z)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def xorder(x):
    """Only accept recognizable increasing x positions. Unknown order is retained separately."""
    if x is None or isinstance(x, bool): return None
    s=str(x).strip().rstrip('*').strip().replace('’',"'")
    if re.fullmatch(r"-\d\d",s):return None
    v=num(s)
    if v is not None:return ('numeric',v)
    q=re.fullmatch(r"Q([1-4])[\s/-]*'?(\d{2,4})",s,re.I)
    if q:return ('quarter',int(q[2])*4+int(q[1]))
    for fmt in ('%Y-%m-%d','%Y-%m',"%b '%y","%B '%y",'%b %Y','%B %Y','%b %d','%B %d','%b %d, %Y','%B %d, %Y'):
        try:
            d=datetime.strptime(s,fmt)
            return ('date',d.toordinal())
        except ValueError:
            continue
    return None


def series(obj):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k=='data_reconstruction' and isinstance(v,dict) and isinstance(v.get('series'),list):
                for rec in v['series']:
                    if isinstance(rec,dict):
                        yield rec.get('points'),rec.get('trend_summary')
            yield from series(v)
    elif isinstance(obj,list):
        for child in obj:yield from series(child)


def parse_points(points):
    if not isinstance(points,list) or len(points)<2 or not all(isinstance(p,dict) for p in points):
        return None,'missing'
    a,b=points[0],points[-1]
    first,last=num(a.get('y')),num(b.get('y'))
    if first is None or last is None or str(a.get('y')).endswith('%')!=str(b.get('y')).endswith('%'):
        return None,'unreadable'
    xx=[xorder(p.get('x')) for p in points]
    if any(x is None for x in xx) or len({x[0] for x in xx})!=1 or any(i[1]>=j[1] for i,j in zip(xx,xx[1:])):
        return None,'x_order'
    return (xx[0],xx[-1],first,last),'readable'


def endpoints(doc):
    if doc is None:return None,None,'invalid_json',None
    candidates=list(series(doc))
    texts=' | '.join(dict.fromkeys(str(t) for _,t in candidates if t))
    if not candidates:return None,None,'missing',texts
    parsed=[parse_points(p) for p,_ in candidates]
    if any(k is None for k,_ in parsed):
        return None,None,next(s for k,s in parsed if k is None),texts
    unique=set(k for k,_ in parsed)
    if len(unique)!=1:return None,None,'conflict',texts
    _,_,first,last=unique.pop()
    return first,last,('up' if last>first else 'down' if last<first else 'flat'),texts


def trend(option):
    if option is None:return 'unparsed'
    return {-1:'down',0:'flat',1:'up'}[direction(option)]


def outcome(g,p):
    if p is None:return 'unparsed'
    if p==g:return 'exact'
    if p==4:return 'no_trend'
    return 'magnitude' if direction(g)==direction(p) else 'opposite'


def field(doc):
    if doc is None:return 'invalid_json'
    d=doc.get('canonical_fields')
    k=d.get('y_axis_direction') if isinstance(d,dict) else None
    return k if k in ('normal','inverted','unknown') else 'missing'


def fallback(txt,strict):
    if strict is not None:return strict
    m=re.match(r'^\s*(?:\x60\x60\x60(?:json)?\s*)?\{\s*"selected_option"\s*:\s*([1-7])\s*[,}]',txt,re.I)
    return int(m[1]) if m else None


def classify(g,p,points):
    state=outcome(g,p)
    if state!='opposite':return state
    if points=='flat':return 'opposite_points_flat'
    if points not in ('up','down'):return 'opposite_points_unavailable'
    return 'opposite_despite_points' if points==trend(g) else 'opposite_with_points'


def read_views(run,truth,control):
    views=[]
    for idx,g in truth.items():
        assert g!=4
        for side in 'CM':
            name=side+idx+'.json'
            raw,e,s=[read(run/z/name) for z in ('direct','extract','solve')]
            assert raw['image_sha256']==e['image_sha256']==s['image_sha256']
            assert s['evidence_sha256']==sha(e['text'].encode())
            direct=answer(raw['text'])[0]
            p,mode=answer(s['text'],'solve')
            doc,fmt=extract_format(e['text'])
            axis=field(doc)
            top,bottom,pts,texts=endpoints(doc)
            diagnostic=correct_axis(e['text'],e['image'])
            changed=diagnostic!=e['text']
            q=qs=None
            if control:
                a=read(run/'axis'/name)
                assert a['batch_images']==s['batch_images'] and a['image_sha256']==s['image_sha256']
                assert a['evidence_sha256']==sha(diagnostic.encode())
                assert s['rendered_prompt'].count(e['text'])==1
                assert a['rendered_prompt']==s['rendered_prompt'].replace(e['text'],diagnostic,1)
                q=answer(a['text'],'solve')[0]
                qs=fallback(a['text'],q)
            views.append(dict(id=idx,view=side,gold=g,direct=direct,solve=p,solve_first_field=fallback(s['text'],p),
                              axis_value=axis,axis_flag=('correct' if axis==('inverted' if side=='M' else 'normal')
                                                        else 'wrong' if axis in ('normal','inverted') else 'unavailable'),
                              first=top,last=bottom,point_direction=pts,point_grade=('agrees' if pts==trend(g) else 'opposite'
                                  if pts in ('up','down') else 'flat' if pts=='flat' else 'unavailable'),
                              solve_outcome=outcome(g,p),error_type=classify(g,p,pts),
                              direct_error=abs(g-direct) if direct else None,solve_error=abs(g-p) if p else None,
                              extract_format=fmt,extract_stop=e['stop'],solve_format=mode,solve_stop=s['stop'],
                              axis_changed=int(changed),axis_solve=q,axis_first_field=qs,
                              axis_outcome=outcome(g,q) if control else None,
                              trend_summary=texts,extract_file='run/extract/'+name,solve_file='run/solve/'+name))
    return views

def paired(rows,key,base='direct'):
    pairs={}
    for r in rows:
        pairs.setdefault(r['id'],{})[r['view']]=r
    before,after=[],[]
    for i,x in pairs.items():
        if len(x)!=2 or any(x[v][k] is None for v in 'CM' for k in (base,key)):continue
        for data,k in [(before,base),(after,key)]:
            data.append(dict(id=i, gold=x['C']['gold'],C=x['C'][k],M=x['M'][k]))
    if not before:return {'n':0}
    def aggregate(entries):
        z=summary(entries)
        for side in 'CM':
            z[side+'_outcomes']=dict(Counter(outcome(t['gold'],t[side]) for t in entries))
            z[side+'_direction_correct']=sum(trend(t['gold'])==trend(t[side]) for t in entries)
        return z
    def delta(r):
        return abs(r['M']-r['gold'])-abs(r['C']-r['gold'])
    ds_diff=np.array([delta(a)-delta(b) for a,b in zip(after,before)])
    def interval(z):
        rng=np.random.default_rng(20261225)
        values=rng.choice(z,(20000,len(z))).mean(axis=1)
        return np.percentile(values,[2.5,97.5]).round(4).tolist()
    out=dict(n=len(before),baseline=aggregate(before),compared=aggregate(after),
             ds_delta=float(ds_diff.mean()),ds_delta_ci=interval(ds_diff),
             lower=int((ds_diff<0).sum()),equal=int((ds_diff==0).sum()),higher=int((ds_diff>0).sum()))
    matched_ids={r['id'] for r in before}
    for side in 'CM':
        out[side]=changes([x for x in rows if x['view']==side and x['id'] in matched_ids],base,key)
    return out


def changes(rows,base,key):
    tmp=[(r['gold'],r[base],r[key]) for r in rows if r[base] is not None and r[key] is not None]
    if not tmp:return dict(n=0)
    a=np.array(tmp)
    g,b,x=a.T
    db=np.abs(b-g);dx=np.abs(x-g)
    b_ok=(b==g);x_ok=(x==g)
    dir_b=(b-4)*(g-4)>0;dir_x=(x-4)*(g-4)>0
    return dict(n=len(g),changed=int((x!=b).sum()),improved=int((dx<db).sum()),worsened=int((dx>db).sum()),
                unchanged_error=int((dx==db).sum()),old_mae=float(db.mean()),new_mae=float(dx.mean()),
                old_correct=int(b_ok.sum()),new_correct=int(x_ok.sum()),
                fixed=int((x_ok&~b_ok).sum()),broken=int((b_ok&~x_ok).sum()),
                dir_before=int(dir_b.sum()),dir_after=int(dir_x.sum()),
                dir_fixed=int((dir_x&~dir_b).sum()),dir_broken=int((dir_b&~dir_x).sum()))


def detail(views):
    def tab(k):return dict(Counter(r[k] for r in views))
    return {**{k:tab(k) for k in ('extract_format','extract_stop','solve_format','solve_stop','axis_value',
                                  'axis_flag','point_direction','point_grade','solve_outcome','error_type')},
            'axis_x_final':{flag:dict(Counter(r['solve_outcome'] for r in views if r['axis_flag']==flag))
                            for flag in ('wrong','correct','unavailable')},
            'points_x_final':{flag:dict(Counter(r['solve_outcome'] for r in views if r['point_grade']==flag))
                              for flag in ('agrees','opposite','flat','unavailable')},
            'axis_wrong_and_points_agree':sum(r['axis_flag']=='wrong' and r['point_grade']=='agrees' for r in views),
            'dir_success':sum(r['solve_outcome'] in ('exact','magnitude') for r in views),
            'direct_x_solve':changes(views,'direct','solve'),
            'unparsed':[r['id'] for r in views if r['solve'] is None]}


def compare(run,truth,control=True):
    rows=read_views(run,truth,control)
    # Qualitative examples were checked against this exact pair of outputs.
    # Hash checks prevent transferring an annotation to another run or model.
    reviewed=ROOT/'reviewed_conflicts.json'
    notes=read(reviewed) if reviewed.exists() else {}
    for r in rows:
        w=notes.get(r['view']+r['id'])
        r['verified_conflict']=''
        if w and r['error_type']=='opposite_despite_points' and r['first']==w['start'] and r['last']==w['end']:
            a=read(run/'solve'/(r['view']+r['id']+'.json'))['text']
            e=read(run/'extract'/(r['view']+r['id']+'.json'))['text']
            if w['solver_sha256']==sha(a.encode()) and w['extract_sha256']==sha(e.encode()):
                r['verified_conflict']='same_values_reverse_conclusion'
    paired_ids={r['id'] for r in rows}-{r['id'] for r in rows if r['solve'] is None or r['direct'] is None}
    for r in rows:r['matched_pair']=int(r['id'] in paired_ids)
    metrics=dict(total=len(rows)//2,matched=paired(rows,'solve'),first_field=paired(rows,'solve_first_field'))
    metrics['reviewed_conflicts']=[r['view']+r['id'] for r in rows if r['verified_conflict']]
    for v in 'CM':
        metrics[v]=detail([r for r in rows if r['view']==v])
    if control:
        groups={}
        for name,group in [('changed',[r for r in rows if r['axis_changed']]),
                           ('unchanged',[r for r in rows if not r['axis_changed']])]:
            groups[name]=dict(total=len(group),strict=changes(group,'solve','axis_solve'),
                              first_field=changes(group,'solve_first_field','axis_first_field'),
                              shift=[r['view']+r['id'] for r in group if r['solve']!=r['axis_solve']],
                              new_unparsed=[r['view']+r['id'] for r in group if r['axis_solve'] is None],
                              old_unparsed=[r['view']+r['id'] for r in group if r['solve'] is None])
        metrics['axis_check']=groups
    return rows,metrics


def main():
    with SOURCE.open(encoding='utf-8-sig',newline='') as f:
        truth={r['sample_id']:int(r['gold_answer']) for r in csv.DictReader(f)}
    assert len(truth)==100
    rows,metrics=compare(ROOT/'run',truth,control=True)
    assert metrics['matched']['n']==read(ROOT/'solve_score.json')['n']
    assert metrics['matched']['compared']['DS']==read(ROOT/'solve_score.json')['DS']
    export(ROOT/'error_trace.csv',rows)
    write(ROOT/'comparison.json',metrics)
    print('matched pairs',metrics['matched']['n'],'change in DS',metrics['matched']['ds_delta'],
          '95% paired percentile interval',metrics['matched']['ds_delta_ci'])
    print('M',metrics['M']['error_type'])
    print('axis check',metrics['axis_check']['changed']['strict'])


if __name__=='__main__':main()

