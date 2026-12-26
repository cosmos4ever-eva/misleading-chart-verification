import {cases,path} from './data.mjs'
import fs from 'node:fs'
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool'
import assert from 'node:assert/strict'
const out='outputs/misviz-c-01a20c90'
fs.mkdirSync(out,{recursive:true})
const cn={'inappropriate item order':'排序不当','inappropriate use of line chart':'折线图使用不当','misrepresentation':'比例失真','discretized continuous variable':'连续变量离散化','inappropriate use of pie chart':'饼图使用不当','dual axis':'双轴','inverted axis':'坐标轴反转','truncated axis':'坐标轴截断','inappropriate axis range':'轴范围不当','no misleader':'无风险'}
const conv=s=>s.split(',').map(x=>cn[x.trim()]||x.trim()).join('、')
const detail=fs.readFileSync('.auditC/cases.txt','utf8').trim().split(/\r?\n/).map((l,i)=>{
let [pre,name,level,type,obs,cause,action]=l.split('|'),r=cases[i];assert.equal(r.id.slice(0,4),pre);assert(action)
return [i+1,name,conv(r.c),level,type,obs,cause,action,r.id]})
assert.equal(detail.length,35)
const levels=['优先自动核验','条件核验','人工复核']
const w=Workbook.create({defaultFont:'Helvetica Neue'}),[s,t,u]=['核验建议','逐图归因','原始预测'].map(n=>w.worksheets.add(n))
const range=(s,a)=>s.getRange(a),set=(s,a,v)=>range(s,a).values=[[v]],f=(s,a,v)=>range(s,a).formulas=[[v]]
const base=(s,adr,widths)=>{s.showGridLines=false;let r=range(s,adr);r.format.font={name:'Helvetica Neue',size:10,color:'#163447'};r.format.verticalAlignment='center';r.format.rowHeight=24;widths.forEach((v,j)=>s.getCell(0,j).format.columnWidthPx=v)}
function head(s,adr){let r=range(s,adr);r.format.fill='#12394C';r.format.font={name:'Helvetica Neue',size:10,bold:true,color:'#FFFFFF'};r.format.horizontalAlignment='center';r.format.rowHeight=27}
function tbl(s,m,widths,adr,n,h){base(s,adr,widths);let r=range(s,adr);r.values=m;r.format.wrapText=true;r.format.rowHeight=h;let table=s.tables.add(adr,true,n);table.style='TableStyleLight1';table.showFilterButton=true;table.showBandedRows=false;for(let i=1;i<m.length;i+=2)s.getRangeByIndexes(i,0,1,widths.length).format.fill='#EDF5F6';head(s,'A1:'+adr.split(':')[1][0]+'1');s.freezePanes.freezeRows(1);s.freezePanes.freezeColumns(2)}
tbl(t,[['编号','图表主题','C 组误报','处理建议','主要归因','原图可见证据及抽测','可能的误判原因','Agent 核验方法与撤销条件','样本 ID'],...detail],[70,152,140,138,119,280,245,310,149],'A1:I36','AuditC',84)
tbl(u,[['编号','样本 ID','官方风险标签','C 组原始输出','B 组仅名称','D 组官方默认','E 组加证据核查'],...cases.map((r,i)=>[i+1,r.id,'[]',r.c,r.b,r.d,r.e])],[70,149,145,275,255,260,265],'A1:G36','Predictions',76)
base(s,'A1:E27',[18,190,95,100,630]);range(s,'A1').format.columnWidth=2
set(s,'B2','Misviz C 组误报归因与核验建议');range(s,'B2').format.font={name:'Helvetica Neue',size:14,bold:true,color:'#153D51'};range(s,'B2:E2').format.borders={bottom:{color:'#6FB4B2',style:'thin'}};set(s,'B3',s.name)
for(let i of [5,11,21]){set(s,'A'+i,'x');range(s,'A'+i).format.font.color='#B8CCCE'}
range(s,'B5:E5').values=[['处理建议','图数','占比','当前证据能支持什么']];head(s,'B5:E5')
const defs=['图内有可检验的刻度、形状或数值。提取可靠且没有其他疑点时，可尝试自动撤销。','需要先分图、核实分母或确认测量质量。条件未满足时保留不确定性。','仅凭图像无法裁定表达目的、背景或分类依据，需要补充原始资料。']
levels.forEach((v,i)=>{let n=i+6;set(s,'B'+n,v);f(s,'C'+n,"=COUNTIF('逐图归因'!$D$2:$D$36,B"+n+")");f(s,'D'+n,'=C'+n+'/$C$9');set(s,'E'+n,defs[i])})
set(s,'B9','误报图合计');f(s,'C9',"=COUNTA('逐图归因'!I2:I36)");f(s,'D9','=SUM(D6:D8)');range(s,'D6:D9').setNumberFormat('0.0%');range(s,'B9:E9').format.fill='#DCF0ED'
range(s,'B11:E11').values=[['主要归因','图数','优先自动','首要核验动作']];head(s,'B11:E11')
const desc={'横轴有序':'用 OCR 提取年龄或日期，识别跨年月份，区分图例和横轴。','类别排序':'检查变量是否有自然顺序、显式排名或分组，允许并列。','图形误认':'分离柱、色带、注释和参考线，确认有连接数据点的折线。','比例测量':'匹配标签与图形，再按圆心角或条宽核验，考虑取整和抗锯齿。','多图混读':'先定位子图，再逐个核对候选标签。','地图图例':'区分连续渐变、颜色饱和、明确的区间分组。','尺度与语境':'区分名次、分数变换、轴方向和视觉夸大。','整体与分母':'核对分母和互斥性。百分比相加为 100% 仍不足以证明构成成立。'}
Object.entries(desc).forEach(([v,d],i)=>{let n=i+12;set(s,'B'+n,v);set(s,'E'+n,d);f(s,'C'+n,"=COUNTIF('逐图归因'!$E$2:$E$36,B"+n+")");f(s,'D'+n,"=COUNTIFS('逐图归因'!$E$2:$E$36,B"+n+",'逐图归因'!$D$2:$D$36,$B$6)")})
for(let [i,k,v] of [[21,'分析范围','DeepSeek Flash，Misviz 开发集 128 张。45 张无风险标注图中，C 组误报的图片全部入表。'],[22,'归因边界','C 组只给出标签。每图按一个主要原因归类，保留所有预测。建议分级没有经过 Agent 纠错实验。'],[23,'数据来源','官方 dev_key.json 标签与匿名图片。B 至 E 分别取 names、definitions、default、check 四组已保存预测。'],[24,'测量方法','第 14、35 图按估计圆心采样 3600 个方向，每方向取 9 个半径投票。第 17 图仅抽测首行，不能代表整图。'],[25,'验证建议','在全部开发图上盲测，记录误报减少和新增漏报。冻结规则后用验证集检查，不向模型提供本表。']]){set(s,'B'+i,k);set(s,'E'+i,v)}
range(s,'B21:B25').format.font.bold=true;range(s,'E5:E25').format.wrapText=true;range(s,'B21:E25').format.rowHeight=36;range(s,'B6:E8').format.rowHeight=32
w.recalculate()
let x=out+'/C组误报归因.xlsx';await(await SpreadsheetFile.exportXlsx(w)).save(x)
let v=await SpreadsheetFile.importXlsx(await FileBlob.load(x));let [a,b,c]=v.worksheets.items
assert.deepEqual(b.getRange('A2:I36').values,detail)
assert.deepEqual(c.getRange('D2:D36').values.flat(),cases.map(r=>r.c))
assert.deepEqual(a.getRange('C6:C9').values.flat(),[22,9,4,35])
console.log((await v.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:5}})).ndjson)
console.log(a.getRange('C12:D19').values)
for(let [j,q] of ['A1:E25','A1:I4','A1:G4'].entries()){let png=await v.render({sheetName:v.worksheets.items[j].name,range:q,scale:.8});fs.writeFileSync('.auditC/view'+j+'.png',new Uint8Array(await png.arrayBuffer()))}
b.getRange('D2').values=[['人工复核']];v.recalculate();assert.equal(a.getRange('C6').values[0][0],21)
