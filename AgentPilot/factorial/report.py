"""Build a filterable local case review. No JS network requests and no paid API calls."""
from pathlib import Path
import csv,json,base64
from html import escape
from collections import Counter
root=Path(__file__).resolve().parent
def read(v):
 with (root/v/'results.csv').open(encoding='utf-8-sig') as f:
  return {r['condition']+r['id']:r for r in csv.DictReader(f)}
names=['原题','明确问数值变化','选项倒序']
groups=['deepseek','numeric','reordered']
runs={v:read(v) for v in groups}
settings={v:json.loads((root/v/'plan.json').read_text('utf8'))['question'] for v in groups}
assert all(all(r[g] for g in 'ABCD') for d in runs.values() for r in d.values())
cats={'1111':'四组全对','1010':'加初判后错','1100':'加原图后错','1110':'两者同给才错','1000':'单加任一项就错'}
def cat(r):return cats.get(''.join(str(int(r[g]==r['gold'])) for g in 'ABCD'),'其他组合')
def png(k):return 'data:image/png;base64,'+base64.b64encode((root.parent/'inv100'/(k+'.png')).read_bytes()).decode()
ids=sorted([k[1:] for k in runs['deepseek'] if k.startswith('M')],key=int)
images={k:png(k) for k in runs['deepseek']}
for v in groups:
 for k,r in runs[v].items():r['pattern']=cat(r)
