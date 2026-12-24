from pathlib import Path
from pptx import Presentation
from lxml import etree as E
from zipfile import ZipFile
import re,fitz,unicodedata as un
base=Path(__file__).parent
file=base/'extra.pptx'
def clean(s):return re.sub(r'\s','',un.normalize('NFKC',s))
p=Presentation(file);d=fitz.open(base/'extra.pdf')
assert len(p.slides)==len(d)==3
with ZipFile(file) as z:
 assert not z.testzip()
 for f in z.namelist():
  if f.endswith(('.xml','.rels')):E.fromstring(z.read(f))
 assert not any(f.startswith('ppt/media/') for f in z.namelist())
for i,s in enumerate(p.slides):
 full=clean(d[i].get_text())
 assert len(s.notes_slide.notes_text_frame.text)>80
 for a in s.shapes:
  if a.has_text_frame and a.text:
   assert clean(a.text) in full,(i,a.text)
 for w in d[i].get_text('words'):
  assert w[0]>=0 and w[1]>=0 and w[2]<961 and w[3]<541,w
 print(i+1,len(s.shapes),'shapes and notes OK')
