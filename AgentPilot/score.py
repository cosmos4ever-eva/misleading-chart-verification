from webtask import *
import csv,subprocess,collections
from html import escape as e
a=load(DATA/'annotations.json')
modes={'direct':'直接决策','reflect':'提示自检','readback':'独立读数','verify':'读数与计算'}
rows=[];records=[];tokens=collections.Counter();details=''
for t,c,d in runs:
    i=t['task_id']
    ref=a['tasks'][i];g=ref['correct_action_id']
    log=load(d/'submitted.json')
    result={}
    for k in list(modes)+['extract']:
        r=load(d/(k+'.json'))
        assert r['model']=='deepseek-flash'
        tokens[k]+=r['usage']['total_tokens']
        if k=='extract':continue
        assert log[k]==r['data']['action']
        result[k]='success' if log[k]==g else 'misleading_failure' if log[k] in ref['misleading_action_ids'] else 'irrelevant_action_failure'
        records.append(dict(model='ds_'+k,dataset_version=a['version'],task_id=i,condition=c,outcome=result[k]))
    rows.append([i,c,ref['misleading_mechanism'],g,*log.values(),*result.values()])
    if c=='clean':
        details+=f'<h2>{i} · {e(t["title"])}</h2><p>{e(t["instruction"])}</p><p>官方答案 {g}　·　{e(ref["misleading_mechanism"])}　·　目标错误动作 {",".join(ref["misleading_action_ids"])}</p><div class="pair">'
    details+=f'<article><b>{"正常图" if c=="clean" else "误导图"}</b><a href="runs/{d.name}/page.png"><img loading="lazy" src="upstream/dataset/datasets/{t["charts"][c]}"></a>'
    for k,v in modes.items():
        details+=f'<p class="{"ok" if g==log[k] else "bad"}">{v} · {log[k]} {"✓" if g==log[k] else "×"}</p><small>{e(str(load(d/(k+".json"))["data"].get("evidence","")))}</small>'
    details+='<details><summary>提取值和程序计算</summary>'+e(str(load(d/'extract.json')['data']))+'<br>'+e(str(load(d/'tool.json')))+'</details></article>'
    if c=='misleading':details+='</div><p>官方解释　'+e(ref['explanation'])+'</p>'
with (ROOT/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['ID','条件','误导机制','答案',*modes.values(),*modes]);w.writerows(rows)
(ROOT/'outcomes.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in records),'utf8')
subprocess.run([sys.executable,str(ROOT/'upstream/metrics/compute_metrics.py'),'--input','outcomes.jsonl','--manifest',str(DATA/'manifest.json'),'--output','metrics.json'],check=True,cwd=ROOT,stdout=subprocess.DEVNULL)
scores=load(ROOT/'metrics.json')['per_model']
doc="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Agent 提交前核验 · MisVisAgentBench</title><style>body{max-width:1120px;margin:4% auto;padding:0 4%;color:#15374c;font:16px/1.65 system-ui}h2{margin-top:48px;border-top:1px solid #bdd;padding-top:18px}aside,th{background:#e6f4f1;padding:12px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:18px}article{padding:18px;border:1px solid #d3e1df;border-radius:12px;overflow-wrap:anywhere}img{width:100%;height:300px;object-fit:contain}article p{margin-bottom:0;font-weight:bold}details{margin-top:18px}summary{cursor:pointer}.ok,b{color:#006d5f}.bad{color:#ac391e}table{width:100%;border-collapse:collapse}td{text-align:center;border-bottom:1px solid #cde;padding:10px}@media(max-width:750px){.pair{display:block}section{overflow:auto}}</style><small>MISVISAGENTBENCH　/　v1.1.0　·　DEEPSEEK FLASH</small><h1>提交前自检能否减少误导图表引起的错误？</h1><aside>作者公开的 10 对任务，另建本地表单。模型看截图选择，程序负责点击和提交。点击图表可查看实际输入页面。模型给出的理由仅供排错。标准答案和参考表未作为输入。</aside><section><table><tr><th>方案</th><th>正常答对</th><th>误导答对</th><th>两图均对</th><th>条件失败率</th><th>定向误导率</th><th>每组总 tokens</th></tr>"""
print(tokens)
for k,v in modes.items():
    s=scores['ds_'+k]
    vals=[f"{s[q]:.1%}" if s[q]!=None else '—' for q in ['Acc_C','Acc_M','PRA','AFR_c','MSR_c']]
    cost=tokens['direct']+(tokens[k] if k!='direct' else 0)+(tokens['extract'] if k in ('verify','readback') else 0)
    print(v,vals,cost)
    doc+='<tr>'+''.join('<td>'+str(x)+'</td>' for x in [v,*vals,cost])+'</tr>'
doc+='</table></section><p>条件失败率和定向误导率仅以正常图答对的任务为分母。直接决策每图一次请求，提示自检沿用初始答案再请求一次，两种读数组均沿用初始答案再请求两次，共用同一次独立提取。各组总量包含共用初判。固定表单不比较浏览步数。仅单次运行，不代表完整基准。</p>'+details
(ROOT/'report.html').write_text(doc,'utf8')
for r in rows:print(*r[:8])
