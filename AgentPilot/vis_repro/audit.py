"""Verify all messages, image hashes, paired predictions, bootstrap inputs and control replay."""
from prepare import ROOT,SOURCE,sha,read_prompts,PICTURES
from score import answer,read,summary
from axis_check import correct_axis
from compare import fallback
import json,csv,re,collections
from pathlib import Path


def check():
    inp=[json.loads(x) for x in (ROOT/'inputs.jsonl').read_text('utf8').splitlines()]
    expected=[x['image'][:-4] for x in inp]
    assert len(expected)==len(set(expected))==200
    batchnames=expected[:30]
    with SOURCE.open(encoding='utf-8-sig',newline='') as f:truth={r['sample_id']:int(r['gold_answer']) for r in csv.DictReader(f)}
    assert len(truth)==100
    main=ROOT/'run'
    direct=read(main/'direct_config.json')
    checks=ROOT/'laptop_check'
    scripts=read_prompts()
    match=checked=0
    stages=['direct','extract','solve','axis']
    config={};pred={};raw={};totals={}
    for kind in stages:
        c=read(main/(kind+'_config.json'));config[kind]=c
        assert c['stage']==('solve' if kind=='axis' else kind) and c['sampling']==False
        assert c['batch']==(6 if kind=='direct' else 16)
        assert c['max_new_tokens']==(2304 if kind=='extract' else 512)
        assert c['sha_inputs']==sha((ROOT/'inputs.jsonl').read_bytes())
        for key in ('revision','model','weights_sha256','transformers','torch','gpu','dtype','attn','seed','conv3d_memory_format'):
            assert c[key]==direct[key]
        assert c['weights_sha256']==read(ROOT/'weights.json')['files']['model.safetensors']['lfs']['sha256']
        assert {p.stem for p in (main/kind).glob('*.json')}==set(expected)
        total=0
        raw[kind]={};pred[kind]={}
        for i,n in enumerate(expected):
            b=c['batch'];k=(i//b)*b
            item=read(main/kind/(n+'.json'))
            raw[kind][n]=item
            assert item['batch_images']==[nn+'.png' for nn in expected[k:k+b]]
            if k==i:total+=item['batch_s']
            assert item['generated_tokens']==len(item['token_ids'])
            assert (item['stop']=='limit')==(item['generated_tokens']==c['max_new_tokens'])
            assert item['image']==n+'.png'
            assert item['image_sha256']==inp[i]['sha256']==sha((PICTURES/item['image']).read_bytes())
            assert item['stage']==c['stage'] and item['revision']==c['revision']
            prompt=item['rendered_prompt']
            assert prompt.count('<|image_pad|>')==1
            assert n+'.png' not in prompt
            assert (inp[i]['prompt'] in prompt)==(kind!='extract')
            if kind=='direct':
                prefix=re.match(r'^Option ([1-7]):',item['text'])
                assert prefix
                pred[kind][n]=int(prefix[1])
                if checks.is_dir() and n in batchnames and (checks/'direct'/(n+'.json')).exists():
                    local=read(checks/'direct'/(n+'.json'))
                    for key in ('image_sha256','revision','rendered_prompt','batch_images','image_grid'):
                        assert local[key]==item[key]
                    match+=int(answer(local['text'])[0]==pred[kind][n])
                    checked+=1
            elif kind=='extract':
                assert scripts['DATA_EXTRACTION_SYSTEM_PROMPT'] in prompt
            else:
                assert scripts['SOLVER_SYSTEM_PROMPT'] in prompt
                evidence=raw['extract'][n]['text']
                if kind=='axis':
                    assert item['intervention']=='correct_explicit_M_y_axis_direction_only'
                    evidence=correct_axis(evidence,n+'.png')
                assert evidence in prompt and item['evidence_sha256']==sha(evidence.encode())
                val=answer(item['text'],'solve')[0]
                if val is not None:
                    assert fallback(item['text'],None) in (val,None)
                pred[kind][n]=val
        totals[kind]=round(total,1)
        print(kind,len(raw[kind]),'generated tokens',sum(r['generated_tokens'] for r in raw[kind].values()))
    print('GPU generation seconds from batch times',totals)
    for stage in ('direct','extract'):
        assert len({r['rendered_prompt'] for r in raw[stage].values()})==1
    assert all(raw['direct'][n]['image_grid']==raw[k][n]['image_grid'] for n in expected for k in stages)
    print('initial device agreement',match,checked)
    m=read(ROOT/'comparison.json')
    for stage in ('direct','solve'):
        score=read(ROOT/(stage+'_score.json'))
        y=pred[stage]
        with (ROOT/(stage+'_pairs.csv')).open(encoding='utf-8-sig',newline='') as f:
            d={r['id']:r for r in csv.DictReader(f)}
        assert set(d)==set(truth)
        assert all(int(r['gold'])==truth[i] for i,r in d.items())
        assert all((str(y[v+i]) if y[v+i] else '')==r[v] for i,r in d.items() for v in 'CM')
        errors={i:abs(y['M'+i]-g)-abs(y['C'+i]-g) for i,g in truth.items() if y['C'+i] and y['M'+i]}
        assert sum(errors.values())/len(errors)==score['DS'] and len(errors)==score['n']
        print(stage,'n',len(errors),'sum DS',sum(errors.values()),'DS',score['DS'])
    keep=list(errors)
    def distances(k,v):
        return [abs(pred[k][v+i]-truth[i]) for i in keep]
    for k,which in [('direct','baseline'),('solve','compared')]:
        c=distances(k,'C');d=distances(k,'M')
        z=m['matched'][which]
        assert (sum(c),sum(d),c.count(0),d.count(0))==(z['sum_C'],z['sum_M'],z['clean_correct'],z['inverted_correct'])
    with (ROOT/'error_trace.csv').open(encoding='utf-8-sig',newline='') as f:
        trace=list(csv.DictReader(f))
    assert len(trace)==len({r['view']+r['id'] for r in trace})==200
    for r in trace:
        name=r['view']+r['id']
        assert int(r['matched_pair'])==int(r['id'] in keep)
        assert all(r[key]==str(pred[stage][name] or '') for key,stage in [('direct','direct'),('solve','solve'),('axis_solve','axis')])
        assert bool(int(r['axis_changed']))==(raw['axis'][name]['evidence_sha256']!=raw['solve'][name]['evidence_sha256'])
    print('All prediction, batch, pairing, input and control checks passed.')


if __name__=='__main__':check()

