import fs from 'node:fs'
import {cases,path} from './data.mjs'
let src=fs.readFileSync('.auditC/build.mjs','utf8')
const {detail,conv,out}=Function('cases','fs','assert',src.slice(src.indexOf('const out'),src.indexOf('const levels'))+';return {detail,conv,out}')(cases,fs,(await import('node:assert/strict')).default)
let n=cases.filter(r=>[r.b,r.d,r.e].every(s=>s!='no misleader')).length
let opt=i=>[...new Set(detail.map(x=>x[i]))].map(s=>'<option>'+s+'</option>').join('')
let doc=`<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Misviz · C 组误报复核</title>
<style>body{margin:auto;max-width:1160px;background:#f0f5f4;color:#193847;font:16px/1.65 system-ui;padding:2vw}nav{position:sticky;top:0;background:#153947;color:white;padding:12px;border-radius:10px}select,input,button{font:inherit;padding:4px 8px;border:none;border-radius:5px;margin:2px;max-width:90%}article{background:white;border-radius:14px;margin:20px 0;padding:24px;display:grid;grid-template-columns:1fr 1fr;gap:24px}article[hidden]{display:none}img{width:100%;max-height:68vh;object-fit:contain;cursor:zoom-in;align-self:center}h2{margin:0;font-size:21px}b,summary{color:#06736c}p{margin:8px 0 14px}small{color:#58717a}dialog{max-width:94vw;max-height:90vh;border:none}dialog img{width:auto;max-height:none;cursor:zoom-out}dialog::backdrop{background:#162d3bdd}summary,button{cursor:pointer}@media(max-width:760px){article{display:block;padding:14px}nav{position:static}}</style>
<small>MISVIZ　/　开发集　·　DEEPSEEK FLASH</small><h1>C 组误报逐图复核</h1>
<p>45 张官方未标注风险的图中，C 组对 35 张报出了风险。其中 ${n} 张在 B、D、E 组也都被报出风险，标签可能不同。点击图片放大，再次点击关闭。</p>
<p>按图内证据分为优先自动核验 22 张、条件核验 9 张、人工复核 4 张。每图只计一个主要归因。C 组只返回标签，归因是复核推测，尚未实测纠错率。</p>
<nav><select id=l><option value="">所有处理建议</option>${opt(3)}</select> <select id=t><option value="">所有归因</option>${opt(4)}</select> <input id=q placeholder="搜索主题、标签或 ID"> <button id=clearBtn>重置</button>　<span id=total>35 张</span></nav>
${detail.map(([i,name,c,level,type,obs,cause,action,id])=>{let r=cases[i-1];return `<article data-l="${level}" data-t="${type}"><img loading=lazy alt="${name}" src="data:image/png;base64,${fs.readFileSync(path(id)).toString('base64')}"><div><small>${id}　·　${type}</small><h2>${String(i).padStart(2,'0')}　${name}</h2><p>C 组误报　${c}</p><b>原图证据</b><p>${obs}</p><b>可能的误判原因</b><p>${cause}</p><b>${level}　·　建议操作</b><p>${action}</p><details><summary>对比其他提示词</summary>B 仅名称　${conv(r.b)}<br>D 官方默认　${conv(r.d)}<br>E 加证据核查　${conv(r.e)}</details></div></article>`}).join('')}
<dialog id=zoom><img alt="原图"></dialog><script>
let rows=[...document.querySelectorAll('article')];function filterRows(){for(let a of rows)a.hidden=!!((l.value&&a.dataset.l!==l.value)||(t.value&&a.dataset.t!==t.value)||!a.textContent.toLowerCase().includes(q.value.trim().toLowerCase()));total.textContent=rows.filter(a=>!a.hidden).length+' 张'}
l.onchange=t.onchange=q.oninput=filterRows;clearBtn.onclick=()=>{l.value=t.value=q.value='';filterRows()};for(let a of rows)a.firstChild.onclick=()=>{zoom.firstChild.src=a.firstChild.src;zoom.showModal()};zoom.onclick=()=>zoom.close()</script></html>`
fs.writeFileSync(out+'/逐图复核.html',doc)
console.log(n,doc.length,detail.filter(d=>d[2].includes('折线图')||d[2].includes('排序')).length,detail.map(d=>d[2]).join('、').split('、').length)