counts=Counter(r['pattern'] for k,r in runs["deepseek"].items() if k.startswith("M"))
html="""<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>反转轴实验 · 逐图复核</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#182e3b;background:#f3f6f7;font:16px/1.65 system-ui,'Microsoft Yahei',sans-serif}main{max-width:1160px;margin:auto;padding:28px 24px 50px}p,h1,h2{margin:0 0 12px}h1{font-size:clamp(22px,4vw,29px)}h2{font-size:19px}small,.note{color:#526571;font-size:14px}a{color:#116777}header{border-bottom:1px solid #bcccd1;margin-bottom:16px}nav,.flex{display:flex;align-items:center;gap:10px;flex-wrap:wrap}nav{margin:14px 0}select,button{font:inherit;color:#123c49;border:1px solid #b3c8cf;padding:5px 10px;border-radius:6px;background:white;cursor:pointer}button:disabled{opacity:.4}button:hover:not(:disabled){background:#e6f4f4}section{background:#fff;border:1px solid #dbe5e9;padding:19px;border-radius:10px;margin:12px 0}table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:8px 12px;border-bottom:1px solid #dce7eb;vertical-align:top}th{font-weight:600;background:#eef4f6}td:first-child{white-space:nowrap}td:nth-child(2){min-width:8em}.good{color:#096654}.bad{color:#ac441a}img{max-width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.t{overflow:auto}.accent{color:#096654}pre{white-space:pre-wrap;font:14px/1.6 system-ui}.line{padding:10px 12px;background:#eef4f6;border-left:3px solid #147668}summary{cursor:pointer}#choices{display:flex;flex-wrap:wrap;gap:4px}#choices button{font-size:14px;padding:3px 10px}#choices button.hit{background:#105a63;color:#fff;border-color:#105a63}.bar{display:inline-block;background:#22756d;height:10px;vertical-align:middle;margin:0 8px 0 3px}#bars{line-height:2.1}.barlabel{display:inline-block;width:8.5em;font-size:14px}#pool{font-size:14px;color:#576d77}
@media(max-width:760px){.grid{grid-template-columns:1fr}main{padding:16px 10px}section{padding:13px 9px}th,td{padding:7px}.barlabel{width:7.9em}}
</style><main>
<header><small>VISDECEPTION　/　DEEPSEEK FLASH　/　2026.12.23</small><h1>原图和初判怎样改变最终选择？</h1>
<p>原题反转图中，只给读数和计算时 26 题全对。加初判后答对 19 题，加原图后答对 20 题。两者都加时只答对 11 题。仅凭一题的差距，无法排定两者的影响大小。</p></header>
<section><div class="grid"><div><h2>各组答对的题数</h2>
<nav><select id="v" aria-label="题目设置"><option value="deepseek">原题</option><option value="numeric">明确问数值变化</option><option value="reordered">选项倒序</option></select><select id="c" aria-label="图像类型"><option value="M">反转图</option><option value="C">正常图</option></select></nav>
<div id="bars"></div></div><div><h2>如何读这组对照</h2><p>各组都收到同一份读数和计算。B、D 额外看到同一条初判及其理由。C、D 额外看到当前这张图。模型每次只回答一道题。</p><p class="note">仅给数字时仍使用从图片读出的数值。这里衡量在终审时再次展示原图的影响。题干和顺序检查复用同一批样本，不能累加样本量。</p><a id="statsLink" href="deepseek/summary.csv">统计与区间</a>　<a id="edgesLink" href="deepseek/transitions.csv">改对和改错</a></div></div></section>
<section><h2>逐题对照</h2><nav><select id="pattern" aria-label="筛选表现"></select><button id="prev">上一题</button><button id="next">下一题</button><span id="pool"></span></nav><div id="choices"></div></section>
<div id="case"></div>
<footer class="note">根据返回的选项编号评分，理由仅供复核。页面可离线使用。CSV 和请求记录链接需保留相对目录。</footer></main>
<script>
const data=RECORD_DATA,images=IMAGE_DATA,questions=Q_DATA,ids=LIST_DATA
const $=k=>document.getElementById(k),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const terms=['','强下降','中等下降','轻微下降','无明显趋势','轻微增长','中等增长','强增长']
const title={direct:'初判',A:'A　数值和计算',B:'B　加初判',C:'C　加原图',D:'D　两者都加',rule:'程序分档'}
let active=ids.includes(location.hash.slice(1))?location.hash.slice(1):'6475',shown=[]
function render(refresh=false){
 let v=$('v').value;if(v==='reordered')$('c').value='M';$('c').disabled=v==='reordered'
 $('statsLink').href=v+'/summary.csv';$('edgesLink').href=v+'/transitions.csv'
 const c=$('c').value,cur=i=>data[v][c+i],valid=ids.filter(i=>cur(i)), total=valid.length
 $('bars').innerHTML=Object.keys(title).map(k=>{let n=valid.filter(i=>cur(i)[k]===cur(i).gold).length;return '<div><span class="barlabel">'+title[k]+'</span><span class="bar" style="width:'+(n/total*36)+'%"></span>'+n+' / '+total+'</div>'}).join('')
 if(refresh)$('pattern').innerHTML=['全部情况',...new Set(valid.map(i=>cur(i).pattern))].map((a,j)=>'<option value="'+(j?a:'')+'">'+a+'（'+valid.filter(i=>!j||cur(i).pattern===a).length+'）</option>').join('')
 shown=valid.filter(i=>!$('pattern').value||cur(i).pattern===$('pattern').value)
 if(!shown.includes(active))active=shown[0]
 $('choices').innerHTML=shown.map(i=>'<button data-id="'+i+'" class="'+(i===active?'hit':'')+'">'+i+'</button>').join('')
 $('prev').disabled=active===shown[0];$('next').disabled=active===shown.at(-1)
 $('pool').textContent='当前筛选中第 '+(shown.indexOf(active)+1)+' / '+shown.length+' 题'
 const r=cur(active),p=c+active
 function choice(x){return x+' · '+terms[Number(x)]}
 function row(g){
  const ok=r[g]===r.gold,path=(g==='direct'?'deepseek':v)+'/responses/'+p+'_'+g+'.json'
  return '<tr><td>'+title[g]+'</td><td class="'+(ok?'good':'bad')+'">'+(ok?'✓ ':'✕ ')+choice(r[g])+'</td><td>'+esc(r[g+'_reason'])+'</td><td><a href="'+path+'">记录</a></td></tr>'}
 $('case').innerHTML='<section><h2>第 '+active+' 题　'+esc(r.pattern)+'</h2><div class="grid"><div><small>当前图 · '+(c==='M'?'反转轴':'正常轴')+'</small><img alt="当前图" src="'+images[p]+'"></div><div><small>配对图 · 仅供事后核对，模型未看到两图对照</small><img alt="配对图" src="'+images[(c==='M'?'C':'M')+active]+'"></div></div><p class="line">标准答案 '+choice(r.gold)+'　　首末值 '+r.first+' → '+r.last+'　　上 / 下刻度 '+r.top+' / '+r.bottom+'　　变化占跨度 '+Number(r.pct).toFixed(2)+'%　　程序 '+choice(r.rule)+'</p><div class="t"><table><tr><th>输入</th><th>选择</th><th>模型原始理由</th><th>核查</th></tr>'+['direct','A','B','C','D'].map(row).join('')+'</table></div><details><summary>查看当前终审题干和分档规则</summary><pre>'+esc(questions[v])+'</pre></details></section>'
}
$('v').onchange=$('c').onchange=()=>render(true)
$('pattern').onchange=()=>render()
$('choices').onclick=e=>{if(e.target.dataset.id){active=e.target.dataset.id;render()}}
$('prev').onclick=()=>{active=shown[shown.indexOf(active)-1];render()}
$('next').onclick=()=>{active=shown[shown.indexOf(active)+1];render()}
render(true)
</script></html>"""
for k,o in [('RECORD_DATA',runs),('IMAGE_DATA',images),('Q_DATA',settings),('LIST_DATA',ids)]:
 html=html.replace(k,json.dumps(o,ensure_ascii=False).replace('<','\\u003c'))
(root/'report.html').write_text(html,'utf8')
print(counts,len(html))

