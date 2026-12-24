import win32com.client as win,sys
from pathlib import Path
base=Path(__file__).parent
for name in sys.argv[1:]:
 src=(base/(name+'.pptx')).resolve(); dst=src.with_suffix('.pdf'); assert src.is_file()
 app=win.Dispatch("{44720441-94BF-4940-926D-4F38FECF2A48}")
 presentation=app.Presentations.Open(str(src),-1,0,0)
 try:
  assert Path(presentation.FullName).resolve()==src, presentation.FullName
  print('slides',presentation.Slides.Count)
  presentation.SaveAs(str(dst),32)
  print(dst.name,dst.stat().st_size)
 finally:
  if Path(presentation.FullName).resolve() in (src,dst):
   presentation.Close()
  del presentation,app
