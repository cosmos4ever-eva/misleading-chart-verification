from run import *
from collections import Counter
from html import escape as esc
from scipy.stats import binomtest
from decimal import Decimal as D
labels=dict(direct='直接',reflect='反思',read='图加读数',table='仅读数',verify='图加计算',rule='程序分档')
mn=dict(omni='Omni',vl='VL',max='Max')
g={r['sample_id']:int(r['gold_answer']) for r in csv.DictReader(open('../visdeception_meta/InvertedAxis.csv',encoding='utf-8-sig'))}
assert len(g)==100
assert g=={i:int(a) for i,_,_,a,_ in list(csv.reader(open('../qwen10/next100.csv',encoding='utf-8-sig')))[1:]}
def dr(x):return (x>4)-(x<4) if x else None
def rule(x):
 try:
  u,v,t,b=[D(str(x[k])) for k in ('first','last','top','bottom')]
  z=(v-u)/abs(t-b)
  return 4+(1 if z>0 else -1)*(0 if not z else 1 if abs(z)<D('.25') else 2 if abs(z)<D('.75') else 3)
 except (ArithmeticError,ValueError,TypeError):return 0
def export(k,r):
 with open(k+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,list(r[0]));w.writeheader();w.writerows(r)
def get(m,i,c):
 p=Path(m)
 files={k:p/(c+i+'_'+k+'.json') for k in [*list(labels)[:-1],'extract']}
 if not all(f.exists() for f in files.values()):return
 z={k:read(f) for k,f in files.items()}
 assert all(r['model']==models[m] and r['image']==(k!='table') for k,r in z.items())
 x=z['extract']['data']
 vals={k:int(z[k]['data']['choice']) if k!='rule' else rule(x) for k in labels}
 for k in ['read','table','verify']:assert json.dumps(x) in z[k]['prompt']
 for k in ['read','verify','reflect']:assert json.dumps(z['direct']['data']) in z[k]['prompt']
 assert z['direct']['prompt']==q+fmt and z['extract']['prompt']==extr
 tool=compute(x);tool.pop('rule',None);assert json.dumps(tool) in z['verify']['prompt']
 return dict(model=m,id=i,condition=c,gold=g[i],**vals,**{k:x[k] for k in ('first','last','top','bottom')},pct=tool.get('signed_pct'),**{k+'_reason':z[k]['data'].get('reason','') for k in list(labels)[:-1]},tokens=sum(r['usage']['total_tokens'] for r in z.values()),extra=sum(r['attempt']-1 for r in z.values()))
def stat(rows,m,k):
 v=[(a,b) for a,b in rows if a['model']==m]
 d=Counter();d.update({s:0 for s in 'clean inv pair clean_dir inv_dir pair_dir fixed harmed dir_fixed dir_harmed reverse neutral strength invalid clean_fixed clean_harmed pair_fixed pair_harmed'.split()})
 for a,b in v:
  y=a['gold'];x=a[k];z=b[k]
  co=x==y;io=z==y;cd=dr(x)==dr(y);id_=dr(z)==dr(y)
  ca=a['direct']==y;ia=b['direct']==y;ida=dr(b['direct'])==dr(y)
  d.update(dict(clean=co,inv=io,pair=co and io,clean_dir=cd,inv_dir=id_,pair_dir=cd and id_,fixed=io and not ia,harmed=ia and not io,dir_fixed=id_ and not ida,dir_harmed=ida and not id_,reverse=dr(z)==-dr(y),neutral=z==4,strength=id_ and not io,invalid=z==0,clean_fixed=co and not ca,clean_harmed=ca and not co,pair_fixed=co and io and not(ca and ia),pair_harmed=ca and ia and not(co and io)))
 assert d['inv']+d['reverse']+d['neutral']+d['strength']+d['invalid']==len(v)
 def p(s):
  f=d[s+'fixed'];h=d[s+'harmed']
  return round(binomtest(f,f+h).pvalue,8) if f+h else 1
 def mae(j):
  return sum(abs(r[j][k]-r[j]['gold']) for r in v)/len(v) if all(r[j][k] for r in v) else None
 x,y=mae(0),mae(1)
 return dict(model=m,method=k,n=len(v),**d,MAE_C=x,MAE_M=y,DS=round(y-x,3) if None not in (x,y) else None,p_pair=p('pair_'),p_inv=p(''),p_dir=p('dir_'))
