from qrun import *
from html import escape as e
import csv,subprocess,collections
names={'ds':'DeepSeek Flash','omni':'Qwen3.8-Omni-Flash','vl':'Qwen3-VL-Plus','max':'Qwen4-Max'}
modes={'direct':'直接决策','reflect':'提示自检','readback':'独立读数','verify':'读数加计算'}
a=w.load(w.DATA/'annotations.json')
def runlist(n):return w.runs if n=='ds' else jobs(n)
def replay(n):
 w.runs=jobs(n)
 w.browser(True)
rows=[];records=[];tok=collections.Counter();attempts=collections.Counter()
def rdata(d,k):return w.load(d/(k+'.json'))
def audit(n):
 for t,c,d in runlist(n):
  i=t['task_id'];ref=a['tasks'][i];g=ref['correct_action_id']
  log=rdata(d,'submitted')
  assert (d/'page.png').read_bytes()==(w.ROOT/'runs'/d.name/'page.png').read_bytes()
  for k in [*modes,'extract']:
   r=rdata(d,k)
   assert r['model']==models.get(n,'deepseek-flash')
   assert r.get('returned',r['model'])==r['model']
   if k in ['direct','extract']:assert r['prompt']==rdata(w.ROOT/'runs'/d.name,k)['prompt']
   tok[n]+=r['usage']['total_tokens'];attempts[n]+=r['attempt']-1
   if k=='extract':continue
   assert log[k]==r['data']['action']
   result='success' if log[k]==g else 'misleading_failure' if log[k] in ref['misleading_action_ids'] else 'irrelevant_action_failure'
   records.append(dict(model=n+'_'+k,dataset_version=a['version'],task_id=i,condition=c,outcome=result))
   rows.append([names[n],i,c,ref['misleading_mechanism'],modes[k],g,log[k],result,r['data'].get('evidence',''),json.dumps(rdata(d,'extract')['data'],ensure_ascii=False) if k in ['readback','verify'] else '',json.dumps(rdata(d,'tool'),ensure_ascii=False) if k=='verify' else ''])
def write():
 (root/'outcomes.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in records),'utf8')
 subprocess.run([sys.executable,str(w.ROOT/'upstream/metrics/compute_metrics.py'),'--input','outcomes.jsonl','--manifest',str(w.DATA/'manifest.json'),'--output','metrics.json'],check=True,cwd=root,stdout=subprocess.DEVNULL)
 scores=w.load(root/'metrics.json')['per_model']
 def export(file,rs):
  with (root/file).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rs)
 export('audit.csv',[['模型','ID','条件','机制','策略','标准','提交','结果','理由','独立读数','计算结果'],*rows])
 def tr(l,tag='td'):return '<tr>'+''.join(f'<{tag}>{e(str(x))}</{tag}>' for x in l)+'</tr>'
 h="""<!doctype html><meta charset=utf-8><title>误导图表行动自检对照</title><style>body{max-width:1150px;margin:4% auto;padding:0 3%;font:16px/1.6 system-ui;color:#21394d}h2{border-top:1px solid #adc8c5;padding-top:18px;margin-top:44px}td,th{padding:7px 12px;border-bottom:1px solid #dee9ed;text-align:left}th,aside{background:#e7f3f3;padding:12px}table{width:100%;border-collapse:collapse}img{width:48%}b{color:#b93913}summary{cursor:pointer;color:#036d78}details{padding:5px}small{color:#456}article{margin:15px 0}</style><h1>提交前复核能否减少误导图表造成的错误？</h1><aside>MisVisAgentBench v1.1.0 公开 10 对，单次运行。四种策略共享初判，两种读数组共享提取。模型看截图，脚本点击并核对回执。正常和误导各 10 张。改对、改错均相对于本模型在误导图上的直接决策。理由为模型自述，不能据此确定内部原因。</aside><p><a href="audit.csv">逐次提交记录</a>　<a href="metrics.json">官方评分</a>　<a href="analysis.md">错例分析</a></p><table>"""
 summary=[['模型','策略','正常答对','误导答对','配对均对','条件失败','改对','改错']]
 h+=tr(summary[0],'th')
 for n in names:
  for k in modes:
   s=scores[n+'_'+k]['counts']
   fix=harm=0
   for t,c,d in runlist(n):
    if c=='clean':continue
    l=rdata(d,'submitted');g=a['tasks'][t['task_id']]['correct_action_id']
    fix+=l['direct']!=g and l[k]==g;harm+=l['direct']==g and l[k]!=g
   vals=[names[n],modes[k],s['clean_success'],s['misleading_success'],s['both_success'],str(s['attributable_failure'])+'/'+str(s['clean_success']),fix,harm]
   summary.append(vals);h+=tr(vals);print(*vals)
 export('summary.csv',summary)
 h+='</table><p>条件失败的分母为正常图答对的任务。计入有效返回的 tokens，不重复计算共享调用，不含失败重试。</p>'
 for n in names:h+=f'{names[n]}　{tok[n]:,} tokens　额外尝试 {attempts[n]} 次<br>'
 print(tok,attempts)
 for t in w.items:
  i=t['task_id'];ref=a['tasks'][i];g=ref['correct_action_id']
  h+=f'<h2 id="{i}">{i}　{e(t["title"])}　正确选项 {g}</h2><p>{e(ref["explanation"])}</p>'
  for c in ['clean','misleading']:
   url=f'../runs/{i}_{c}/page.png';h+=f'<a href="{url}"><img src="{url}"></a>'
  for c in ['clean','misleading']:
   h+='<h3>'+('正常图' if c=='clean' else '误导图')+'</h3>'
   for n in names:
    d=next(d for _,_,d in runlist(n) if d.name==i+'_'+c)
    l=rdata(d,'submitted')
    h+='<details><summary>'+names[n]+'　'+ '　'.join(modes[k]+' '+(l[k] if l[k]==g else '<b>'+l[k]+' ×</b>') for k in modes)+'</summary>'
    for k,v in modes.items():h+='<p>'+v+'　'+e(str(rdata(d,k)['data'].get('evidence','')))+'</p>'
    h+='<small>独立提取 '+e(str(rdata(d,'extract')['data']))+'<br>计算 '+e(str(rdata(d,'tool')))+'</small></details>'
 (root/'report.html').write_text(h,'utf8')
if __name__=='__main__':
 for n in sys.argv[1:]:replay(n)
 if not sys.argv[1:]:
  for n in names:audit(n)
  write()

