"""Check local inputs against the authors' pinned Git tree and export a label-free inference list."""
import csv,json,hashlib,random,collections,sys,ast
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parent/'visdeception_meta'/'InvertedAxis.csv'
PICTURES=ROOT.parent/'inv100'
PROMPTS=ROOT.parent/'review'/'vis-nlp_prompts.py'
VER='a3649527692c46d0cd06baeb86f87895216cd62d'
PREFIX='ExtendedBenchmark/Benchmark/InvertedAxis/'
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def sha(b):
    return hashlib.sha256(b).hexdigest()
def read_prompts():
    obj=ast.parse(PROMPTS.read_text('utf8'))
    ret={node.targets[0].id:ast.literal_eval(node.value.func.value).strip() for node in obj.body if isinstance(node,ast.Assign)}
    assert set(ret)=={'DATA_EXTRACTION_SYSTEM_PROMPT','SOLVER_SYSTEM_PROMPT'}
    return ret
def main():
    ref=json.loads((ROOT/'official_blobs.json').read_text('utf8'))
    assert blob(SOURCE)==ref[PREFIX+'invertedaxis.csv']
    assert blob(PROMPTS)==ref['ExtendedBenchmark/Mitigation/prompts.py']
    assert all(isinstance(x,str) for x in read_prompts().values())
    if '--online' in sys.argv:
        import requests
        response=requests.get('https://api.github.com/repos/vis-nlp/visDeception/git/trees/'+VER+'?recursive=1',timeout=40)
        response.raise_for_status()
        page=response.json()
        tree={x['path']:x['sha'] for x in page['tree'] if x['type']=='blob' and (x['path'].startswith(PREFIX) or x['path'].startswith('ExtendedBenchmark/Mitigation/'))}
        assert not page['truncated'] and page['sha']==VER and ref==tree
    with SOURCE.open(encoding='utf-8-sig',newline='') as f:
        q=list(csv.DictReader(f))
    assert len(q)==len({x['sample_id'] for x in q})==100
    assert len(set(r['prompt'] for r in q))==1
    assert all(1<=int(x['gold_answer'])<=7 for x in q)
    entries=[]
    for row in q:
        idx=row['sample_id']
        for view,cond in [('C','Original'),('M','Misleading')]:
            f=PICTURES/(view+idx+'.png')
            assert blob(f)==ref[PREFIX+cond+'/'+idx+'.png']
            with Image.open(f) as im:
                assert im.size==(1000,600)
                im.verify()
            entries.append(dict(image=f.name,prompt=row['prompt'],sha256=sha(f.read_bytes())))
    assert len(set(r['sha256'] for r in entries))==200
    assert len([x for x in ref if x.endswith('.png')])==200
    # Image order is fixed. Each image is encoded as a separate, stateless conversation.
    random.Random(20261225).shuffle(entries)
    data=''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in entries)
    (ROOT/'inputs.jsonl').write_bytes(data.encode('utf8'))
    out=dict(repo='https://github.com/vis-nlp/visDeception/tree/'+VER,revision=VER,
             csv=blob(SOURCE),prompts=blob(PROMPTS),pairs=len(q),views=len(entries),
             unique_prompts=1,unique_images=200,sha256_inputs=sha(data.encode('utf8')))
    (ROOT/'inputs_verified.json').write_text(json.dumps(out,indent=2),'utf8')
    print(out)
if __name__=='__main__':main()
