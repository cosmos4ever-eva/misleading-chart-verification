import fs from 'node:fs'
import {PNG} from 'pngjs'
const read=f=>JSON.parse(fs.readFileSync('Misviz/'+f+'.json','utf8')), g=read('dev_key')
const rows=Object.keys(g).sort().map(id=>{let [c,d,e,b]=['definitions','default','check','names'].map(k=>read('reproduction/'+k+'/'+id).predicted_misleader.toLowerCase().trim());return {id,c,d,e,b,gt:g[id].misleader}})
export const cases=rows.filter(r=>!r.gt.length&&r.c!='no misleader')
if(cases.length!==35||rows.length!==128) throw Error()
export const path=id=>'Misviz/pilot/images/'+id+'.png'
for(let j of [14,35,17]){
 const {width:w,height:h,data}=PNG.sync.read(fs.readFileSync(path(cases[j-1].id)))
 const px=(x,y)=>{let k=4*(w*Math.round(y)+Math.round(x));return data.subarray(k,k+3)}
 if(j==17){console.log(w,h);for(let y of [134,185,235,285,337,390,450]){
 let r=[0,0];for(let x=145;x<455;x++){if(x>228&&x<309)continue;if(Math.max(...px(x*w/525,y*h/610))<130)r[+(x>265)]++}console.log(y,r)}continue}
 let [cx,cy,R]=j==14?[297,199,151]:[305.5,162.6,100];let s=w/(j==14?595:610);let colors={}
 for(let k=0;k<3600;k++){let t=k*Math.PI/1800, votes={};for(let r of [.57,.61,.67,.71,.75,.81,.85,.89,.93]){let p=px((cx+R*r*Math.sin(t))*s,(cy-R*r*Math.cos(t))*s);let name=p.toString('hex');votes[name]=(votes[name]||0)+1}let name=Object.keys(votes).sort((a,b)=>votes[b]-votes[a])[0];colors[name]=(colors[name]||0)+1}
 let keys=Object.entries(colors).sort((a,b)=>b[1]-a[1]).slice(0,j==14?3:5).map(([k])=>k),counts=keys.map(()=>0)
 for(let [k,n] of Object.entries(colors)){let ds=keys.map(q=>[0,2,4].reduce((a,x)=>a+(parseInt(k.slice(x,x+2),16)-parseInt(q.slice(x,x+2),16))**2,0));counts[ds.indexOf(Math.min(...ds))]+=n}
 console.log(j,keys,counts.map(n=>(n/36).toFixed(1)))
}
console.log(cases.map((r,i)=>[i+1,r.id.slice(0,4),...[r.b,r.d,r.e].map(v=>v=='no misleader'?'N':'+')].join('')).join(' '))
console.log([3855,2793,1832,1679,1547,1382,1259,1176,994,827].reduce((a,b)=>a+b))
