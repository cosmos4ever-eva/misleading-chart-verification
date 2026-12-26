from pathlib import Path
from docx import Document
from pypdf import PdfReader
import pypdfium2 as pdfium
import re,os
os.chdir(Path(__file__).resolve().parent.parent)
out=Path('outputs/preview_design')
out.mkdir(exist_ok=True)
s=Path('毕业设计项目文档.md').read_text('utf8')
r=PdfReader('毕业设计研究方案.pdf')
d=Document('毕业设计研究方案.docx')
pdf=pdfium.PdfDocument('毕业设计研究方案.pdf')
print(len(r.pages),'pages',len(d.tables),'tables',len(d.inline_shapes),'images')
def urls():
 for page in r.pages:
    for n in page.get('/Annots',[]):
        v=n.get_object().get('/A',{}).get('/URI')
        if v:
            try:yield v.original_bytes.decode('utf8')
            except Exception:yield str(v)
links=set(urls())
expected=set(re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)',s))
wordlinks={rel.target_ref for rel in d.part.rels.values() if rel.is_external}
print('links',len(expected),'missing',expected-links,expected-wordlinks)
assert all(v.startswith('https://') or Path(v).exists() for v in expected)
for i,page in enumerate(pdf):
    t=re.sub(r'\s','',r.pages[i].extract_text())
    print(i+1,len(t),t[22:52],t[-28:])
    page.render(scale=1.46).to_pil().save(out / f'page{i+1}.png')
assert len(pdf)==len(s.split('\n---\n'))
assert expected==links==wordlinks
for i,head in enumerate(re.findall(r'^## (.+)$',s,re.M)):
    t=re.sub(r'\s','',r.pages[i].extract_text())
    assert re.sub(r'\s','',head) in t[:165],head
assert len(d.inline_shapes)==2
