from run_plus import *
from collections import Counter
from html import escape
import csv,re
sys.path.insert(0,str(ROOT.parent/'upstream/src'))
from evaluate import compute_metrics,post_process_pred
from scipy.stats import binomtest
truth=read(ROOT/'../../dev_key.json')
g={i:set(r['misleader']) for i,r in truth.items()}
assert len(g)==128 and sum(map(bool,g.values()))==83
labels=re.findall(r'^\s*- ([^:\n]+):',prompt,re.M)
assert set(labels)==set.union(*g.values())
cn=dict(zip(labels,'连续变量离散化 双轴 轴范围不当 排序不当 折线误用 饼图误用 分箱不等 刻度间距异常 轴反转 比例失真 截断轴 3D'.split()))
def name(y):return ','.join(sorted(y)) or 'no misleader'
def zh(y):return '、'.join(cn.get(t,t) for t in sorted(y)) or '无风险'
tok=Counter()
def load_direct(folder,model):
    preds={}
    for i in g:
        o=read(folder/(i+'.json'))
        assert o['id']==i and o['sha']==sha and o['finish']=='stop' and o['model']==model
        tok[model]+=o['usage']['total_tokens']
        s={t.strip() for t in post_process_pred(o['predicted_misleader'].strip())}
        if s-set(labels) or len(s)>3:print('format warning',i,s)
        preds[i]=s
    return preds
def branch(folder,baseline,visual):
    p=baseline.copy()
    for i,_,r in jobs():
        a,b,c=[read(folder/(i+'.'+x+'.json')) for x in ('vision','fusion','result')]
        assert a['model']==visual and b['model']=='deepseek-flash' and c['id']==i
        assert c['v1']==r['after'] and c['v2']==agent.decide(r,b['data'])
        tok['V2_'+visual+'_vision']+=a['usage']['total_tokens']
        tok['V2_'+visual+'_fusion']+=b['usage']['total_tokens']
        p[i]=set(c['v2'])
    return p
def stats(p,idx):
    m=compute_metrics([dict(predicted_misleader=name(p[i]),true_misleader=list(g[i])) for i in idx])
    fp=sum(bool(p[i]) and not g[i] for i in idx)
    fn=sum(bool(g[i]) and not p[i] for i in idx)
    by={}
    for t in labels:
        tp=sum(t in g[i]&p[i] for i in idx)
        fa=sum(t in p[i]-g[i] for i in idx)
        miss=sum(t in g[i]-p[i] for i in idx)
        by[t]=[tp,fa,miss,round(200*tp/(2*tp+fa+miss),2) if tp+fa+miss else None]
    tp,fa,miss=[sum(len(op(p[i],g[i])) for i in idx) for op in (set.intersection,set.difference,lambda a,b:b-a)]
    return dict(metrics=m,fp=fp,fn=fn,micro=round(200*tp/(2*tp+fa+miss),2),by=by)
def pair(a,b):
    bad=lambda p,i:bool(p[i])!=bool(g[i])
    wins=[i for i in g if bad(a,i) and not bad(b,i)]
    losses=[i for i in g if not bad(a,i) and bad(b,i)]
    return dict(win=wins,loss=losses,p=float(binomtest(len(wins),len(wins)+len(losses)).pvalue) if wins or losses else 1,changed=[i for i in g if a[i]!=b[i]])
def table(head,rows):
    return '<section><table><tr>'+''.join('<th>'+x+'</th>' for x in head.split())+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(str(c))+'</td>' for c in row)+'</tr>' for row in rows)+'</table></section>'
ds=load_direct(ROOT.parent/'definitions','deepseek-flash')
q=load_direct(ROOT/'direct',MODEL)
p={'DeepSeek':ds,'Qwen':q}
if len(list((ROOT/'qwen').glob('*.result.json')))==40:
    p['V2 · DeepSeek']=branch(ROOT.parent/'verify_v2/ds',ds,'deepseek-flash')
    p['V2 · Qwen 视觉']=branch(ROOT/'qwen',ds,MODEL)
