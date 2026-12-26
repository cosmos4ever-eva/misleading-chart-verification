from common import ROOT,jobs,save,sys
sys.path.insert(0,str(ROOT/'localdeps'))
from rapidocr_onnxruntime import RapidOCR
import numpy as np
from PIL import Image
out=ROOT/'ocr'
out.mkdir(exist_ok=True)
engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
for i,path,_ in jobs():
    p=out/(i+'.json')
    if p.exists():continue
    im=Image.open(path).convert('RGB')
    im.thumbnail((1800,1800))
    result,_=engine(np.array(im)[:,:,::-1].copy())
    rows=[]
    for box,t,c in result or []:
        x,y=np.mean(box,axis=0)
        rows.append([t,round(1000*x/im.width),round(1000*y/im.height),round(float(c),3)])
    save(p,rows)
    print(i,len(rows),flush=True)
