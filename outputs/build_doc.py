from docx import Document
from docx.shared import Pt, Inches,RGBColor
from docx.oxml import OxmlElement as E
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from pathlib import Path
import re
import os
os.chdir(Path(__file__).resolve().parent.parent)
d=Document()
d.core_properties.title='面向误导性图表的智能体决策核验与纠错研究'
d.core_properties.subject='毕业设计研究方案'
d.core_properties.author=''
s=d.sections[0]
s.page_width=Inches(8.5);s.page_height=Inches(11)
s.left_margin=s.right_margin=Inches(1)
s.top_margin=s.bottom_margin=Inches(.88)
def tag(n,**a):
 t=E('w:'+n)
 for k,v in a.items():t.set(qn('w:'+k),str(v))
 return t
def font(r,z,b=False,c='202B33'):
 r.font.name='Times New Roman';r.font.size=Pt(z);r.bold=b;r.font.color.rgb=RGBColor.from_string(c)
 r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'微软雅黑' if b else '宋体')
def par(p,before=0,after=6,line=17):
 f=p.paragraph_format;f.space_before=Pt(before);f.space_after=Pt(after);f.line_spacing=Pt(line)
for x in d.styles['Title'].element.xpath('./w:pPr/w:pBdr'):x.getparent().remove(x)
p=s.header.paragraphs[0];font(p.add_run('毕业设计     /     图表决策核验与纠错                                        研究方案     2026.12'),9,True,'436073')
p=s.footer.paragraphs[0];p.alignment=1;p._p.append(tag('fldSimple',instr='PAGE'))
def content(p,x,z,b=False,c='202B33'):
 for i,v in enumerate(re.split(r'\[([^\]]+)\]\(([^)]+)\)',x)):
  if i%3==1:label=v
  elif i%3==2:
   if not v.startswith('http'):assert Path(v).exists(),v
   a=tag('hyperlink');a.set(qn('r:id'),p.part.relate_to(v,RT.HYPERLINK,is_external=True))
   r=p.add_run(label);font(r,z,b,'006579');r.underline=True;a.append(r._r);p._p.append(a)
  elif v:font(p.add_run(v),z,b,c)
widths={'评测组':[1.27,2.96,2.27],'尝试过的路线':[1.32,3.04,2.14],'七档趋势判断策略':[2.63,.76,.96,1.11,1.04],'参考工作':[1.83,2.29,2.38],'环节':[1.3,2.50,2.70],'数据来源':[1.65,2.66,2.19]}
idx=0
for pg,block in enumerate(Path('毕业设计项目文档.md').read_text(encoding='utf8').split('\n---\n')):
 intab=False
 for x in block.strip().splitlines():
  if not x: intab=False;continue
  if x.startswith('!['):
   p=d.add_paragraph();p.paragraph_format.space_after=Pt(3);p.alignment=1
   for alt,path in re.findall(r'!\[([^\]]*)\]\(([^)]+)\)',x):
    pic=p.add_run().add_picture(path,width=Inches(3.17))
    pic._inline.docPr.set('descr',alt)
   continue
  if x.startswith('|'):
   if x.startswith('|---'):continue
   cells=x[1:-1].split('|')
   if not intab:
    w=widths.get(cells[0],[6.5/len(cells)]*len(cells));idx+=1;assert len(w)==len(cells),cells;t=d.add_table(rows=0,cols=len(w));t.autofit=False
    for col,v in zip(t.columns,w):col.width=Inches(v)
   assert len(cells)==len(w),cells
   row=t.add_row();row._tr.get_or_add_trPr().append(tag("cantSplit"))
   if not intab:row._tr.get_or_add_trPr().append(tag('tblHeader'))
   for j,(cell,v) in enumerate(zip(row.cells,cells)):
    cell.width=Inches(w[j]);p=cell.paragraphs[0];par(p,3,3,14.5 if pg==4 else 15)
    if j and w==widths["七档趋势判断策略"]:p.alignment=2
    cell._tc.get_or_add_tcPr().append(tag('shd',fill='E8F1F4' if not intab else ('F5F7F8' if len(t.rows)%2==0 else 'FFFFFF')))
    content(p,v,10.5 if pg in [1,2,4] else 11,not intab)
   intab=True;continue
  if x.startswith('#'):
   n=len(x.split()[0]);p=d.add_paragraph(style=['Title','Heading 1','Heading 2'][n-1]);par(p,8 if n==3 else 0,6,22 if n==3 else 27)
   if pg and n==2:p.paragraph_format.page_break_before=True
   p.paragraph_format.keep_with_next=True
   content(p,x[n+1:],[18,15,12.5][n-1],True,'000000')
  else:
   p=d.add_paragraph();par(p,4 if len(d.tables) and d._element.body.index(p._p)>0 and p._p.getprevious().tag==qn('w:tbl') else 0,6,16.5 if pg==4 else 17)
   if x.startswith('图 1'):p.alignment=1;content(p,x,10,False,'455D6B')
   else:content(p,x,12 if pg not in [1,2,4] else 11.5)
d.save('毕业设计研究方案.docx')
