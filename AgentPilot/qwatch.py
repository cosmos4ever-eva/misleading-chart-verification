from qcompare import *
done=set()
for _ in range(160):
 for n in models:
  if n not in done and len(list((root/n).glob('*/verify.json')))==20:
   print('Replaying',n,flush=True)
   subprocess.run([sys.executable,'qcompare.py',n],check=True)
   done.add(n)
 if len(done)==3:break
 time.sleep(3)
if len(done)==3:
 for n in names:audit(n)
 write()
