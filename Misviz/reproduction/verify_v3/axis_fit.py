"""Exploratory check only, never alters scores."""
from base import *
import numpy as np
def fit(a):
    if len(a)<4:return None
    x=np.array([b['label'] for b in a],float)
    y=np.array([b['length'] for b in a],float)
    if len(set(x))<3 or np.ptp(y)==0:return None
    slope,intercept=np.polyfit(x,y,1)
    if slope<=0:return None
    x0=-intercept/slope
    r2=np.corrcoef(x,y)[0,1]**2
    return dict(zero_length_at=float(x0),r2=float(r2),possible_offset=bool(r2>=.97 and 0.1*max(x)<x0<min(x)))
if __name__=='__main__':
    save(HERE/'axis_fit.json',{p.stem:fit(read(p).get('rectangles',[])) for p in (HERE/'measure').glob('*.json')})
