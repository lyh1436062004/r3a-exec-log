import win32com.client as win
from pathlib import Path
import sys
base=Path(__file__).parent
for name in sys.argv[1:]:
 src=(base/(name+'.docx')).resolve();dst=src.with_suffix('.pdf')
 app=win.Dispatch('{000209FF-0000-4b30-a977-d214852036FF}')
 source=app.Documents.Open(FileName=str(src),ConfirmConversions=False,ReadOnly=True,AddToRecentFiles=False,Visible=False)
 try:
  assert Path(source.FullName).resolve()==src
  source.ExportAsFixedFormat(str(dst),17)
  print(name,dst.stat().st_size)
 finally:
  if Path(source.FullName).resolve()==src:source.Close(0)
  del source,app
