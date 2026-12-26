import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'verify_v1'))
from verify import inputs,LINE,ORDER,read,save
def jobs():
    for i,path,labels in inputs():
        if {LINE,ORDER}&set(labels):
            r=read(ROOT.parent/'verify_v1/trace'/(i+'.json'))
            assert r['before']==labels and r['id']==i
            yield i,path,r
