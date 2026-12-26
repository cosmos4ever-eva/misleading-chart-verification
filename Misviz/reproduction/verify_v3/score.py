from policy import *
import csv,collections
from html import escape
sys.path.insert(0,str(ROOT.parent/'upstream/src'))
from evaluate import compute_metrics
truth=read(ROOT/'../../dev_key.json')
g={i:set(d['misleader']) for i,d in truth.items()}
preds={k:{} for k in ['V2','V3','V3+']}
counts=collections.Counter()
rows=[]
cards=[]
def label(y):return ','.join(sorted(y)) or 'no misleader'
for i,path,c in inputs():
    f=ROOT/'ds'/(i+'.result.json')
    old=read(f)['v2'] if f.exists() else c
    raw=read(HERE/'screen'/(i+'.json'))
    d=raw['data']
    counts['tokens']+=raw['usage']['total_tokens']
    m=read(HERE/'measure'/(i+'.json'))
    counts['bars']+=len(m.get('rectangles',[]))>=2
    counts['axis']+=bool(m['axes'])
    counts['axis_review']+=m['signals']['axis']
    counts['ratio_review']+=m['signals']['ratio']
    j={}
    if m['signals']['review']:
        response=read(HERE/'judge'/(i+'.json'))
        j=response['data']
        counts['tokens']+=response['usage']['total_tokens']
        counts['judged']+=1
    a,b=[revise(old,m,d,j,t) for t in [False,True]]
    for k,y in zip(preds,[old,a,b]):
        preds[k][i]=set(y)
        assert set(old)<=set(y) and len(y)<=3
    r=m.get('rectangles',[])
    rows.append([i,label(g[i]),label(old),label(a),label(b),len(r),len(m['axes']),m['signals']['ratio'],override(m,d),str([(x['label'],x['length'],x.get('track_px')) for x in r]),j.get('M',{}).get('why','')])
    if b!=old or a!=old:
        print(i,'true',label(g[i]),'added',set(a)-set(old),set(b)-set(a))
        url='../../pilot/images/'+i+'.png'
        table=''.join(f"<tr><td>{x['label']}</td><td>{x['length']}</td><td>{x.get('track_px') or '—'}</td><td>{x.get('fill_pct','—')}</td></tr>" for x in r)
        reason='<br>'.join(escape(j[k]['why']) for k,t in mapping.items() if t in set(b)-set(old))
        cards.append((override(m,d),f"""<article><a href="{url}"><img src="{url}"></a><div><small>{i}</small><p>官方　{label(g[i])}<br>V2　{label(old)}<br>V3　{label(a)}<br>V3+　{label(b)}</p><b>DeepSeek 原始判断（可能有误）</b><p>{reason}</p>{'<b>百分比规则触发，按整条代表 100% 解释</b>' if override(m,d) else ''}{'<table><tr><th>标注</th><th>柱长 px</th><th>整条 px</th><th>填充 %</th></tr>'+table+'</table>' if table else ''}<a href="measure/{i}.json">查看原始测量</a></div></article>"""))
assert len(g)==128 and set(preds['V2'])==set(g)
print(counts)
out={'usage':dict(counts)}
html="""<!doctype html><meta charset=utf-8><title>Misviz · 柱长与坐标轴核验</title><style>body{font:16px/1.7 system-ui;color:#17344b;max-width:1110px;margin:3% auto;padding:2%}table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #acc;padding:6px;text-align:right}th,aside{background:#e2f4f3;padding:10px}article{display:grid;grid-template-columns:48% auto;gap:22px;border-top:1px solid #aaa;padding:20px 0}img{width:100%;max-height:540px;object-fit:contain}b,a,h2{color:#006761}@media(max-width:760px){article{display:block}}</style><h1>Misviz 开发集 · 柱长与坐标轴核验</h1><aside>128 张全量筛查，V3 基于原始 V2 追加风险，V3+ 另加事后百分比规则。开发集已经用于设计，尚无独立验证。</aside><h2>全图与比例失真对照</h2><table><tr><th>方案</th><th>准确率 %</th><th>整图误报</th><th>整图漏报</th><th>比例命中</th><th>比例误报</th><th>比例漏报</th><th>比例 F1 %</th></tr>"""
for k,p in preds.items():
    metrics=compute_metrics([dict(predicted_misleader=label(p[i]),true_misleader=list(g[i])) for i in g])
    fp=sum(not g[i] and bool(p[i]) for i in g)
    fn=sum(bool(g[i]) and not p[i] for i in g)
    by={}
    for t in mapping.values():
        tp,fa,miss=[sum(t in op(p[i],g[i]) for i in g) for op in (set.intersection,set.difference,lambda a,b:b-a)]
        by[t]=[tp,fa,miss,round(200*tp/(2*tp+fa+miss),2)]
    out[k]=dict(metrics=metrics,fp=fp,fn=fn,by_label=by)
    print(k,fp,fn,by)
    html+='<tr>'+''.join(f'<td>{x}</td>' for x in [k,metrics[0],fp,fn,*by[SIZE]])+'</tr>'
save(HERE/'scores.json',out)
html+='</table><p>整图只问是否有任何风险。比例失真单独对照官方标签，其他风险图也可能被误报该标签。仅补报，不撤销旧标签。长度为长边最多 1800 像素时的测量值。横条以左侧为原点，纵柱以底部为原点。空白分母代表没有通过一致性检查。</p><h2>所有发生变化的图 · 点击放大</h2>'+''.join(c for _,c in sorted(cards,reverse=True))
(HERE/'report.html').write_text(html,'utf8')
with (HERE/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    w.writerow('ID 官方 V2 V3 V3+ 匹配柱数 数值序列数 比例异常 规则触发 标注与柱长及整条像素 DeepSeek比例依据'.split())
    w.writerows(rows)