sub=[i for i,r in truth.items() if {'bar chart','line chart'}&set(r['chart_type'])]
groups={'全部开发图':list(g),'含柱状图或折线图':sub}
out={'tokens':dict(tok),'pairs':{'direct':pair(ds,q)},'scores':{}}
if len(p)==4:out['pairs']['hybrid']=pair(*list(p.values())[2:])
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Misviz · Qwen 与 DeepSeek 对照</title><style>body{max-width:1140px;margin:auto;padding:3%;color:#193549;font:16px/1.7 system-ui}aside,th{background:#e4f4f2;padding:14px}section{overflow:auto}table{width:100%;border-collapse:collapse}td,th{text-align:right;white-space:nowrap;border-bottom:1px solid #dce6ec;padding:8px}td:first-child,th:first-child{text-align:left}h2,b,a{color:#046b62}article{display:grid;grid-template-columns:40% auto;gap:25px;border-top:1px solid #ddd;padding:16px}img{width:100%;max-height:300px;object-fit:contain}small{color:#567}@media(max-width:720px){article{display:block}}</style><small>MISVIZ / DEV · 128</small><h1>Qwen3-VL-Plus 与 DeepSeek Flash</h1><aside>前两行用相同 C 组提示直接看图。V2 固定 DeepSeek 初判与 V1、OCR 及 DeepSeek 融合，只替换 40 张的视觉分支，88 张沿用初判。8B 接口返回 model_not_found，本次使用 Plus。历史 DeepSeek 缓存可能有版本漂移。</aside>"""
for title,idx in groups.items():
    score={k:stats(y,idx) for k,y in p.items()}
    out['scores'][title]=score
    rows=[[k,*s['metrics'][:4],s['fp'],s['fn'],s['metrics'][4],s['micro']] for k,s in score.items()]
    print(title,rows)
    html+=f'<h2>{title} · {len(idx)} 张</h2>'+table('方法 准确率 精确率 召回率 宏F1 误报 漏报 完全匹配 标签微F1',rows)
html+='<p>分数为百分数。图级正例为任一风险。完全匹配只计算风险图，去掉标签分隔符两边的空格。标签微 F1 汇总所有标签的命中、误报和漏报。子集按官方图种去重，非独立测试。</p>'
for k,z in out['pairs'].items():
    html+=f"<p>{'直接检测' if k=='direct' else 'V2 视觉替换'}中，Qwen 相对 DeepSeek 纠正 {len(z['win'])} 张，新增错误 {len(z['loss'])} 张。二分类配对精确 McNemar 检验 p={z['p']:.4g}。标签集合变化 {len(z['changed'])} 张。</p>"
    print(k,len(z['win']),len(z['loss']),z['p'],len(z['changed']))
full=out['scores']['全部开发图']
assert full['DeepSeek']['metrics'][0]==71.9
if len(p)==4:assert full['V2 · DeepSeek']['metrics'][0]==84.4
html+='<h2>逐类标签 · 命中 / 误报 / 漏报 / F1</h2>'+table('类型 DS Qwen V2-DS V2-Qwen' if len(p)==4 else '类型 DS Qwen',[[cn[t],*[' / '.join(map(str,s['by'][t])) for s in full.values()]] for t in labels])
print(tok)
for t in labels:print(cn[t],[s['by'][t] for s in full.values()])
save(ROOT/'scores.json',out)
with (ROOT/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow(['ID','图种','官方',*p,'直接检测分歧','V2分支触发'])
    for i in sorted(g):
        w.writerow([i,','.join(truth[i]['chart_type']),zh(g[i]),*[zh(y[i]) for y in p.values()],ds[i]!=q[i],bool(ds[i]&{agent.LINE,agent.ORDER})])
for k,z in reversed(list(out['pairs'].items())):
    html+=f"<h2>{'直接检测' if k=='direct' else 'V2'} · 标签分歧案例</h2>"
    for i in sorted(z['changed'],key=lambda i:i not in z['win']+z['loss']):
        url='../../pilot/images/'+i+'.png'
        html+=f'<article><a href="{url}"><img src="{url}" loading=lazy></a><div><small>{i}</small><br><b>官方　{zh(g[i])}</b><br>'+''.join(f'{l}　{zh(y[i])}<br>' for l,y in p.items())+'</div></article>'
(ROOT/'report.html').write_text(html,'utf8')
