from base import *
sys.path.insert(0,str(ROOT/'localdeps'))
import cv2,numpy as np,re
def axes(ocr):
    points=[]
    for t,x,y,c in ocr:
        s=t.replace(',','').replace('−','-').strip()
        m=re.fullmatch(r'[$€]?(-?\d+(?:\.\d+)?)([%KkMmBb]?)',s)
        if m and c>=.8:points.append((float(m[1]),x,y,m[2].lower()))
    groups=[]
    for dim in (1,2):
        seen=set()
        for p in points:
            a=sorted([q for q in points if abs(q[3-dim]-p[3-dim])<=10 and q[3]==p[3]],key=lambda q:q[dim])
            if len(a)<3 or tuple(a) in seen:continue
            seen.add(tuple(a))
            val=[q[0] for q in a]
            pos=[q[dim] for q in a]
            gaps=np.diff(pos)
            delta=np.diff(val)
            if min(gaps)<10 or not (min(delta)>0 or max(delta)<0):continue
            ratio=abs(delta/gaps)
            groups.append(dict(axis='x' if dim==1 else 'y',values=val,locations=pos,unit=p[3],nonzero=min(val)>0,reverse=bool((delta[0]>0)==(dim==2)),uneven=bool(max(ratio)>1.45*min(ratio) and max(delta)!=min(delta) or max(gaps)>1.6*min(gaps) and max(delta)==min(delta))))
    return sorted(groups,key=lambda a:-len(a['values']))[:6]
def components(img,base,span):
    # Length is always x. Cluster repeated flat fills around proposed baseline.
    h,w=img.shape[:2]
    crop=img[:,max(0,int(base-.04*w)):min(w,int(base+max(.1*w,.5*span))):2]
    if not crop.size:return []
    bins=(crop.astype(np.int32)//16)@np.array([256,16,1],np.int32)
    out=[]
    for code in np.bincount(bins.ravel()).argsort()[::-1][:18]:
        pixels=crop[bins==code]
        if len(pixels)<10:continue
        rgb=np.median(pixels,axis=0)
        if max(rgb)-min(rgb)<15 and min(rgb)>230:continue
        mask=cv2.inRange(img,np.maximum(0,rgb-24),np.minimum(255,rgb+24))
        _,_,stats,_=cv2.connectedComponentsWithStats(mask)
        for x,y,l,t,n in stats[1:]:
            if abs(x-base)>.085*w or l<max(4,w*.008) or t<max(4,h*.006) or t>.48*h or n<l*t*.72:continue
            out.append([int(x),int(y),int(l),int(t),float(n/(l*t))])
    return out
def track_end(img,x,y,l,t):
    w=img.shape[1]
    # Median along the cross-section rejects labels overlaid on bars.
    line=np.median(img[y+int(t*.15):y+int(t*.85)+1],axis=0)
    start=x+l+2
    if start+2>=w:return None
    ref=line[start]
    hits=np.where(np.max(abs(line[start:]-ref),axis=1)>42)[0]
    return int(start+hits[0]) if len(hits) else w
def bars(img,d):
    rows=[r for r in d.get('bars',[]) if isinstance(r,list) and len(r)>=4 and all(type(v) in (float,int) for v in r[:4])]
    if len(rows)<2 or d.get('direction') not in ('v','h'):return {}
    if d['direction']=='v':
        img=np.ascontiguousarray(img[::-1].transpose(1,0,2))
        rows=[[v,c,1000-b,1000-e,1000-z if z is not None else None] for v,c,b,e,z in [r[:5] if len(r)>=5 else r+[None] for r in rows]]
    h,w=img.shape[:2]
    base=np.median([r[2] for r in rows])*w/1000
    span=max(r[3]-r[2] for r in rows)*w/1000
    rect=components(img,base,span)
    rows=sorted([list(r) for r in rows],key=lambda r:r[1])
    # If the model repeated center values, require a unique common-baseline cluster.
    if len(set(r[1] for r in rows))<len(rows)/2:
        for x,y,l,t,_ in rect:
            cand=sorted({(a,b,c,f) for a,b,c,f,_ in rect if abs(a-x)<4 and abs(t-f)<.22*t+1},key=lambda v:v[1])
            cand=[q for j,q in enumerate(cand) if not j or q[1]-cand[j-1][1]>t*.5]
            if len(cand)==len(rows) and min(np.diff([q[1] for q in cand]))>=t*.9:
                for r,q in zip(rows,cand):r[1]=(q[1]+q[3]/2)*1000/h
                break
    picked=[]
    for r in rows:
        v,c,b,e=r[:4]
        def loss(q):
            x,y,l,t,f=q
            return abs((y+t/2)/h-c*.001)*3+abs(x/w-b*.001)+.22*abs((x+l)/w-e*.001)+.03*(1-f)
        possible=[q for q in rect if abs((q[1]+q[3]/2)/h-c*.001)<.055 and not any(abs(q[1]+q[3]/2-a['center'])<.4*q[3] for a in picked)]
        if not possible:continue
        x,y,l,t,_=min(possible,key=loss)
        end=track_end(img,x,y,l,t) if d.get('track') else None
        picked.append(dict(label=v,center=y+t/2,start=x,length=l,thickness=t,track_px=end-x if end else None))
    if len(picked)<2:return dict(rectangles=picked)
    b0=float(d.get('baselineValue') or 0) if d.get('zero')=='nonzero' and type(d.get('baselineValue')) in (float,int) else 0
    mx=max(a['length'] for a in picked)
    mv=max(a['label']-b0 for a in picked)
    for a in picked:
        if mv>0:a['relative_gap_pp']=round(100*(a['length']/mx-(a['label']-b0)/mv),1)
    tracks=[a['track_px'] for a in picked if a['track_px']]
    if tracks:
        mode=float(np.median(tracks))
        for a in picked:
            if a['track_px'] and abs(a['track_px']-mode)<.06*mode:
                a['fill_pct']=round(100*a['length']/a['track_px'],1)
    return dict(rectangles=picked,baseline_spread=max(a['start'] for a in picked)-min(a['start'] for a in picked),axis_origin='bottom' if d['direction']=='v' else 'left')
def compute(i,path):
    d=read(HERE/'screen'/(i+'.json'))['data']
    im=Image.open(path).convert('RGB')
    im.thumbnail((1800,1800))
    result=bars(np.array(im),d)
    result['axes']=axes(read(ocr_file(i))) if ocr_file(i).exists() else []
    result['size']=list(im.size)
    return result
if __name__=='__main__':
    for i,path,_ in inputs():
        if not ocr_file(i).exists():continue
        m=compute(i,path)
        save(HERE/'measure'/(i+'.json'),m)
        if 'rectangles' in m:print(i,len(m['rectangles']),[(a['label'],a['length'],a.get('fill_pct')) for a in m['rectangles']][:12])
