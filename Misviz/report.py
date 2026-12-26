from eda import *
def table(head,rows):
    return '<table><tr>'+''.join(f'<th>{s}</th>' for s in head.split('|'))+'</tr>'+''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in rows)+'</table>'
def pos(a):return sum(bool(x['misleader']) for x in a)
def pct(a,b):return f'{a/b:.1%}' if b else '—'
def stats(name,a):
    b=[x for x in a if x['available']]
    return name,len(a),len(b),len(a)-len(b),pos(b),len(b)-pos(b),pct(pos(b),len(b)),sum(bool(x['bbox']) for x in b)
s=[subset(data,k) for k in ['dev','val','test']]
axis=['truncated axis','inconsistent tick intervals']
def relevant(x):return bool(set(axis)&set(x['misleader']))
a=[x for x in dev if relevant(x)]
charts=[x for x in dev if set(x['chart_type'])&{'bar chart','line chart'}]
domains=[k for k,n in co.Counter(x['domain'] for x in data).most_common() if n>=100]
def dist(k):
    return table('类别|全部标注|本地可读|缺图|预实验|验证集可读',[(t,n,count(ok,k)[t],n-count(ok,k)[t],count(dev,k)[t],count(subset(ok,'val'),k)[t]) for t,n in count(data,k).most_common()])
cross=sum(len({x['split'] for x in g})>1 for g in groups.values())
print('axis',len(a),len(charts),sum(map(relevant,charts)),sum(bool(x['bbox']) for x in a))
def predict(x):
    pool=[r for r in dev if r!=x and r['domain']==x['domain']]
    return 2*pos(pool)>=len(pool)
hits=sum(predict(x)==bool(x['misleader']) for x in dev)
print('LOO',hits,len(dev),pct(hits,len(dev)),pct(pos(dev),len(dev)))
for g in groups.values():
    if len(g)>1:print([(x['split'],x['misleader']) for x in g])
