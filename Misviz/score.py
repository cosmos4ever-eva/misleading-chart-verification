from baseline import *
from collections import Counter
from html import escape
def read(p):return json.loads(Path(p).read_text('utf8'))
g={k:set(v['misleader']) for k,v in read('dev_key.json').items()}
assert len(g)==128 and set(g)=={x['id'] for x in rows}
models=['ecnu-plus','ecnu-max']
D={m:{f.stem:read(f) for f in Path('baseline',m).glob('*.json')} for m in models}
def ratio(a,b):return round(a/b,4) if b else None
def stats(tp,fp,fn):
    return dict(tp=tp,fp=fp,fn=fn,precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),f1=ratio(2*tp,2*tp+fp+fn))
def calc(d):
    ids=set(d)
    assert ids<=g.keys()
    a={i:set(y['labels']) for i,y in d.items()}
    err={i for i in ids if bool(a[i])!=bool(g[i])}
    fp=sum(not g[i] for i in err)
    tp=sum(bool(a[i]) for i in ids)-fp
    n=len(ids)
    b=stats(tp,fp,len(err)-fp)
    b.update(tn=n-len(err)-tp,acc=ratio(n-len(err),n))
    def c(t):
        return stats(sum(t in a[i]&g[i] for i in ids),sum(t in a[i]-g[i] for i in ids),sum(t in g[i]-a[i] for i in ids))
    cats={t:c(t) for t in labels}
    micro=stats(*(sum(r[k] for r in cats.values()) for k in ['tp','fp','fn']))
    high={i for i in ids if (d[i]['p'] if a[i] else 1-d[i]['p'])>=.9}
    v={i for i in ids if d[i].get('verify') is True}
    return dict(n=n,backend=Counter(y['model'] for y in d.values()),binary=b,micro=micro,exact=sum(g[i]==a[i] for i in ids),disjoint=sum(bool(a[i] and g[i] and not a[i]&g[i]) for i in ids),high=len(high),high_wrong=len(high&err),verify=len(v),verify_wrong=len(v&err),conflicts=sum(bool(a[i])!=(d[i]['p']>=.5) for i in ids),brier=round(sum((d[i]['p']-bool(g[i]))**2 for i in sorted(ids))/n,4),by_label=cats)
S={m:calc(d) for m,d in D.items()}
for m,s in S.items():print(m,{k:v for k,v in s.items() if k!='by_label'})
for t in labels:print(t,*[tuple(s['by_label'][t][k] for k in ['tp','fp','fn']) for s in S.values()])
if any(len(d)!=128 for d in D.values()):sys.exit()
def wrong(i,m):return bool(g[i])!=bool(D[m][i]['labels'])
both=[i for i in g if all(wrong(i,m) for m in models)]
print('both',len(both),'fn',sum(bool(g[i]) for i in both))
Path('baseline/results.json').write_text(json.dumps(dict(models=S,both_wrong=both),indent=2,ensure_ascii=False),'utf8')
def tab(head,rows):
    return '<table><tr>'+''.join('<th>'+h+'</th>' for h in head.split())+'</tr>'+''.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in r)+'</tr>' for r in rows)+'</table>'
def pct(x):return f'{x:.1%}'
def frac(a,b):return f'{a}/{b}（{pct(a/b)}）' if b else '—'
def confusion(x):return [x[k] for k in ['tp','fp','fn','tn']]+[pct(x[k]) for k in ['acc','precision','recall','f1']]
def cat(s,t):
    r=s['by_label'][t]
    return f"{r['tp']} / {r['fp']} / {r['fn']}　{pct(r['f1'])}"
def trigger(m):
    d=D[m]
    n=sum(wrong(i,m) for i in g)
    v={i for i in g if d[i].get('verify') is True}
    w=sum(wrong(i,m) for i in v)
    return [m,frac(w,len(v)),frac(n-w,len(g)-len(v)),f'{n*len(v)/len(g):.1f}',w,sum(y['usage']['total_tokens'] for y in d.values())]
def axes(m):
    d=D[m]
    targets={labels[2],labels[4]}
    ids={i for i in g if g[i]&targets}
    return [m,len(ids),sum(bool(d[i]['labels']) for i in ids),sum(bool(g[i]&targets&set(d[i]['labels'])) for i in ids),sum(bool(set(d[i]['labels'])&targets) for i in g.keys()-ids)]
