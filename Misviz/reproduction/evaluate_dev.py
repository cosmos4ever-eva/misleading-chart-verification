from run import *
from collections import Counter
from html import escape
from scipy.stats import binomtest
sys.path.insert(0,str(Path('upstream/src').resolve()))
from evaluate import compute_metrics,post_process_pred
def read(p):return json.loads(Path(p).read_text('utf8'))
g={i:set(y['misleader']) for i,y in read('../dev_key.json').items()}
assert set(g)=={x['id'] for x in rows} and sum(map(bool,g.values()))==83
labels=re.findall(r'^\s*- ([^:\n]+):',full,re.M)
assert len(labels)==12 and set(labels)==set.union(*g.values())
title={'old':'旧版 JSON','names':'仅名称','definitions':'仅定义','default':'官方默认','check':'默认加证据核查'}
pred={};stats={};unknown={}
for k in title:
    folder=Path(k if k!='old' else '../baseline/deepseek-flash')
    if len(list(folder.glob('*.json')))!=128:
        print('pending',k,len(list(folder.glob('*.json'))));continue
    data=[];a={};raw_bad=[];tok=0
    for i,y in g.items():
        o=read(folder/(i+'.json'))
        if k=='old':raw=','.join(o['labels']) or 'no misleader'
        else:
            assert o['sha']==hashlib.sha256(prompts[k].encode()).hexdigest() and o['id']==i and o['finish']=='stop'
            raw=o['predicted_misleader']
        tok+=o['usage']['total_tokens']
        data.append(dict(predicted_misleader=raw,true_misleader=sorted(y)))
        a[i]={v.strip() for v in post_process_pred(raw)}
        if a[i]-set(labels) or len(a[i])>3:raw_bad.append((i,raw[:200]))
    print(k,raw_bad[:4])
    official=compute_metrics(data)
    clean=compute_metrics([{**r,'predicted_misleader':','.join(sorted(a[i])) or 'no misleader'} for i,r in zip(g,data)])
    pred[k]=a
    tp=sum(bool(a[i]) and bool(g[i]) for i in g)
    fp=sum(bool(a[i]) and not g[i] for i in g)
    em=sum(a[i]==g[i] and bool(g[i]) for i in g)
    assert round((tp+45-fp)*100/128,1)==official[0] and round(100*em/83,2)==clean[4]
    stats[k]=dict(official=official,trimmed=clean,tp=tp,fp=fp,fn=83-tp,tn=45-fp,em=em,unknown=raw_bad,tokens=tok,by_label={t:[sum(t in a[i]&g[i] for i in g),sum(t in a[i]-g[i] for i in g),sum(t in g[i]-a[i] for i in g)] for t in labels})
    print('TP FP EM',tp,fp,em)
if len(pred)!=5:sys.exit()
def pair(x,y):
    fixed=[i for i in g if bool(pred[x][i])!=bool(g[i])==bool(pred[y][i])]
    harmed=[i for i in g if bool(pred[y][i])!=bool(g[i])==bool(pred[x][i])]
    n=len(fixed)+len(harmed)
    return dict(fixed=fixed,harmed=harmed,p=binomtest(len(fixed),n).pvalue if n else 1)
pairs={x+'-'+y:pair(x,y) for x,y in [('old','default'),('names','definitions'),('names','default'),('definitions','default'),('default','check')]}
for k,r in pairs.items():print(k,len(r['fixed']),len(r['harmed']),round(r['p'],5))
Path('metrics.json').write_text(json.dumps(dict(columns=['Acc','Precision','Recall','MacroF1','EM','PM'],stats=stats,pairs=pairs),indent=2),'utf8')
def table(h,r):
    return '<table><tr>'+''.join('<th>'+x+'</th>' for x in h.split())+'</tr>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in row)+'</tr>' for row in r)+'</table>'
