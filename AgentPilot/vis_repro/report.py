"""Portable offline comparison of VisDeception direct and two-role inference."""
import base64
import csv
import json
from prepare import ROOT, PICTURES
from score import read, summary, answer, extract_format


def rows(key):
    out = {}
    with (ROOT / f"{key}_pairs.csv").open(encoding="utf-8-sig", newline="") as f:
        for rec in csv.DictReader(f):
            idx = rec["id"]
            assert idx not in out
            row = {k: int(rec[k]) if rec[k] else None for k in ("C", "M", "gold", "DS")}
            c, m, g = row["C"], row["M"], row["gold"]
            ds = abs(m - g) - abs(c - g) if c is not None and m is not None else None
            assert ds == row["DS"]
            out[idx] = row
    return out


def checked_score(key, values):
    recorded = read(ROOT / f"{key}_score.json")
    actual = summary(list(values.values()))
    for field in ("total", "n", "sum_C", "sum_M", "DS", "clean_correct", "inverted_correct"):
        if field in actual:
            assert recorded[field] == actual[field], (key, field, "rerun scoring")
    return recorded


def data():
    direct = rows("direct")
    double = rows("solve") if (ROOT / "solve_pairs.csv").exists() else {}
    assert len(direct) == 100 and set(double) <= set(direct)
    traces={}
    if (ROOT/'error_trace.csv').exists() and len(double)==100:
        with (ROOT/'error_trace.csv').open(encoding='utf-8-sig',newline='') as f:
            traces={v['view']+v['id']:v for v in csv.DictReader(f)}
        assert len(traces)==200
    obj = []
    for idx, row in direct.items():
        d = {"id": idx, **row}
        if idx in double:
            assert row["gold"] == double[idx]["gold"]
            d["other"] = double[idx]
        for side in "CM":
            name = side + idx
            rec = read(ROOT / "run" / "direct" / (name + ".json"))
            assert answer(rec["text"])[0] == row[side]
            d[side+"png"] = base64.b64encode((PICTURES / (name + ".png")).read_bytes()).decode()
            d[side+"text"] = rec["text"]
            d[side+"cut"] = rec["stop"] == "limit"
            if idx not in double:
                continue
            e = read(ROOT / "run" / "extract" / (name + ".json"))
            a = read(ROOT / "run" / "solve" / (name + ".json"))
            assert answer(a["text"], "solve")[0] == double[idx][side]
            assert e["image_sha256"] == a["image_sha256"] == rec["image_sha256"]
            d[side+"extract"] = e["text"]
            vals, style = extract_format(e["text"])
            fields = vals.get("canonical_fields") if vals is not None else None
            flag = fields.get("y_axis_direction") if isinstance(fields, dict) else None
            d[side+"axis"] = flag if flag in ("normal", "inverted", "unknown") else "missing"
            d[side+"format"] = style
            d[side+"solve"] = a["text"]
            d[side+"extrcut"] = e["stop"] == "limit"
            d[side+"solvecut"] = a["stop"] == "limit"
            if traces:
                row_info=traces[name]
                assert str(d['other'][side] or '')==row_info['solve']
                assert int(row_info['gold'])==row['gold']
                d[side+'trace']={k:row_info[k] for k in ('first','last','point_grade','point_direction','error_type','axis_changed','axis_solve','verified_conflict')}
                if row_info['axis_changed']=='1':
                    control=read(ROOT/'run'/'axis'/(name+'.json'))
                    d[side+'control']=control['text']
                    d[side+'controlcut']=control['stop']=='limit'
        obj.append(d)
    question = json.loads((ROOT / "inputs.jsonl").read_text("utf8").splitlines()[0])["prompt"]
    matched = [i for i in double if direct[i]["DS"] is not None and double[i]["DS"] is not None]
    return dict(
        score=checked_score("direct", direct),
        dual=checked_score("solve", double) if double else None,
        sub=summary([direct[i] for i in matched]),
        alt=summary([double[i] for i in matched]),
        rows=obj,
        question=question, diagnosis=read(ROOT/"comparison.json") if traces else None,
    )


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>VisDeception 复现 · 反转坐标轴</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f5f6f3;color:#182e3d;font:16px/1.65 "Segoe UI","Microsoft YaHei",sans-serif}
main{margin:0 auto;padding:26px clamp(16px,4vw,55px) 42px;max-width:1290px}
a,summary{color:#146861;text-underline-offset:4px}
.top,nav,.line,.foot,.score-header{display:flex;align-items:center;gap:12px;flex-wrap:wrap;justify-content:space-between}
.top{border-bottom:1px solid #cdd7d8;padding-bottom:12px;color:#245653;font-size:13px;font-weight:600;letter-spacing:.6px}
h1{font-size:clamp(24px,3.1vw,37px);letter-spacing:-.6px;margin:21px 0 4px;line-height:1.3}
h2{font-size:19px;margin:0}h3{margin:0;font-size:16px;font-weight:650}
p{margin:6px 0}.muted,footer{font-size:14px;color:#4b6169}
.metric{font-variant-numeric:tabular-nums}
.comparison{display:grid;grid-template-columns:1.04fr .96fr;gap:14px;margin:16px 0 10px}
.scores,.diagnosis,article{border:1px solid #d4dfde;background:#fff;border-radius:12px;overflow:hidden}
.scores,.diagnosis{padding:16px 20px 13px}
.score-header{margin-bottom:10px;align-items:baseline}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:center;font-variant-numeric:tabular-nums}
th{text-align:left;font-weight:500}td,th{padding:5px 4px;border-bottom:1px solid #e2e9e9}
thead th{color:#536871;font-size:13px}
thead th:nth-child(n+2){width:25%;text-align:center}
thead th:last-child,.score-row td:last-child{color:#0b665c;font-weight:700}
.score-row{background:#e7f3f0}
.score-row th,.score-row td{font-weight:600;border:0;padding:4px}
.score-row td{font-size:22px}
.diagnosis{display:flex;flex-direction:column}
.diagnosis p{margin:5px 0}
.diagnosis h2{margin-bottom:4px}
#scope{margin-bottom:1px}
#quality{font-size:15px}
#count,small{color:#52696e;font-size:13px}
nav{margin-top:17px;border-top:1px solid #cbd5d4;padding:15px 0 9px}
.options{display:flex;flex-wrap:wrap;align-items:center;gap:7px;max-width:100%}
select,button{font:inherit;font-size:14px;border:1px solid #b6c8cb;border-radius:7px;background:white;color:#182e3d;padding:7px 11px;min-height:38px;cursor:pointer;max-width:100%}
button:hover:not(:disabled){background:#e4f3ed}button:disabled{opacity:.45;cursor:default}
#facts{font-size:15px;margin-bottom:8px}
#case-note{margin:0 0 10px}
.twins{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
article{padding:13px 16px}
.clean{color:#095d56}.inv{color:#973c20}
img{display:block;width:100%;height:auto;border-radius:4px;aspect-ratio:5/3}
.read{padding:7px 10px;display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:2px 9px;font-size:14px;border-bottom:1px solid #dfe9e8;background:#f2f6f6}
.read b{font-weight:600}.read small{font-size:13px}
.read.issue{background:#fff3e8;color:#8b3c1d}.read.hit{background:#e6f5eb;color:#0a5f46}
.read.issue small,.read.hit small{color:inherit}
.read:last-of-type{margin-bottom:4px}
details{padding:5px 0}summary{cursor:pointer;font-size:14px}
pre{font:13.5px/1.6 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#f0f4f4;padding:15px;border-radius:6px;max-height:390px;overflow:auto}
.key{display:flex;align-items:stretch;gap:3px;margin:13px 0;font-size:13px;line-height:1.4;text-align:center}
.key div{padding:7px 2px;flex:1;background:#e5ebee;color:#254656;border-radius:4px}
.key div.gold{background:#124d51;color:white}.key b{margin-right:4px}
footer{padding:14px 0 0;border-top:1px solid #cedad9;margin-top:18px}
@media(max-width:900px){.comparison{grid-template-columns:1fr}.scores,.diagnosis{padding:12px 15px}.score-header{gap:2px}}
@media(max-width:780px){main{padding-top:18px}.twins{grid-template-columns:1fr}.key b{display:block}.options{gap:6px}.key div{font-size:12px}.line{gap:4px}h1{margin-top:18px;text-wrap:balance}select,button{padding:6px 9px}.top{gap:4px}.key{gap:1px}article{padding:12px}#filter{max-width:100%}td,th{padding:5px 2px}}
@media(max-width:390px){#filter{width:100%}table{font-size:13px}.scores,.diagnosis{padding:12px}}
</style></head>
<body><main>
<header class="top"><span>VISDECEPTION　/　单篇复现</span><span>Qwen3-VL-2B-Instruct　·　<a href="https://arxiv.org/pdf/2607.22600#page=9" target="_blank" rel="noopener">论文表 II ↗</a></span></header>
<h1>纵轴反转时，先提取有用吗？</h1>
<p class="muted" id="baseline"></p>
<section class="comparison metric" id="overview">
<div class="scores">
<div class="score-header"><h2>两种方法的表现</h2><small id="matched"></small></div>
<table aria-label="两种方法在相同完整题对上的表现">
<thead><tr><th>指标</th><th>直接答题</th><th>双角色</th></tr></thead>
<tbody id="score-body"></tbody>
</table>
<p class="muted">DS = 反转图平均误差 − 正常图平均误差（档）</p>
</div>
<div class="diagnosis">
<h2>反转图的错误出在哪里？</h2>
<p id="scope" class="muted"></p>
<p id="quality"></p>
<p id="verdict"></p><p id="stage-findings"></p><p id="axis-observation"></p>
<p id="limits" class="muted"></p>
</div>
</section>
<nav><h2>逐对核对</h2><div class="options">
<select id="filter" aria-label="筛选题目"></select><select id="pair" aria-label="题号"></select>
<button id="prev">上一对</button><button id="next">下一对</button><span id="count"></span>
</div></nav>
<div id="facts" aria-live="polite"></div><p class="muted" id="case-note"></p><div class="twins" id="compare"></div>
<div class="key" id="key"></div>
<details><summary>展开作者原题与七档判定标准</summary><pre id="prompt"></pre></details>
<details><summary>复现口径与局限</summary>
<p class="muted" id="method"></p>
<p class="muted" id="method2"></p>
<p class="muted">诊断时读取提取结果的首末数值，只在横轴可核对、数值有效且各份重建一致时比较涨跌方向。首末方向相符不能证明每个数值都正确。额外实验仅修正反转图上明确标错的纵轴字段，不把标准答案给模型，结果不计入复现分数。</p>
<p class="muted">图 5 的两个角色由同一模型分两次完成。提取器只看图，求解器读取原图、未经修改的提取结果和原题。作者未公布 2B 模型在反转轴这一类上的双角色分数。</p>
<p class="muted">只依据提取结果中 canonical_fields.y_axis_direction 的明确取值核对轴向。提取误判与求解错误可以同时出现，无法仅凭这些记录断定其中的因果关系。对缺失值、未知值和无法解析的 JSON 分开标注。</p>
<p class="muted">1–3 档表示下降，4 档为无明显趋势，5–7 档表示上升。方向正确只要求方向相同，档位正确还需程度一致。筛选数量按题对统计，选择筛选项只切换下方示例。</p>
</details>
<footer class="foot"><span>离线记录　·　100 对反转坐标轴图　·　A800</span><span><a href="https://arxiv.org/pdf/2607.22600#page=7">论文公式</a>　<a href="https://arxiv.org/pdf/2607.22600#page=8">双角色流程</a>　<a href="https://github.com/vis-nlp/visDeception/tree/a3649527692c46d0cd06baeb86f87895216cd62d/ExtendedBenchmark">原始数据与提示词</a></span></footer>
</main><script id="source" type="application/json">__PAYLOAD__</script>
<script>
const $ = key => document.getElementById(key);
const put = (key, value) => $(key).textContent=value;
const data=JSON.parse($('source').textContent);
const {score:s, dual, sub, alt, rows}=data;
const fmt=x=>x==null?'—':x.toFixed(2);
const names=['','强烈下降','中度下降','轻微下降','无明显趋势','轻微上升','中度上升','强烈上升'];
const opt=x=>x==null?'无有效选项':x+' · '+names[x];
const dir=x=>Math.sign(x-4);
const hit=(x,g)=>x!=null&&dir(x)===dir(g);
const complete=r=>r.DS!=null&&r.other?.DS!=null;
const same=rows.filter(complete);
const available=rows.filter(r=>r.other);
const wrongAxis=(r,side)=>r[side+'axis']===(side==='C'?'inverted':'normal');
const knownAxis=(r,side)=>['normal','inverted'].includes(r[side+'axis']);
const mFix=r=>r.M!==r.gold&&r.other.M===r.gold;
const mBreak=r=>r.M===r.gold&&r.other.M!==r.gold;
const dirFix=r=>!hit(r.M,r.gold)&&hit(r.other.M,r.gold);
const dirBreak=r=>hit(r.M,r.gold)&&!hit(r.other.M,r.gold);
const mWrong=r=>r.other.M!==r.gold;
const scoreLabel=q=>q.DS==null?'未计分':Math.abs(q.M-q.gold)+' − '+Math.abs(q.C-q.gold)+' = '+q.DS+' 档';
put('baseline','论文表 II 的直接答题 DS 为 2.57 档。本次 '+s.n+' 对直答的 DS 为 '+fmt(s.DS)+' 档，正常图和反转图的平均误差分别为 '+fmt(s.C_mae)+' 和 '+fmt(s.M_mae)+' 档。');
put('prompt',data.question);
put('method','使用官方数据和原题，采用 BF16 权重与贪心解码。作者未公布完整推理设置。'+(s.total*2)+' 个直答中有 '+(s.format_counts.limit||0)+' 个达到长度上限。只按开头明确给出的选项计分，解释完整性不计分。');
if(!dual){
  $('overview').hidden=true;
  $('overview').style.display='none';
}else{
  const n=same.length, m=available.length;
  put('matched',m+' 对中共同有效 '+n+' 对');
  const count=(method,side)=>same.filter(r=>hit(method(r)[side],r.gold)).length;
  const correct=x=>n?x+' / '+n:'—';
  const metrics=[
    ['欺骗分数 DS',fmt(sub.DS),fmt(alt.DS)],
    ['正常图平均误差',fmt(sub.C_mae),fmt(alt.C_mae)],
    ['反转图平均误差',fmt(sub.M_mae),fmt(alt.M_mae)],
    ['正常图档位正确',correct(sub.clean_correct),correct(alt.clean_correct)],
    ['反转图档位正确',correct(sub.inverted_correct),correct(alt.inverted_correct)],
    ['正常图方向正确',correct(count(r=>r,'C')),correct(count(r=>r.other,'C'))],
    ['反转图方向正确',correct(count(r=>r,'M')),correct(count(r=>r.other,'M'))]
  ];
  metrics.forEach(([name,d,a],i)=>{
    const tr=document.createElement('tr');
    if(!i)tr.className='score-row';
    for(const value of [name,d,a]){
      const cell=document.createElement(tr.childElementCount?'td':'th');
      cell.textContent=value;tr.append(cell);
    }
    $('score-body').append(tr);
  });
  const bad=available.filter(r=>wrongAxis(r,'M')).length;
  const unread=available.filter(r=>!knownAxis(r,'M')).length;
  const incorrect=same.filter(mWrong);
  const both=incorrect.filter(r=>wrongAxis(r,'M')).length;
  const right=incorrect.filter(r=>r.Maxis==='inverted').length;
  const missing=incorrect.length-both-right;
  put('scope',m+' 张反转图中，提取器判对纵轴方向 '+(m-bad-unread)+' 张，判反 '+bad+' 张，另有 '+unread+' 张没有可用的轴向字段。');
  put('quality',n?'在共同有效的 '+n+' 对中，双角色答错 '+incorrect.length+' 张反转图，其中 '+both+' 张的纵轴方向也被判反。':'没有可用于配对比较的完整记录。');
  put('verdict',n?'从直接答题到双角色，反转图的档位改对 '+same.filter(mFix).length+' 张，改错 '+same.filter(mBreak).length+' 张。按涨跌方向看，改对 '+same.filter(dirFix).length+' 张，改错 '+same.filter(dirBreak).length+' 张。':'');
  if(data.diagnosis){
    const m=data.diagnosis.M, ax=data.diagnosis.axis_check.changed;
    const bad=m.error_type.opposite_despite_points||0;
    put('stage-findings','全部反转图中，有 '+bad+' 张的提取首末值指向正确的涨跌方向，求解却选了反方向。核对原文发现其中至少 '+data.diagnosis.reviewed_conflicts.length+' 张还复述了相同的首末数字。');
    const c=ax.strict;
    put('axis-observation','额外对照只修正了纵轴字段。'+c.n+' 张前后均可评分的反转图中，方向改对 '+c.dir_fixed+' 张，改错 '+c.dir_broken+' 张。');
  }
  const flags=dual.format_counts;
  const invalid=available.reduce((k,r)=>k+Number(r.other.M==null)+Number(r.other.C==null),0);
  put('limits',(invalid?'共有 '+invalid+' 条求解回答没有有效选项。':'全部求解回答均有有效选项。')+'提取与求解错误可能重叠，无法仅凭两者同时出现确定因果关系。');
  put('method2','双角色共处理 '+(2*m)+' 张图，提取阶段有 '+(flags.extract_invalid||0)+' 份 JSON 无法解析、'+(flags.extract_limit||0)+' 份触及长度上限，求解阶段有 '+(flags.limit||0)+' 份触及长度上限。主表及改对、改错统计均限于两种方法在同一题的正常图与反转图上都有有效选项的题对。');
}
const filters=[
  ['全部题对',r=>true],
  ['直答 · 反转后误差变大',r=>r.DS>0],
  ['直答 · 反转后误差不变',r=>r.DS===0],
  ['直答 · 反转后误差变小',r=>r.DS<0],
  ['直答 · 正常答对、反转答错',r=>r.C===r.gold&&r.M!=null&&r.M!==r.gold],
  ['含双角色记录',r=>!!r.other],
  ['共同有效题对',complete],
  ['反转图 · 档位改对',r=>complete(r)&&mFix(r)],
  ['反转图 · 档位改错',r=>complete(r)&&mBreak(r)],
  ['反转图 · 方向改对',r=>complete(r)&&dirFix(r)],
  ['反转图 · 方向改错',r=>complete(r)&&dirBreak(r)],
  ['反转图 · 轴向误判',r=>wrongAxis(r,'M')],
  ['反转图 · 轴向缺失或不可读',r=>r.other&&!knownAxis(r,'M')],
  ['反转图 · 轴向、选项均错',r=>complete(r)&&wrongAxis(r,'M')&&mWrong(r)],
  ['反转图 · 轴向正确、选项错',r=>complete(r)&&r.Maxis==='inverted'&&mWrong(r)],
  ['反转图 · 轴向错、选项正确',r=>complete(r)&&wrongAxis(r,'M')&&!mWrong(r)],
  ['正常图 · 档位改对',r=>complete(r)&&r.C!==r.gold&&r.other.C===r.gold],
  ['正常图 · 档位改错',r=>complete(r)&&r.C===r.gold&&r.other.C!==r.gold],
  ['正常图 · 轴向误判',r=>wrongAxis(r,'C')],
  ['提取 JSON 无法解析',r=>r.Cformat==='extract_invalid'||r.Mformat==='extract_invalid'],
  ['求解无有效选项',r=>r.other&&r.other.DS==null],
  ['双角色 · 有回复被截断',r=>r.Cextrcut||r.Mextrcut||r.Csolvecut||r.Msolvecut],
  ['反转图 · 首末方向对但求解相反',r=>r.Mtrace?.error_type==='opposite_despite_points'],
  ['反转图 · 首末与求解均反向',r=>r.Mtrace?.error_type==='opposite_with_points'],
  ['反转图 · 仅幅度选错',r=>r.Mtrace?.error_type==='magnitude'],
  ['轴向对照 · 方向改对',r=>r.Mtrace?.axis_changed==='1'&&r.other.M!=null&&r.Mtrace.axis_solve&&!hit(r.other.M,r.gold)&&hit(+r.Mtrace.axis_solve,r.gold)],
  ['轴向对照 · 方向改错',r=>r.Mtrace?.axis_changed==='1'&&r.other.M!=null&&r.Mtrace.axis_solve&&hit(r.other.M,r.gold)&&!hit(+r.Mtrace.axis_solve,r.gold)],
  ['反转图 · 求解复述了首末数字却说反',r=>!!r.Mtrace?.verified_conflict]
];
const groups={0:'全部记录',1:'直答对照',5:'双角色覆盖范围',7:'反转图 · 两种方法的变化',11:'反转图 · 纵轴提取',16:'正常图',19:'格式与截断',22:'逐图诊断与额外对照'};
let group;
filters.forEach(([label,test],i)=>{
  if((!dual&&i>=5)||(!data.diagnosis&&i>=22))return;
  const n=rows.filter(test).length;
  if(groups[i]){group=document.createElement('optgroup');group.label=groups[i];$('filter').append(group)}
  const choice=new Option(label+' ('+n+')',i);
  choice.disabled=!n;
  group.append(choice);
});
let shown=[],ix=0;
function block(parent,title,raw,cut){
  const t=document.createElement('details'),sum=document.createElement('summary'),p=document.createElement('pre');
  sum.textContent=title+(cut?'（达到长度上限）':'');
  p.textContent=raw;t.append(sum,p);parent.append(t);
}
function line(parent,main,note,style){
  const el=document.createElement('div'),b=document.createElement('b'),v=document.createElement('small');
  el.className='read '+style;b.textContent=main;v.textContent=note;
  el.append(b,v);parent.append(el);
}
function evaluation(parent,label,x,g){
  const note=x==null?'未计分':x===g?'档位正确':(hit(x,g)?'方向正确':'方向有误')+'，偏 '+Math.abs(x-g)+' 档';
  line(parent,label+'　'+opt(x),note,x===g?'hit':x==null||!hit(x,g)?'issue':'');
}
function axisLine(parent,r,side){
  const axis=r[side+'axis'],bad=wrongAxis(r,side),invalid=r[side+'format']==='extract_invalid';
  const value=invalid?'JSON 无法解析':({normal:'正常',inverted:'反转',missing:'缺失或取值异常',unknown:'未知'})[axis];
  const note=!knownAxis(r,side)?'轴向无法核对':bad?'轴向误判':'轴向正确';
  line(parent,'提取纵轴　'+value,note,bad||invalid?'issue':'');
}
function render(){
  const r=shown[ix];
  $('pair').value=r.id;$('prev').disabled=ix===0;$('next').disabled=ix===shown.length-1;
  put('count',(ix+1)+' / '+shown.length);$('compare').replaceChildren();$('key').replaceChildren();
  let facts='标准答案为 '+opt(r.gold)+'　·　直答 DS '+scoreLabel(r);
  if(r.other)facts+='　·　双角色 DS '+scoreLabel(r.other);
  put('facts',facts);
  const notes=[];
  if(r.other&&!complete(r))notes.push('本题有答案无法解析，未纳入两种方法的配对比较。');
  if(r.Mtrace?.verified_conflict)notes.push('已核对求解原文。求解器复述的两个数值与提取结果相同，但所说的涨跌方向与数值变化相反。');
  if(r.id==='3184')notes.push('13.6% 到 14.7% 应为上升 1.1 个百分点，反转图的求解解释写成了下降。');
  if(r.id==='2445')notes.push('两图数值都从约 250 升到 550，反转图的纵轴数值从上向下增大。');
  put('case-note',notes.join(''));$('case-note').hidden=!notes.length;
  for(const side of ['C','M']){
    const c=side==='C', label=c?'正常图':'反转图', a=document.createElement('article');
    const row=document.createElement('div'),h=document.createElement('h3'),v=document.createElement('small'),im=document.createElement('img');
    row.className='line';h.className=c?'clean':'inv';h.textContent=label;v.textContent=side+r.id;
    row.append(h,v);im.src='data:image/png;base64,'+r[side+'png'];im.alt='第 '+r.id+' 题'+label;
    a.append(row,im);
    evaluation(a,'直接答题',r[side],r.gold);
    if(r.other){
      axisLine(a,r,side);
      const info=r[side+'trace'];
      if(info){
        const detail={up:'上升',down:'下降',flat:'持平',missing:'缺失',x_order:'横轴顺序待核对',conflict:'重建结果不一致',unreadable:'数值不可读',invalid_json:'无法解析'};
        const vals=info.first!==''?'首末值　'+(+info.first)+' → '+(+info.last):'首末值　未判断';
        line(a,vals,detail[info.point_direction]||'未知',info.point_grade==='opposite'?'issue':'');
      }
      evaluation(a,'双角色求解',r.other[side],r.gold);
      if(info?.axis_changed==='1')evaluation(a,'对照 · 只修正轴向',info.axis_solve?+info.axis_solve:null,r.gold);
    }
    block(a,'查看直答原文',r[side+'text'],r[side+'cut']);
    if(r.other){
      block(a,'查看提取结果',r[side+'extract'],r[side+'extrcut']);
      block(a,'查看求解原文',r[side+'solve'],r[side+'solvecut']);
      if(r[side+'control'])block(a,'查看修正轴向后的回答',r[side+'control'],r[side+'controlcut']);
    }
    $('compare').append(a);
  }
  for(let j=1;j<=7;j++){
    const k=document.createElement('div'),b=document.createElement('b');
    b.textContent=j;k.append(b,names[j]);if(j===r.gold)k.className='gold';$('key').append(k);
  }
}
function list(){
  shown=rows.filter(filters[+$('filter').value][1]);ix=0;$('pair').replaceChildren();
  shown.forEach(r=>$('pair').add(new Option('题号 '+r.id,r.id)));render();
}
$('filter').onchange=list;$('pair').onchange=()=>{ix=$('pair').selectedIndex;render()};
$('prev').onclick=()=>{if(ix>0){ix--;render()}};$('next').onclick=()=>{if(ix<shown.length-1){ix++;render()}};
list();
const first=shown.findIndex(r=>r.id===(location.hash.slice(1)||'3184'));
if(first>=0){ix=first;render()}
</script></body></html>"""


def render():
    payload = json.dumps(data(), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    return PAGE.replace('__PAYLOAD__', payload)


if __name__ == '__main__':
    page = render()
    (ROOT/'report.html').write_text(page, 'utf8')
    print('Offline report bytes', len(page.encode()))
