"""Offline pixel measurement for VisDeception single-series blue line charts.
The measurement and routing routines take no ID, condition name, reference value or answer label.
"""
from pathlib import Path
import sys, re, json, hashlib, math, csv
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
SRC=ROOT.parent/'inv100'
sys.path.insert(0,str(ROOT.parents[1]/'Misviz/reproduction/verify_v2/localdeps'))
import numpy as np
import cv2
cv2.setNumThreads(1)

def grade(z):
    if not math.isfinite(z):raise ValueError("nonfinite")
    if z==0:return 4
    n=1 if abs(z)<.25 else 2 if abs(z)<.75 else 3
    return 4+(n if z>0 else -n)

@lru_cache(maxsize=1)
def engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)

def ticks(img):
    # Dark vertical spine with short tick marks projecting to the left.
    dark=img.max(axis=2)<110
    left=int(np.argmax(dark[:,:img.shape[1]//2].sum(axis=0)))
    if left<25 or dark[:,left].sum()<img.shape[0]*.4:raise ValueError('axis_missing')
    ys=np.where(dark[:,left-3])[0]
    ys=[int(round(np.mean(a))) for a in np.split(ys,np.where(np.diff(ys)>1)[0]+1) if len(a)]
    if not 4<=len(ys)<=15 or np.std(np.diff(ys))>2:raise ValueError('ticks_irregular')
    clips=[]
    for y in ys:
        if y<11 or y+11>=len(img):raise ValueError('truncated_tick')
        region=img[y-10:y+11,:left-6]
        ink=np.where(region.min(axis=(0,2))<174)[0]
        if len(ink)<2:raise ValueError('no_label')
        gaps=np.where(np.diff(ink)>7)[0]
        start=ink[gaps[-1]+1] if len(gaps) else ink[0]
        patch=region[:,max(0,start-4):ink[-1]+5]
        clips.append(cv2.resize(patch,None,fx=2,fy=2))
    rec=engine().text_rec(clips)[0]
    labels=[s.replace(',','').replace('−','-').strip().rstrip('%') for s,_ in rec]
    out=dict(tick_y=ys,tick_text=[s for s,_ in rec],ocr_min=round(min(float(v) for _,v in rec),3))
    if not all(re.fullmatch(r'[-+]?\d+(?:\.\d+)?',s) for s in labels):return out,'unreadable'
    vv=np.array(list(map(float,labels)))
    if len(vv)!=len(ys) or len(np.unique(vv))<3:return out,'too_few_distinct'
    rho=float(np.corrcoef(ys,vv)[0,1])
    out['axis_r']=round(rho,5)
    slope=np.sign(vv[-1]-vv[0])
    if not slope or abs(rho)<.94 or (np.diff(vv)*slope<0).any():return out,'axis_ambiguous'
    if out['ocr_min']<.72:return out,'low_ocr'
    if any('%' in s for s,_ in rec) and not all('%' in s for s,_ in rec):return out,'unit_mismatch'
    out.update(top=float(vv[0]),bottom=float(vv[-1]))
    return out,None

def points(img):
    # Distance-transform maxima recover circular markers, independent of line slope.
    b,g,r=cv2.split(img.astype(np.int16))
    mask=((b-np.maximum(g,r))>170).astype('uint8')
    dt=cv2.distanceTransform(mask,cv2.DIST_L2,5)
    y,x=np.where((dt==cv2.dilate(dt,np.ones((5,5),'uint8'))) & (dt>2.8))
    if len(x)<2:raise ValueError('too_few_points')
    yy,xx=np.where(mask)
    xlo,xhi=x.min(),x.max()
    if xlo-xx.min()>7 or xx.max()-xhi>7 or xhi-xlo<img.shape[1]*.35:raise ValueError('missing_endpoint')
    a,b=[float(np.median(y[abs(x-k)<=2])) for k in (xlo,xhi)]
    return dict(x0=int(xlo),x1=int(xhi),y0=a,y1=b)

def measure(img):
    try:
        out,err=ticks(img)
        if err:return dict(out,status=err)
        out.update(points(img))
    except ValueError as ex:return dict(status=str(ex))
    y0,y1=out['y0'],out['y1']
    top,bottom=out['top'],out['bottom']
    u,v=out['tick_y'][0],out['tick_y'][-1]
    if min(y0,y1)<u-.30*(v-u) or max(y0,y1)>v+.30*(v-u):return dict(out,status='outside_scale')
    slope=(bottom-top)/(v-u)
    z=(y1-y0)*slope/abs(bottom-top)
    # Pixel stress test: each endpoint may move two pixels. This is not a calibrated confidence bound.
    band=4/(v-u)
    return dict(out,first=round(top+(y0-u)*slope,5),last=round(top+(y1-u)*slope,5),
                pct=round(z*100,5),option=grade(z),band_pp=round(100*band,4),
                status='ok' if grade(z-band)==grade(z+band) else 'boundary')

def run():
    # Compute all image measurements separately so a full-tool baseline is scoreable.
    work=sorted(list(SRC.glob('C*.png'))+list(SRC.glob('M*.png')))
    assert len(work)==200
    results={}
    for j,p in enumerate(work,1):
        data=p.read_bytes()
        a=measure(cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR))
        results[p.stem]=dict(a,sha256=hashlib.sha256(data).hexdigest())
        if j%40==0:print('measured',j,flush=True)
    (ROOT/'pixels.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf8')

if __name__=='__main__':run()

