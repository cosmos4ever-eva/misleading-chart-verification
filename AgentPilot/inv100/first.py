from repair import *
def fix(m):
 ls=sorted(Path('.').glob('[CM]*.png'));random.Random(42).shuffle(ls)
 bad=set(r.split()[1] for r in Path('live.log').read_text().splitlines() if r.startswith(m+' ') and ' 5 ' in r)
 with cf.ThreadPoolExecutor(4) as pool:list(pool.map(lambda p:task(m,p),[p for p in ls[:40] if p.stem in bad]))
with cf.ThreadPoolExecutor(3) as pool:list(pool.map(fix,models))
