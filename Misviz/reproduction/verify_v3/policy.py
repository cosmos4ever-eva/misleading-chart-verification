from base import *
mapping={'M':SIZE,'T':TICK,'L':'truncated axis','O':'inverted axis'}
def override(m,d):
    bars=m.get('rectangles',[])
    valid=[a for a in bars if 'fill_pct' in a and 0<=a['label']<=100]
    return (d.get('track') is True and ('%' in str(d) or 'percent' in str(d).lower())
        and len(valid)>=3 and m['signals']['track'] and m['signals']['ratio']
        and sum(abs(a['fill_pct']-a['label'])>=10 for a in valid)>=len(valid)*.6)
def revise(old,m,d,j,rule=False):
    add=[]
    for k,label in mapping.items():
        if label in old:continue
        if k=='M':
            ok=(m['signals']['ratio'] and j.get(k,{}).get('status')=='high') or (rule and override(m,d))
        else:
            ok=m['signals']['axis'] and j.get(k,{}).get('status')=='high'
        if ok:add.append(label)
    return list(old)+add[:max(0,3-len(old))]
