# coding: utf-8
"""Revise presentation page 8 and its speaking notes only; input stays read-only."""
import json,hashlib,sys,re,zipfile
from copy import deepcopy
from pathlib import Path
from lxml import etree as E
from pptx import Presentation
root=Path(__file__).parent
cfg=json.loads((root/'page8.json').read_text(encoding='utf-8-sig'))
src=Path(sys.argv[1]);dst=Path(sys.argv[2])
assert src.resolve()!=dst.resolve()
assert hashlib.sha256(src.read_bytes()).hexdigest()=='f7b21a42e55c9e9de797b004b81a63e1b7df82201b7e440c6e855406e574cffb'
pres=Presentation(src);s=pres.slides[7]
assert len(pres.slides)==19 and pres.slide_width.pt==960 and pres.slide_height.pt==540
main=s.part.partname[1:];notes=s.notes_slide.part.partname[1:]
ns=dict(a="http://schemas.openxmlformats.org/drawingml/2006/main",p="http://schemas.openxmlformats.org/presentationml/2006/main")
def q(t):
  k,n=t.split(':');return '{'+ns[k]+'}'+n
def new(n,t,**attrs):return E.SubElement(n,q(t),{k:str(v) for k,v in attrs.items()})
def col(n,c):
 if c:new(new(n,'a:solidFill'),'a:srgbClr',val=c)
 else:new(n,'a:noFill')
def val(x):return int(round(12700*x))
def xml(x):return E.tostring(x,encoding='utf-8',xml_declaration=True,standalone=True)
def sid(n):
 idn=n.find('./*/p:cNvPr',ns);return int(idn.get('id')) if idn is not None else 0
z=zipfile.ZipFile(src)
top=E.fromstring(z.read(main));st=top.find('.//p:spTree',ns)
for el in list(st):
 if sid(el)>=31:st.remove(el)
 if sid(el)==24:el.find('.//a:t',ns).text=cfg['title']
i=100
navy='04295C';deep='092F4E';textblue='06356B';red='BD200D';blue='0074C9'
def shape(name,x,y,w,h,kind='rect',fill=None,stroke=None,sw=1,adj=None):
 global i
 i+=1
 s=new(st,'p:sp');nv=new(s,'p:nvSpPr');new(nv,'p:cNvPr',id=i,name=name)
 sp=new(nv,'p:cNvSpPr')
 if kind=='txt':sp.set('txBox','1')
 new(nv,'p:nvPr')
 pr=new(s,'p:spPr');tr=new(pr,'a:xfrm')
 new(tr,'a:off',x=val(x),y=val(y));new(tr,'a:ext',cx=val(w),cy=val(h))
 geo=new(pr,'a:prstGeom',prst='rect' if kind=='txt' else kind)
 av=new(geo,'a:avLst')
 if adj is not None:new(av,'a:gd',name='adj',fmla='val '+str(adj))
 col(pr,fill);ln=new(pr,'a:ln',w=val(sw));col(ln,stroke)
 if stroke:new(ln,'a:round')
 new(pr,'a:effectLst')
 return s
def txt(name,x,y,w,h,v,fs,c=navy,b=True,al='ctr',lead=1.04,hi=()):
 s=shape(name,x,y,w,h,'txt');t=new(s,'p:txBody')
 bd=new(t,'a:bodyPr',vert='horz',wrap='none',lIns='0',tIns='0',rIns='0',bIns='0',anchor='ctr',anchorCtr='0',rtlCol='0')
 new(bd,'a:noAutofit');new(t,'a:lstStyle')
 for line in v.split('\n'):
  pa=new(t,'a:p');pt=new(pa,'a:pPr',algn=al)
  new(new(pt,'a:lnSpc'),'a:spcPct',val=int(lead*100000))
  for a in ('spcBef','spcAft'):new(new(pt,'a:'+a),'a:spcPts',val=0)
  new(pt,'a:buNone')
  for seg in (re.split('('+'|'.join(map(re.escape,hi))+')',line) if hi else [line]):
   if not seg:continue
   r=new(pa,'a:r');rp=new(r,'a:rPr',lang='zh-CN',altLang='en-US',sz=round(fs*100),b=int(b),dirty=0)
   col(rp,red if seg in hi else c)
   for f in ('latin','ea','cs'):new(rp,'a:'+f,typeface='微软雅黑',charset='-122')
   new(r,'a:t').text=seg
 return s
shape('总述 · 引导点',29,113,10,10,'ellipse','FF602C')
txt('文献基础与本课题研究目标',51,97,882,63,cfg['intro'],17.55,navy,True,'l',1.06,cfg['intro_red'])
for r,row in enumerate(cfg['rows']):
 y=181+85*r
 x1=192;x2=574;cw=352;h=75
 for j,(x,field,lab) in enumerate([(x1,'left','研究评述'),(x2,'right','拟创新点')]):
  name=row['title']+' · '+lab
  shape(name+'底框',x,y,cw,h,'roundRect',row['wash'] if j else 'F8FAFC',row['line'],1.27,12200)
  off=3 if r==0 else 0
  txt(name,x+3,y+3+off,cw-6,h-6-off,row[field],16.65 if not j else 16.7,deep if not j else navy,bool(j),'ctr',1.095)
 shape(row['title']+' · 评述引出拟创新点',547,y+30,24,15,'rightArrow',row['line'])
 if r==0:
  txt('总体研究 · 框架',35,y+9,143,31,'统一框架',19.2,row['ink'])
  txt('框架验证场景',27,y+41,159,23,'先用文本记忆验证',14.6,row['ink'],False)
 else:
  txt('跨模态研究 · '+row['title'],104,y+16,84,43,row['title'],17.45,row['ink'])
shape('两项跨模态挑战 · 左大括号',89,281,13,132,'leftBrace',None,'387090',1.85)
txt('统一框架下的两项跨模态挑战',21,311,67,71,'跨模态\n特有挑战',15.7,textblue)
for label,x in [('研究评述',398),('拟创新点',574)]:
 shape(label+' · 栏目标题底框',x,159,146,32,'roundRect','FFFFFF','285883',1.55,18800)
 txt(label+' · 栏目标题',x,158,146,32,label,18.4,navy)
shape('三项研究的内在联系 · 总结底框',39,440,886,40,'roundRect','EFF6FC','B7D3E6',1.0,15400)
txt('三项研究的内在联系',42,440,880,39,cfg['closing'],16.7,navy,True,'ctr',1,cfg['closing_red'])
nt=E.fromstring(z.read(notes))
tb=nt.xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody',namespaces=ns)[0]
for e in tb.findall('a:p',ns):tb.remove(e)
for line in cfg['notes'].split('\n'):
 pa=new(tb,'a:p')
 if line:new(new(pa,'a:r'),'a:t').text=line
mod={main:xml(top),notes:xml(nt)}
with zipfile.ZipFile(dst,'w',compression=zipfile.ZIP_DEFLATED) as out:
 for a in z.infolist():
  out.writestr(deepcopy(a),mod[a.filename] if a.filename in mod else z.read(a))
print(main,notes,dst.name)
