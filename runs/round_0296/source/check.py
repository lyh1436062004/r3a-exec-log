import re,fitz,sys,zipfile,json
from pathlib import Path
from pptx import Presentation
from lxml import etree as E
from build import CFG,mapping,a,p
import unicodedata as un
base=Path(__file__).parent
d=fitz.open(base/'defense.pdf')
old=fitz.open(base/'template.pdf')
prs=Presentation(base/'defense.pptx')
def normalize(t):
 return re.sub(r'\s','',un.normalize('NFKC',t)).replace('→','').replace('·','').replace('，',',').replace('。','').replace('．','.').replace('“','"').replace('”','"')
print('PDF',len(d),'PPT',len(prs.slides))
assert len(d)==len(old)==len(prs.slides)==19
z=zipfile.ZipFile(base/'defense.pptx');orig=zipfile.ZipFile(base/'template.pptx')
assert z.namelist()==orig.namelist()
main,notes=mapping(z)
assert not any(z.read(n)!=orig.read(n) for n in z.namelist() if n not in main and n not in notes)
for n in z.namelist():
 if n.endswith('.xml') or n.endswith('.rels'): E.fromstring(z.read(n))
missing=[];over=[]
for ix,slide in enumerate(prs.slides,1):
 i=str(ix)
 assert normalize(slide.notes_slide.notes_text_frame.text)==normalize(CFG['notes'][i]),ix
 pg=d[ix-1]
 assert pg.rect==old[ix-1].rect
 if i not in CFG['edits']:
  assert pg.get_pixmap().samples==old[ix-1].get_pixmap().samples,ix
 body=normalize(pg.get_text())
 for key,tx in list(CFG['edits'].get(i,{}).items())+list(CFG['tables'].get(i,{}).items()):
  for line in tx.split('\n'):
   if normalize(line) not in body:missing.append((ix,key,line))
 for w in pg.get_text('words'):
  if w[0]<-0.5 or w[1]<-0.5 or w[2]>pg.rect.width+.5 or w[3]>pg.rect.height+.5: over.append([ix,w[4]])
print('notes ok, unchanged slides pixel match, parts valid, out-of-page',over)
print('text check',missing[:20])
for i,n in enumerate([8,12,16,17,18]):
 assert not re.search(r'交付阶段|A2文本记忆|图文冲突|B1冲突消除',normalize(d[n-1].get_text()))