def html(rs,ss):
 h='''<!doctype html><meta charset=utf-8><title>反转坐标轴对照实验</title><style>body{max-width:1160px;margin:40px auto;padding:0 4%;font:16px/1.6 system-ui;color:#152f43}table{width:100%;border-collapse:collapse}th,td{padding:7px;text-align:right;border-bottom:1px solid #dae4ea}th,aside{background:#e8f3f1;padding:10px}tr:nth-child(6n+1){border-bottom:2px solid #679894}summary{cursor:pointer;padding:10px}details{border-top:1px solid #d8e4e8}img{width:49%}b{color:#b44220}small{color:#416077}h2{margin-top:40px}a{color:#11695f}</style><h1>反转坐标轴如何影响图表判断？</h1><aside>VisDeception　{N} 对共同完整样本（计划 100 对）　每格为答对题数。七档从强下降到强增长，4 为无明确趋势。配对要求两图同时答对。改对、改错相对于本模型反转图直接作答。DS 为反转图平均绝对档差减正常图平均绝对档差。</aside><p><a href="summary.csv">汇总与检验</a>　<a href="audit.csv">读数及回答</a>　<a href="../qwen10/report.html">第一轮网页任务</a></p>'''
 def tr(v,tag='td'):return '<tr>'+''.join(f'<{tag}>{x}</{tag}>' for x in v)+'</tr>'
 h+='<table>'+tr('模型 方法 正常 反转 配对 反转方向 配对方向 改对 改错 DS'.split(),'th')
 for r in ss:h+=tr([mn[r['model']],labels[r['method']],*[r[k] for k in 'clean inv pair inv_dir pair_dir fixed harmed DS'.split()]])
 h+='</table><h2>逐对回放</h2><p>左侧正常图，右侧反转图。点击展开读数和模型理由。选项以红色显示错误，0 表示无法分档。展示顺序按三模型直接作答的反转图错误数降序。</p>'
 for i in sorted({a['id'] for a,b in rs},key=lambda i:-sum(b['direct']!=g[i] for a,b in rs if a['id']==i)):
  pair=[z for z in rs if z[0]['id']==i]
  h+=f'<details id="i{i}"><summary>题 {i}　标准 {g[i]}　反转图直接 → 图加计算　'+ '　'.join(f"{mn[b['model']]} {b['direct']} → {b['verify']}" for a,b in pair)+f'</summary><img loading=lazy src="C{i}.png"><img loading=lazy src="M{i}.png"><table>'+tr(['模型','图',*labels.values(),'首 → 末','顶 / 底','变化 %'],'th')
  for z in pair:
   for b in z:h+=tr([mn[b['model']],'正常' if b['condition']=='C' else '反转',*[str(b[k]) if b[k]==g[i] else '<b>'+str(b[k])+'</b>' for k in labels],*[esc(str(b[k]))+' → '+esc(str(b[j])) for k,j in [('first','last'),('top','bottom')]],b['pct']])
  h+='</table>'
  for z in pair:
   for b in z:h+='<details><summary>'+mn[b['model']]+(' 正常' if b['condition']=='C' else ' 反转')+'　模型理由</summary>'+''.join('<p>'+labels[k]+'　'+esc(str(b[k+'_reason']))+'</p>' for k in list(labels)[:-1])+'</details>'
  h+='</details>'
 Path('report.html').write_text(h.replace('{N}',str(len(rs)//3)),'utf8')
if __name__=='__main__':
 rows=[(get(m,i,'C'),get(m,i,'M')) for m in models for i in g]
 rows=[r for r in rows if all(r)]
 print('complete',len(rows))
 if len(rows)<300:sys.exit(1)
 ss=[stat(rows,m,k) for m in models for k in labels]
 for s in ss:print(*[s[k] for k in 'model method clean inv pair inv_dir pair_dir fixed harmed reverse neutral strength DS'.split()])
 export('summary',ss);export('audit',[r for z in rows for r in z]);html(rows,ss)

