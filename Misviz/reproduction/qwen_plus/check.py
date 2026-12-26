from run_plus import *
from collections import Counter
def validate():
    totals=Counter()
    for i,path,labels in inputs():
        d=read(ROOT.parent/'definitions'/(i+'.json'))
        assert d['sha']==sha and d['model']=='deepseek-flash'
        f=ROOT/'direct'/(i+'.json')
        if f.exists():
            row=read(f)
            assert row['id']==i and row['sha']==sha and row['model']==MODEL and row['finish']=='stop'
            assert row['usage']['prompt_tokens_details']['image_tokens']>0
            totals['direct']+=1
    for i,path,r in jobs():
        assert (ROOT/'ocr'/(i+'.json')).read_bytes()==(ROOT.parent/'verify_v2/ocr'/(i+'.json')).read_bytes()
        for group,d,model in [('DS',ROOT.parent/'verify_v2/ds','deepseek-flash'),('Plus',ROOT/'qwen',MODEL)]:
            f=d/(i+'.result.json')
            if not f.exists():continue
            a=read(d/(i+'.vision.json'))
            b=read(d/(i+'.fusion.json'))
            z=read(f)
            assert a['model']==model and b['model']=='deepseek-flash'
            assert z['v1']==r['after'] and z['v2']==agent.decide(r,b['data'])
            assert z['geometry']==agent.year_check(read(ROOT/'ocr'/(i+'.json')))
            assert z['id']==i
            totals[group]+=1
    print(totals)
    return totals
if __name__=='__main__':
    assert validate()==Counter(direct=128,DS=40,Plus=40)