def show(y):return escape(', '.join(sorted(y)) or '无风险')
html="""<!doctype html><meta charset=utf-8><title>Misviz 提示词对照实验</title><style>body{margin:4% auto;max-width:1100px;padding:0 4%;font:16px/1.75 system-ui;color:#14364b}h2,a,b{color:#007567}table{border-collapse:collapse;width:100%;font-size:15px}td,th{text-align:right;padding:9px;border-bottom:1px solid #dde7eb}td:first-child,th:first-child{text-align:left}th,aside{background:#e8f5f4}aside{padding:16px}article{display:grid;grid-template-columns:34% auto;gap:24px;padding:18px 0;border-top:1px solid #ccd}img{width:100%;max-height:275px;object-fit:contain}button{margin:4px;padding:6px}em{color:#aa4218}</style>
<h1>Misviz 开发集提示词对照实验</h1><aside>DeepSeek Flash，128 张匿名图，83 张风险图，45 张无风险图。旧版复用历史结果，其余四组均采用同一输出格式和图像预处理。验证集和测试集未参与。以下按官方代码计算，分数均为百分数。</aside>
<h2>1　官方评分</h2>"""
html+=table('提示词 准确率 精确率 召回率 宏平均F1 EM PM 误报 漏报',[[title[k],*r['official'],r['fp'],r['fn']] for k,r in stats.items()])
html+='<p>EM 只在 83 张风险图中统计标签完全匹配。PM 允许非空预测为真值的子集。旧版 JSON 的标签用无空格逗号连接；新组按原始返回直接评分。</p><h2>2　评分格式检查</h2>'
html+=table('提示词 官方EM 去空格EM 去空格PM 完全命中图数 异常输出数',[[title[k],r['official'][4],*r['trimmed'][4:],r['em'],len(r['unknown'])] for k,r in stats.items()])
html+='<p>官方解析器按逗号分割，不去除每个标签前后的空格。下方按去除首尾空格后的标签比较。空格不影响二分类。</p><h2>3　同图配对比较</h2>'
html+=table('前组 后组 纠正 新增错误 净纠错 McNemar双侧p',[[*map(title.get,k.split('-')),len(r['fixed']),len(r['harmed']),len(r['fixed'])-len(r['harmed']),f"{r['p']:.3g}"] for k,r in pairs.items()])
html+='<p>按有无风险计算纠错。精确检验只用于探索，未校正多重比较。旧版对默认组同时改变了输出格式和指令，无法单独归因于定义。</p><h2>4　分类型命中 / 误报 / 漏报</h2>'
html+=table('风险类型 '+' '.join(v.replace(' ','') for v in title.values()),[[t,*[' / '.join(map(str,s['by_label'][t])) for s in stats.values()]] for t in labels])
html+='<h2>5　45 张无风险图中，哪些标签导致误报？</h2>'
html+=table('类别 '+' '.join(v.replace(' ','') for v in title.values()),[[t,*[sum(t in a[i] for i in g if not g[i]) for a in pred.values()]] for t in labels])
html+='<p>允许多选，同一张图可以同时计入多行。上一表的误报还包含在风险图上多报的类别。</p>'
html+='<h2>6　实验设置</h2><p>原论文附录 P 表 13 使用 InternVL3-38B 和 Qwen2.5-VL-72B 的验证集结果。此处迁移其对照设计。默认组直接提取官方非定位提示词，定义组删除 e.g. 示例，名称组只留类别，证据组增加判断条件检查，不使用任何工具。模型 deepseek-flash，温度 0，关闭思考，最长边 1536 像素，JPEG 94，新增组最多输出 200 tokens。原论文图 14 和源码对刻度间隔的措辞略有差异，本次以代码为准。</p>'
html+='　'.join(f'<a href="{k}/prompt.txt">{title[k]}</a>' for k in prompts)+'　<a href="../ACL2026-Misviz.pdf">论文</a>　<a href="https://github.com/UKPLab/acl2026-misviz/tree/6a6612b4a3216ea4eaef157043347c0405d70f0a">官方代码</a>'
html+='<h2>7　逐图复核</h2>'
for tag,txt in [('all','全部'),('fp','默认组误报'),('fn','默认组漏报'),('improved','名称换默认后纠正'),('worse','名称换默认后改错')]:
    html+=f"""<button onclick="document.querySelectorAll('article').forEach(a=>a.hidden=!a.classList.contains('{tag}'))">{txt}</button>"""
for i in sorted(g,key=lambda i:(bool(g[i])==bool(pred['default'][i]),i)):
    c='all '
    if bool(g[i])!=bool(pred['default'][i]):c+='fn ' if g[i] else 'fp '
    if i in pairs['names-default']['fixed']:c+='improved '
    if i in pairs['names-default']['harmed']:c+='worse '
    url=f'../pilot/images/{i}.png'
    html+=f'<article class="{c}"><a href="{url}"><img loading=lazy src="{url}">{i}</a><div><b>标注　{show(g[i])}</b>'
    for k,a in pred.items():
        tag='em' if bool(g[i])!=bool(a[i]) else 'span'
        html+=f'<br><{tag}>{title[k]}　{show(a[i])}</{tag}>'
    html+='</div></article>'
Path('report.html').write_text(html,'utf8')
