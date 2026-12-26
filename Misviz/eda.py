from pathlib import Path
import os,hashlib,json,statistics as st,collections as co,shutil,html
from urllib.parse import urlparse
from PIL import Image
os.chdir(Path(__file__).parent)
def save(name,x):Path(name+'.json').write_text(json.dumps(x,ensure_ascii=False,indent=1),encoding='utf8')
data=json.loads(Path('misviz.json').read_text('utf8'))
logs={m:dict(line.split('\t') for line in Path(m+'.log').read_text('utf8').splitlines()) for m in ['direct','archive'] if Path(m+'.log').exists()}
if Path('raw.log').exists(): logs['raw']=dict(line.split('\t') for line in Path('raw.log').read_text('utf8').splitlines())
cache={x['image_path']:x for x in json.loads(Path('inventory.json').read_text('utf8')) if x['available']} if Path('inventory.json').exists() and '--refresh' not in __import__('sys').argv else {}
groups=co.defaultdict(list)
for x in data:
    p=Path(x['image_path'])
    x.update(domain=urlparse(x['image_url']).hostname,id=hashlib.sha256(('pilot1'+str(p.as_posix())).encode()).hexdigest()[:12],available=p.exists(),downloads={k:v[x['image_path']] for k,v in logs.items() if x['image_path'] in v})
    if not p.exists(): continue
    if x['image_path'] in cache:
        prev=cache[x['image_path']]
        x.update({k:prev[k] for k in ['w','h','pixel_hash','box_warning']})
        groups[x['pixel_hash']].append(x)
        continue
    with Image.open(p) as im:
        w,h=im.size
        digest=hashlib.sha256(str(im.size).encode()+im.convert('RGBA').tobytes()).hexdigest()
        x.update(w=w,h=h,pixel_hash=digest,box_warning=any(b['x']<0 or b['y']<0 or b['x']+b['width']>w or b['y']+b['height']>h for b in x['bbox']))
        groups[digest].append(x)
save('inventory',data)
save('missing',[x for x in data if not x['available']])
dups=[[x['image_path'] for x in g] for g in groups.values() if len(g)>1]
save('duplicates',dups)
def subset(rows,s):return [x for x in rows if x['split']==s]
def count(rows,k):return co.Counter(t for x in rows for t in x[k])
ok=[x for x in data if x['available']]
dev=sorted([x for x in subset(ok,'dev') if len(groups[x['pixel_hash']])==1 and not x['box_warning']],key=lambda x:x['id'])
print('duplicates',len(dups),sum(map(len,dups)),sum(len({x['split'] for x in g})>1 for g in groups.values()))
for r in [data,ok,dev,subset(ok,'val'),subset(ok,'test')]:
    print(len(r),co.Counter(len(x['misleader']) for x in r),sum(bool(x['bbox']) for x in r),sum(x.get('box_warning',False) for x in r),count(r,'misleader'))
print(count(dev,'chart_type'))
for domain,n in co.Counter(x['domain'] for x in data).most_common(5):
    a=[x for x in data if x['domain']==domain]
    print(domain,n,sum(x['available'] for x in a),sum(bool(x['misleader']) for x in a))
Path('pilot/images').mkdir(exist_ok=True,parents=True)
for x in dev:
    shutil.copyfile(x['image_path'],'pilot/images/'+x['id']+'.png')
save('pilot/inputs',[dict(id=x['id'],image='images/'+x['id']+'.png') for x in dev])
save('dev_key',{x['id']:{k:x[k] for k in ['misleader','chart_type','bbox']} for x in dev})
