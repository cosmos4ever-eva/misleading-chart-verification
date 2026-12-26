from agent import *
from routing import route
from common import inputs,sys
import csv,collections
sys.path.insert(0,str(ROOT.parent/'upstream/src'))
from evaluate import compute_metrics
from scipy.stats import binomtest
from html import escape
def names(s):return ','.join(sorted(s)) or 'no misleader'
def score(p,idx):
    metrics=compute_metrics([dict(predicted_misleader=names(p[i]),true_misleader=list(g[i])) for i in idx])
    false=[i for i in idx if p[i] and not g[i]]
    missed=[i for i in idx if g[i] and not p[i]]
    counts=[sum(len(op(p[i],g[i])) for i in idx) for op in (set.intersection,set.difference,lambda a,b:b-a)]
    tp,fp,fn=counts
    return dict(metrics=metrics,fp=false,fn=missed,counts=counts,micro=round(200*tp/(2*tp+fp+fn),2),exact=sum(g[i]==p[i] and bool(g[i]) for i in idx))
def compare(a,b):
    correct=lambda p,i:bool(p[i])==bool(g[i])
    win=[i for i in g if correct(b,i) and not correct(a,i)]
    loss=[i for i in g if correct(a,i) and not correct(b,i)]
    return dict(fixed=win,harmed=loss,p=float(binomtest(len(win),len(win)+len(loss)).pvalue) if win or loss else 1)
parser=argparse.ArgumentParser()
parser.add_argument('--vision',choices=list(apis),default='ds')
folder=ROOT/parser.parse_args().vision
truth=read(ROOT/'../../dev_key.json')
g={i:set(d['misleader']) for i,d in truth.items()}
base={i:set(y) for i,_,y in inputs()}
assert set(g)==set(base) and len(g)==128
v1=base.copy()
v2=base.copy()
extra=base.copy()
data={}
used=collections.Counter()
for i,_,r in jobs():
    result=read(folder/(i+'.result.json'))
    v1[i]=set(r['after'])
    vis,fus=[read(folder/(i+'.'+k+'.json')) for k in ('vision','fusion')]
    for obj in (vis,fus):used[obj['model']]+=obj['usage']['total_tokens']
    d=fus['data']
    assert result['id']==i and result['v1']==r['after'] and result['v2']==decide(r,d)
    v2[i]=set(result['v2'])
    extra[i]=set(route(result,r))
    data[i]=(result,d)
assert len(data)==40
preds={'C':base,'V1':v1,'删除两类':{i:s-{LINE,ORDER} for i,s in base.items()},'V2':v2,'V2+间距规则':extra}
sub=[i for i,x in truth.items() if {'bar chart','line chart'}&set(x['chart_type'])]
groups={'全量':list(g),'柱图或折线图':sub}
report=dict(tokens=used,groups={},pairs={k:compare(v,v2) for k,v in list(preds.items())[:3]})
html="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Misviz | 再诊断</title><style>body{max-width:1100px;margin:auto;padding:3%;font:16px/1.65 system-ui;color:#193448}table{width:100%;border-collapse:collapse}td,th{padding:8px;text-align:right;border-bottom:1px solid #d4e4e4}th,aside{background:#e6f4f1;padding:12px}td:first-child{text-align:left}h2,b,a{color:#046b62}article{border-top:1px solid #abc;display:grid;grid-template-columns:40% auto;gap:22px;padding:18px 0}img{width:100%;max-height:380px;object-fit:contain}small{color:#58717a}@media(max-width:700px){article{display:block}section{overflow:auto}}</style><h1>Misviz 开发集 · 风险重新诊断</h1>"""
html+=f"<aside>视觉分支 {apis[folder.name][0]}，融合 deepseek-flash。40 张候选各读一次全图和双裁剪，再结合 RapidOCR 结果裁定。新增有效返回共 {sum(used.values()):,} tokens。另 88 张保留原判。开发集已参与设计，结论仅供预实验。</aside>"
for title,idx in groups.items():
    report['groups'][title]={}
    html+=f'<h2>{title} · {len(idx)} 张，其中风险图 {sum(bool(g[i]) for i in idx)} 张</h2><section><table><tr>'+''.join('<th>'+x+'</th>' for x in '方案 准确率 精确率 召回率 宏F1 误报 漏报 风险图完全匹配数 标签微F1'.split())+'</tr>'
    for k,p in preds.items():
        r=score(p,idx)
        report['groups'][title][k]=r
        vals=[k,*r['metrics'][:4],len(r['fp']),len(r['fn']),r['exact'],r['micro']]
        print(vals)
        html+='<tr>'+''.join(f'<td>{x}</td>' for x in vals)+'</tr>'
    html+='</table></section>'
old=read(ROOT.parent/'verify_v1/scores.json')
for k,t in [('C','C'),('V1','verify'),('删除两类','drop_both')]:
    assert list(report['groups']['全量'][k]['metrics'])==old[t]['metrics']
html+='<p>分数为百分数。前四项按是否有风险计算。标签微 F1 汇总所有图、所有类别的标签命中与错漏。完全匹配统一去除分隔符空格。柱图或折线图按官方图型去重，仅作事后分析。V2+间距规则是看过结果后增加的诊断实验。</p><h2>逐图变化 · 点击图片查看原图</h2>'
print(report['pairs'],used)
with (folder/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow(['ID','图种','真值',*preds,'V2补对','V2补错','OCR年差','横向间距(千分比)','模型依据'])
    for i in sorted(g,key=lambda i:(v2[i]==v1[i],i)):
        a,d=data.get(i,({},{}))
        geom=a.get('geometry',{})
        new=v2[i]-v1[i]
        why=' | '.join(t+': '+d[k]['why'] for k,t in CODES.items() if t in new)
        w.writerow([i,','.join(truth[i]['chart_type']),names(g[i]),*[names(p[i]) for p in preds.values()],names(new&g[i]) if new&g[i] else '',names(new-g[i]) if new-g[i] else '',geom.get('year_deltas',''),geom.get('x_deltas',''),why])
        if not new and extra[i]==v2[i] and not(g[i] and not v1[i] and base[i]):continue
        print(i,names(g[i]),names(v1[i]),names(v2[i]),names(extra[i]))
        path='../../../pilot/images/'+i+'.png'
        html+=f'<article><a href="{path}"><img loading=lazy src="{path}"></a><div><small>{i}</small><br><b>真值</b>　{names(g[i])}<br>'+''.join(f'{k}　{names(p[i])}<br>' for k,p in preds.items())+f'<p>{escape(why)}</p>'
        if geom:html+=f"<small>年差 {geom['year_deltas']}<br>横向间距（图宽千分比） {geom['x_deltas']}</small>"
        html+='</div></article>'
save(folder/'scores.json',report)
(folder/'report.html').write_text(html+'</html>','utf8')
