"""Render and measure the native slide via WPS or a PowerPoint-compatible COM server."""
from pathlib import Path
import json
import zipfile
from lxml import etree as ET
import win32com.client
import fitz

ROOT = Path(__file__).resolve().parent
work = ROOT / 'local'
work.mkdir(exist_ok=True)
source, = ROOT.glob('A2*.pptx')
pdf = source.with_suffix('.pdf')
png = source.with_suffix('.png')
ns = {'p':'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
with zipfile.ZipFile(source) as z:
    assert not z.testzip()
    node = ET.fromstring(z.read('ppt/slides/slide1.xml'))
    def count(query):
        return len(node.xpath(query,namespaces=ns))
    stats = {'native_shapes': count('//p:sp'), 'text_shapes':count('//p:sp[.//a:t]'),
             'groups':count('//p:grpSp'), 'connectors':count('//p:cxnSp'),
             'images':count('//p:pic'), 'linked_assets':count('//a:blip')}
    assert stats['images']==stats['linked_assets']==0
    text = '\n'.join(node.xpath('//a:t/text()', namespaces=ns))
    for phrase in ['结构化解析','原始上下文回溯','正向准入','反证准入','拒绝准入','证据充分性核验','纯程序','北馆','周六']:
        assert phrase in text, phrase
    assert '代价矩阵' not in text
overflow, outside, collisions = [], [], []
regions = []
try:
    app = win32com.client.Dispatch('KWPP.Application')
except win32com.client.pywintypes.com_error:
    app = win32com.client.Dispatch('PowerPoint.Application')
stats['renderer'] = 'WPS Presentation' if 'kingsoft' in app.Path.lower() else app.Name
stats['renderer_api_version'] = app.Version
deck = app.Presentations.Open(str(source), True, False, False)
try:
    assert deck.Slides.Count==1
    slide = deck.Slides(1)
    stats['top_level_shapes'] = slide.Shapes.Count
    width, height = deck.PageSetup.SlideWidth, deck.PageSetup.SlideHeight
    stats['slide_size_pt'] = [width,height]
    def inspect(shapes):
        for shape in shapes:
            if shape.Type == 6:
                inspect(shape.GroupItems)
                continue
            name = shape.Name
            if shape.Left < -0.3 or shape.Top < -0.3 or shape.Left+shape.Width > width+.3 or shape.Top+shape.Height > height+.3:
                outside.append(name)
            if shape.HasTextFrame and shape.TextFrame.HasText:
                t = shape.TextFrame.TextRange
                dx = t.BoundWidth - shape.Width
                dy = t.BoundHeight - shape.Height
                if dx>1.5 or dy>2:
                    overflow.append([name,round(dx,1),round(dy,1)])
                a,b,c,d = t.BoundLeft,t.BoundTop,t.BoundLeft+t.BoundWidth,t.BoundTop+t.BoundHeight
                for other,x,y,u,v in regions:
                    if min(u,c)-max(a,x)>1.0 and min(v,d)-max(b,y)>1.2:
                        collisions.append([other,name])
                regions.append((name,a,b,c,d))
    inspect(slide.Shapes)
    stats.update({'outside_slide':outside, 'text_frames_exceeded':overflow,'text_intersections':collisions})
    slide.Export(str(png), 'PNG', 3000, round(3000*height/width))
    slide.Export(str(work/'preview.png'), 'PNG', 1560, round(1560*height/width))
    deck.SaveCopyAs(str(pdf),32)
finally:
    deck.Close()
with fitz.open(pdf) as pages:
    assert len(pages)==1
    stats['pdf_pages']=len(pages)
    data = pages[0].get_text().replace(' ','').replace('\n','')
    assert all(t in data for t in ['北馆','证据充分性核验','周六','拒绝准入'])
    pages[0].get_pixmap(matrix=fitz.Matrix(1,1),alpha=False).save(str(work/'proof.png'))
stats['rendered_png_size']=[3000,round(3000*height/width)]
(ROOT/'quality_check.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(stats,ensure_ascii=False,indent=1))