out=f"""<!doctype html><meta charset=utf-8><title>Misviz · 开题预实验</title>
<style>body{{margin:4% auto;padding:0 5%;max-width:940px;font:16px/1.8 system-ui;color:#172e42}}h2,a,b{{color:#066e68}}h2{{margin-top:2em}}table{{width:100%;font-size:14px;border-collapse:collapse}}td,th{{text-align:right;padding:6px;border-bottom:1px solid #dde5ea}}td:first-child,th:first-child{{text-align:left}}th,aside{{background:#edf6f5}}aside{{padding:18px}}img{{width:100%;height:175px;object-fit:contain}}figure{{margin:0;font-size:13px}}section{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}}@media print{{tr,figure{{break-inside:avoid}}}}</style>
<small>MISVIZ　 /　 真实网络图表　 /　 探索性分析</small>
<h1>放大坐标轴，能否减少模型误判？</h1>
<aside>建议先在 {len(dev)} 张匿名开发图上比较直接判断与局部核验。截断轴与刻度间隔不一致共涉及 {len(a)} 张，其中 {sum(bool(x['bbox']) for x in a)} 张有区域标注。样本量适合排查错误，尚不足以证明方法优越。</aside>
<h2>01　数据覆盖</h2>
{table('划分|标注|可读|缺图|有风险|无风险|风险占比|有框图', [stats(k,r) for k,r in zip(['开发 dev','验证 val','测试 test'],s)]+[stats('合计',data),stats('预实验',dev)])}
<p>后四列按可读图片统计。misleader 非空记为有风险。真实集无训练划分，测试集只用于数据质量汇总和最终冻结评测。原站与存档返回的图片均经解码，未逐张人工核对原图身份。原始链接缺失或访问失败可能造成选择偏差。</p>
<p>可读图中宽、高各自的中位数为 {st.median(x['w'] for x in ok):g}、{st.median(x['h'] for x in ok):g} 像素，短边低于 400 像素的有 {sum(min(x['w'],x['h'])<400 for x in ok)} 张。按尺寸和 RGBA 像素哈希发现 {len(dups)} 组重复，跨划分 {cross} 组。{sum(x['box_warning'] for x in ok)} 张图有框超界，预实验剔除重复组及越界图。压缩或裁剪后的近重复未检测。</p>
<h2>02　来源与标签</h2>
<aside>开发集留一法对照 · 逐张隐藏答案，用其余开发图中同域名的多数标签预测有无风险，平票或新域名猜有风险。仅用域名就答对 {hits}/{len(dev)}（{pct(hits,len(dev))}），全部猜有风险为 {pct(pos(dev),len(dev))}。这是数据偏差诊断，无法说明视觉模型真的使用了来源信息。</aside>
{table('图片域名|标注|可读|缺图|有风险|无风险|风险占比|有框图',[stats(k,[x for x in data if x['domain']==k]) for k in domains]+[stats('其他',[x for x in data if x['domain'] not in domains])])}
<p>域名表示图片托管位置。原始路径可能直接写有答案，模型只能读取匿名图片。可按来源分组检查误报，避免把图片风格当成风险依据。</p>
<h2>03　风险类型与图表类型</h2>
<p>均可多选。可读图中 {sum(len(x['misleader'])>1 for x in ok)} 张含多种风险。建议分别预测每类风险，允许同一张图命中多个标签。</p>{dist('misleader')}<br>{dist('chart_type')}
<h2>04　预实验顺序</h2>
<p><b>① 直接读图。</b> 用同一个多模态模型对全部开发样本分别判断截断轴、刻度间隔不一致。每项输出有、无、无法判断，附刻度读数和可见证据。其他风险单独记录。开发样本中 {len(dev)-pos(dev)} 张完全无风险，{pos(dev)-len(a)} 张只有其他风险，分开统计两组误报。先人工复查漏报属于看不清、读错数字还是规则误用。</p>
<p><b>② 固定放大。</b> 同一批图保留原图，再加模型定位的坐标轴裁剪图。严禁使用人工框作为输入。保持模型版本、输出格式与解码设置一致。对比每类的纠错数、改错数及额外调用成本。截断轴应结合图形编码判断，折线图纵轴非零本身不足以判为误导。刻度核验需考虑像素位置、线性或对数尺度。</p>
<p><b>③ 按需核验。</b> 仅当关键读数缺失、读数与判断冲突时触发放大或 OCR，仍缺证据则保留无法判断。与全量放大比较触发率、每图成本和同等覆盖率下的错误率。若放大几乎没有纠错，先检查裁剪和推理错误，再决定是否继续开发工具。</p>
<p>按类别列出 TP、FP、FN、精确率、召回率及弃答数。弃答不得直接算正确，另报覆盖率和已回答样本错误率。用验证集确认策略，测试集留到最后。若讨论高置信误判，需事先定义置信度来源与阈值。模型可靠性不能直接证明人类信任校准改善。</p>
<h2>05　开发集示例 · 点击查看原图</h2><section>"""
seen=set()
for t in axis+['3d',None]:
    choices=[x for x in dev if (t in x['misleader'] if t else not x['misleader']) and x['id'] not in seen]
    for x in choices[:3]:
        seen.add(x['id'])
        src='pilot/images/'+x['id']+'.png'
        out+=f'<figure><a href="{src}"><img loading="lazy" src="{src}"></a>{x["id"]} · {", ".join(x["misleader"]) or "无风险标注"}</figure>'
Path('report.html').write_text(out+'</section><p>数据来源 <a href="https://github.com/UKPLab/acl2026-misviz">UKPLab / Misviz</a> · CC BY-SA 4.0 · 图片经 PNG 转存及匿名重命名。<a href="missing.json">缺图清单</a> · <a href="pilot/inputs.json">预实验输入</a></p>',encoding='utf8')
