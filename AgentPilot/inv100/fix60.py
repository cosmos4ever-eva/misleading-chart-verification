from recover import *
def work(m):
 ls=sorted(Path('.').glob('[CM]*.png'));random.Random(42).shuffle(ls)
 with cf.ThreadPoolExecutor(5) as pool:list(pool.map(lambda p:task(m,p),ls[:60]))
with cf.ThreadPoolExecutor(3) as pool:list(pool.map(work,models))