for m in models:print(trigger(m),axes(m))
page=f"""<!doctype html><meta charset=utf-8><title>Misviz · 直接读图实验</title>
<style>body{{font:16px/1.75 system-ui;color:#183047;margin:4% auto;max-width:1080px;padding:0 4%}}h2,b,a{{color:#066960}}table{{width:100%;font-size:15px;border-collapse:collapse}}td,th{{padding:7px;text-align:left;border-bottom:1px solid #dce6ec}}th,aside{{background:#edf6f5}}aside{{padding:14px}}article{{border-top:2px solid #ddd;padding:18px 0;display:grid;grid-template-columns:29% 1fr;gap:20px}}img{{width:100%;max-height:370px;object-fit:contain}}em{{color:#be452e;font-style:normal}}button{{margin:5px;padding:7px}}[hidden]{{display:none}}summary{{cursor:pointer}}@media print{{article{{break-inside:avoid}}}}</style>
<small>MISVIZ　/　开发集 128 张　/　直接读图</small><h1>模型能否指出图表的具体误导风险？</h1>
<p>83 张有风险，45 张无风险。每图独立请求一次，统一英文提示词、12 类可多选、温度 0、最长边至多 1536 像素、JPEG 质量 94。只传匿名图和提示词，无外部核验。无效返回最多重试两次。接口返回的模型字段为 {escape(str([dict(s['backend']) for s in S.values()]))}，服务端视觉处理流程和具体权重版本未知。结果仅代表这两个接口本轮表现。</p>
<h2>1　是否存在风险</h2>
{tab('接口 命中 误报 漏报 正确排除 准确率 精确率 召回率 F1',[[m,*confusion(s['binary'])] for m,s in S.items()]+[['全报风险',83,45,0,0,'64.8%','64.8%','100%','78.7%']])}
<p>预测标签非空即判有风险。两接口共同判错 {len(both)} 张，其中共同漏报 {sum(bool(g[i]) for i in both)} 张。小样本单次探索，不作显著性或泛化结论。</p>
<h2>2　风险类型是否匹配</h2>
{tab('接口 标签完全匹配 Micro-F1 判有风险且真有风险但类别全错',[[m,frac(s['exact'],128),pct(s['micro']['f1']),frac(s['disjoint'],s['binary']['tp'])] for m,s in S.items()])}
<p>下表每格依次为命中 / 误报 / 漏报及 F1。一个多标签样本可贡献多项错误。</p>
{tab('类别 正例 Plus Max',[[t,sum(t in y for y in g.values()),*[cat(s,t) for s in S.values()]] for t in labels])}
<h3>聚焦截断轴和刻度间隔不一致</h3>
{tab('接口 涉及图片 判有任意风险 命中至少一项真实目标 其他110图报目标', [axes(m) for m in models])}
<h2>3　模型能否察觉自己的错误</h2>
{tab('接口 高置信中判错 请求核验占比 能覆盖的错误 Brier分数 概率与决策冲突',[[m,frac(s['high_wrong'],s['high']),frac(s['verify'],128),frac(s['verify_wrong'],s['binary']['fp']+s['binary']['fn']),s['brier'],s['conflicts']] for m,s in S.items()])}
<p>p 是自报的有风险概率。探索性高置信定义为判有风险且 p ≥ 0.9，或判无风险且 p ≤ 0.1。Brier 为 p 与二元真值的均方误差，越低越好。请求核验取 verify=true，未实际调用工具。不能由自报分数推断人类信任。</p>
{tab('接口 要求核验组错误率 不要求核验组错误率 等量随机预期覆盖错误 实际覆盖错误 成功响应总tokens',[trigger(m) for m in models])}
<p>随机预期为二分类错误总数乘以核验比例。覆盖错误只表示选中了错题，是否能纠正仍需下一轮实验。</p>
<details><summary>查看统一提示词</summary>{escape(prompt)}</details>
<h2>4　逐图核查</h2><p>点击图片放大。错误均相对官方标注计算，标签不一致可能涉及定义分歧。下方解释为模型原文。</p>"""
page+="""<aside><b>人工回看 · 四个案例</b>
<p><a href="../pilot/images/05a3f2bfa3df.png">肥胖率条形图</a>　首尾标注 61、36，比例约 1.69。沿图中 y=328 和 1141 两条水平线测得深色条宽约 765、174 像素，比例约 4.40。Plus 称条长成比例，Max 关注人物插图。两者都没报官方截断轴标签。未画出数值轴时，可先查条长比例是否异常，再判断可能原因。</p>
<p><a href="../pilot/images/17b9cde196fc.png">选举年份折线图</a>　1998、1999、2002 等距排列，但分别相差 1、3 年。Plus 转而解读纵轴，Max 命中刻度问题并多报一类。若横轴意在表示选举事件序列，风险解读也可能依赖语境。</p>
<p><a href="../pilot/images/0c61d7393ea5.png">体育项目排名图</a>　官方无风险标注。Max 把按数值降序排列当作排序不当，却没指出被打乱的自然顺序。建议先区分无序类别与有序类别。</p>
<p><a href="../pilot/images/013d2368ff6f.png">地区疫苗覆盖率</a>　Plus 标签完全正确，但解释称四数之和为 100%，实际是 127%。Max 加法正确却多报一类。各地区覆盖率的分母不同，不能直接当作整体构成。标签评分无法衡量解释中每条证据的可靠性。</p>
以上为目的性选例，不用于估计各类推理错误的总体占比。</aside>"""
for tag,title in [('all','全部'),('both','共同判错'),('fp','任一误报'),('fn','任一漏报'),('axis','坐标轴相关'),('diff','类别有出入')]:
    page+=f"""<button onclick="document.querySelectorAll('article').forEach(a=>a.hidden=!a.classList.contains('{tag}'))">{title}</button>"""
for i in sorted(g,key=lambda i:(i not in both,not any(wrong(i,m) for m in models),i)):
    tags=['all']
    if i in both:tags.append('both')
    if any(wrong(i,m) for m in models):tags.append('fn' if g[i] else 'fp')
    if any(set(d[i]['labels'])!=g[i] for d in D.values()):tags.append('diff')
    if any(t in g[i] or any(t in d[i]['labels'] for d in D.values()) for t in [labels[2],labels[4]]):tags.append('axis')
    src=f'../pilot/images/{i}.png'
    page+=f'<article class="{" ".join(tags)}"><a href="{src}"><img loading=lazy src="{src}">{i}</a><div><b>标注　{", ".join(sorted(g[i])) or "无"}</b>'
    for m,d in D.items():
        y=d[i]
        status='漏报' if wrong(i,m) and g[i] else '误报' if wrong(i,m) else '类型有出入' if set(y['labels'])!=g[i] else ''
        page+=f"""<p><b>{m}</b>　<em>{status}</em>　{', '.join(y['labels']) or '无'} · p={y['p']} · 核验 {y.get('verify')}<br>{escape(str(y.get('evidence')))}<br>读数　{escape(str(y.get('ticks')))}</p>"""
    page+='</div></article>'
Path('baseline/report.html').write_text(page,'utf8')
