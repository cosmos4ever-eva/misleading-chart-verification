"""Make a portable, offline report from the scored trend-summary experiment."""
import base64
import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ARMS = ("control", "null", "calc")


def load_rows(root):
    with (root / "trend_results.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    pairs = {}
    for r in rows:
        key = r["image"]
        assert re.fullmatch(r"[CM][0-9]+", key) and r["view"] == key[0]
        bundle = pairs.setdefault(key[1:], {})
        assert key[0] not in bundle
        bundle[key[0]] = r["gold"]
        assert r["gold"] in set("1234567")
        r["raw"] = {}
        for arm in ARMS:
            assert r[arm] in ("", *"1234567")
            raw = root / "run" / ("trend_" + arm) / (key + ".json")
            r["raw"][arm] = json.loads(raw.read_text("utf8"))["text"]
        for name in ("changed_null", "changed_calc"):
            r[name] = r[name].strip().lower() in ("1", "true")
        png = (root.parent / "inv100" / (key + ".png")).read_bytes()
        r["png"] = base64.b64encode(png).decode("ascii")
    assert len(pairs) == 100 and all(set(b) == {"C", "M"} and b["C"] == b["M"] for b in pairs.values())
    return sorted(rows, key=lambda r: (int(r["image"][1:]), r["view"] == "C"))


def build(root=ROOT):
    content = json.dumps(load_rows(root), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    out = root / "trend_report.html"
    out.write_text(PAGE.replace("__ROWS__", content), encoding="utf8")
    print(out.name, out.stat().st_size, "bytes")


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>趋势摘要如何影响图表判断？ · VisDeception</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#152841;font:15px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1240px;margin:auto;padding:28px 32px 55px}
header,.line,nav,.filters{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
header,.line{justify-content:space-between}header{margin-bottom:15px}a{color:#14588a;text-underline-offset:3px}
.eyebrow{font-size:12px;letter-spacing:1.3px;color:#107769;font-weight:bold}
h1,h2,p{margin:0}h1{font-size:clamp(23px,3.1vw,34px);letter-spacing:-.4px;margin:5px 0}
h2{font-size:19px}.note,small{color:#51647a;font-size:13px}.note{margin:10px 0}
section,article{background:white;border:1px solid #dce3ea;border-radius:14px;padding:18px 20px}
button,select,input{font:inherit;font-size:14px;border:1px solid #ccd7e1;background:white;border-radius:8px;padding:7px 11px;color:inherit;max-width:100%;min-height:36px}
button,select{cursor:pointer}button:hover,select:hover{background:#eff5fb}button:disabled{opacity:.45;cursor:auto}
button[aria-pressed=true]{background:#133755;color:white;border-color:#133755}
.scroll{overflow:auto;margin-top:12px}table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}
th,td{padding:9px 13px;text-align:right}th:first-child,td:first-child{text-align:left}
th{font-size:13px;color:#4a6075;background:#f1f5fa}td{border-bottom:1px solid #e8edf2}
td:nth-child(2),td:nth-child(3){font-weight:bold;font-size:20px;color:#154879}
.ok{color:#007663}.bad{color:#ba432e}.focus{background:#f3f9ff}
.filters{margin:20px 0 12px}input{width:145px}
.study{display:grid;grid-template-columns: minmax(0,1.2fr) minmax(0,1fr);gap:14px}
.study article{align-self:start}.image{width:100%;height:auto;display:block;margin:12px auto 7px}
.arms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:14px}
.tag{font-weight:bold;font-size:16px}p,pre{overflow-wrap:anywhere}pre{font:14px/1.6 system-ui,sans-serif;white-space:pre-wrap}
.reply{border-top:1px solid #e1e6ed;margin-top:13px;padding-top:8px}
.caption{font-size:13px;font-weight:600;color:#51647a;margin:14px 0 5px}
.text{font-size:14px;line-height:1.65}.switch{margin:5px 0}
[hidden]{display:none!important}#none{margin-top:20px}
@media(max-width:800px){main{padding:15px 10px}section,article{padding:13px}.study,.arms{grid-template-columns:1fr}th,td{padding:7px 9px}
th:first-child,td:first-child{position:sticky;left:0;background:white}th:first-child{background:#f1f5fa}input{width:115px}}
</style></head>
<body><main>
<header><div><div class="eyebrow">VISDECEPTION　 /　INVERTED AXIS</div>
<h1>趋势摘要如何影响图表判断？</h1>
<p class="note">Qwen3-VL-2B-Instruct　·　A800　·　100 对正常图与反转图</p></div>
<nav><a href="trend_results.csv">逐图数据</a><a href="README.md">复现文档</a></nav></header>
<section><div class="line"><h2>三组表现</h2><nav><button id="exact" aria-pressed="true">七档准确率</button><button id="dir" aria-pressed="false">方向准确率</button></nav></div>
<div class="scroll"><table><thead><tr><th>摘要处理</th><th>反转图</th><th>两图均对</th><th>正常图</th><th>反转图改对 / 改错</th><th>正常图改对 / 改错</th></tr></thead><tbody id="totals"></tbody></table></div>
<p class="note" id="scope"></p><small id="method"></small></section>
<div class="filters"><h2>检查单张图</h2>
<select id="view" aria-label="图片版本"><option value="M">反转图</option><option value="C">正常图</option><option value="">两种版本</option></select>
<select id="arm" aria-label="比较对象"><option value="calc">程序摘要 vs 原始</option><option value="null">置空摘要 vs 原始</option></select>
<select id="effect" aria-label="结果变化"><option value="">全部结果</option><option value="fix">改对</option><option value="break">改错</option><option value="new">选项变化</option><option value="wrong">两次均错</option><option value="missing">有未解析输出</option><option value="held">输入未变</option></select>
<input id="find" type="search" placeholder="题号，如 3184" aria-label="搜索题号">
<button id="reset">重置</button></div>
<div id="none" hidden>没有符合条件的图片。请切换筛选条件。</div>
<div id="detail"><div class="study"><article><div class="line"><h2 id="name"></h2>
<nav><button id="prev">上一张</button><span id="pos" aria-live="polite"></span><button id="next">下一张</button></nav></div>
<img id="png" class="image" alt="所选图表"><div class="line"><strong id="gold"></strong><button id="pair">查看配对图</button></div></article>
<article><div class="line"><h2>传给求解器的证据</h2><a id="extract">提取原文</a></div>
<div class="caption">提取的首末数值</div><p class="tag" id="ends"></p>
<div class="caption">原始趋势摘要</div><p class="text" id="source"></p>
<div class="caption">置空摘要组</div><p class="text" id="empty"></p>
<div class="caption">程序摘要组</div><p class="text" id="formula"></p>
<p class="note">程序只使用提取器的估读值。首末之差能表示净变化，不能独立确定变化幅度所在的档位。</p></article></div>
<div class="arms" id="answers"></div></div>
<p class="note">图片和三组回答已嵌入本页。查看 JSON、CSV 和复现文档需保留本地项目目录。</p>
</main>
<script type="application/json" id="rows">__ROWS__</script>
<script>
"use strict";
const $=id=>document.getElementById(id), rows=JSON.parse($("rows").textContent);
const all=new Map(rows.map(r=>[r.image,r])), arms=["control","null","calc"];
const labels={control:"原始摘要",null:"置空摘要",calc:"程序摘要"};
const options=["未解析","强烈下降","中度下降","轻微下降","无明显趋势","轻微上升","中度上升","强烈上升"];
const fmt=s=>s?s+" · "+options[Number(s)]:options[0];
let direction=false, filtered=[], at=0;
const correct=(r,a)=>!!r[a]&&(direction?Math.sign(r[a]-4)===Math.sign(r.gold-4):r[a]===r.gold);
const diff=(r,a)=>Number(correct(r,a))-Number(correct(r,"control"));
const add=(parent,tag,text,cls="")=>{const el=document.createElement(tag);el.textContent=text;el.className=cls;parent.append(el);return el};
function scoreboard(){
 $("exact").setAttribute("aria-pressed",String(!direction));$("dir").setAttribute("aria-pressed",String(direction));
 $("scope").textContent=(direction?"方向只看升、降或无明显趋势。":"七档要求方向和幅度均匹配。")+"三项准确率分母均为 100，未解析计错。改对和改错均为相对原始摘要的张数。筛选只影响下方逐图检查。";
 $("method").textContent="固定原图、问题和提取记录，仅编辑 trend_summary。"+rows.filter(r=>r.changed_null).length+" 张可置空，"+rows.filter(r=>r.changed_calc).length+" 张可生成算式，其余沿用原文。";
 $("totals").replaceChildren();
 const m=rows.filter(r=>r.view==="M"),c=rows.filter(r=>r.view==="C");
 for(const a of arms){
  const tr=add($("totals"),"tr","");add(tr,"td",labels[a]);
  for(const n of [m.filter(r=>correct(r,a)).length,m.filter(r=>correct(r,a)&&correct(all.get("C"+r.image.slice(1)),a)).length,c.filter(r=>correct(r,a)).length])add(tr,"td",n+"%");
  for(const list of [m,c]){
   const td=add(tr,"td","");if(a==="control"){td.textContent="—";continue}
   add(td,"span",list.filter(r=>diff(r,a)===1).length,"ok");td.append(" / ");add(td,"span",list.filter(r=>diff(r,a)===-1).length,"bad")
  }
 }
}
function filter(preferred){
 const a=$("arm").value,mode=$("effect").value,view=$("view").value,q=$("find").value.trim().toUpperCase();
 filtered=rows.filter(r=>{
  if((view&&r.view!==view)||!r.image.includes(q))return false;
  switch(mode){case "fix":return diff(r,a)>0;case "break":return diff(r,a)<0;
   case "new":return !!r.control&&!!r[a]&&r[a]!==r.control;
   case "wrong":return !correct(r,a)&&!correct(r,"control");
   case "missing":return !r[a]||!r.control;case "held":return !r["changed_"+a];default:return true}
 });
 at=Math.max(0,filtered.findIndex(r=>r.image===preferred));show();
}
function show(){
 const r=filtered[at];$("none").hidden=!!r;$("detail").hidden=!r;if(!r)return;
 $("name").textContent=r.image+(r.view==="M"?"　反转图":"　正常图");
 $("pos").textContent=(at+1)+" / "+filtered.length;$("prev").disabled=at===0;$("next").disabled=at+1===filtered.length;
 $("png").src="data:image/png;base64,"+r.png;$("gold").textContent="标准答案　"+fmt(r.gold);
 $("extract").href="run/extract/"+r.image+".json";
 $("ends").textContent=(r.first||"未知")+" → "+(r.last||"未知");
 $("source").textContent=r.summary||"未取得可展示的摘要，请查看提取原文。";
 $("empty").textContent=r.changed_null?"置空 "+r.fields+" 处摘要，字段值为 null。":"保持原文。";
 $("formula").textContent=r.changed_calc?r.formula:"未生成算式，保持原文。";
 $("answers").replaceChildren();
 for(const a of arms){
  const card=add($("answers"),"article","",a===$("arm").value?"focus":"");
  const line=add(card,"div","","line");add(line,"h2",labels[a]);add(line,"a","原始记录").href="run/trend_"+a+"/"+r.image+".json";
  add(card,"p",fmt(r[a]),"tag "+(correct(r,a)?"ok":"bad"));
  const d=diff(r,a);add(card,"small",(direction?"方向":"七档")+(correct(r,a)?"正确":"错误")+(a==="control"?"":d>0?" · 改对":d<0?" · 改错":r[a]===r.control?" · 选项不变":" · 得分不变"));
  add(card,"pre",r.raw[a],"reply")
 }
}
function reset(){
 $("view").value="M";$("arm").value="calc";$("effect").value="";$("find").value="";filter("M3184");
}
for(const key of ["view","arm","effect","find"])$(key).oninput=()=>filter();
for(const key of ["exact","dir"])$(key).onclick=()=>{direction=key==="dir";scoreboard();filter(filtered[at]?.image)};
$("reset").onclick=reset;$("prev").onclick=()=>{at--;show()};$("next").onclick=()=>{at++;show()};
$("pair").onclick=()=>{const r=filtered[at];$("view").value=r.view==="C"?"M":"C";$("effect").value="";$("find").value="";filter($("view").value+r.image.slice(1))};
scoreboard();reset();
</script></body></html>"""


if __name__ == "__main__":
    build()
