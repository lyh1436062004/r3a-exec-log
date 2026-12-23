# coding: utf-8
from pathlib import Path
import sys,json,collections,collections.abc,re,math
from contextlib import contextmanager
from lxml import etree as ET
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE as S,MSO_CONNECTOR as CON
from pptx.enum.text import MSO_ANCHOR as VA, MSO_AUTO_SIZE as AS, PP_ALIGN as PA
from pptx.enum.dml import MSO_LINE_DASH_STYLE as DASH
from pptx.oxml.xmlchemy import OxmlElement
from PIL import ImageFont
from functools import lru_cache
root=Path(__file__).resolve().parent
plan=json.loads((root/'slide_plan.json').read_text(encoding='utf-8-sig'))
plan[2]['speaker_intent']=plan[2]['speaker_intent'].replace('对照图只交换两块铭牌的位置','两幅图分别描述可能的场景，各自的铭牌均正确标识所属设备。对照时只改变铭牌位置')
plan[4]['speaker_intent']=plan[4]['speaker_intent'].replace('一个在第一行，另一个在第二行','一个在第 1 项，另一个在第 2 项').replace('第四行','第 4 项')
plan[0]['speaker_intent']+='\n分工上，模型提取并标注证据关系，程序执行准入、组合和逐项核验。即使某个片段不能直接回答问题，也要保留用于定位、关联和限定范围的必要线索。'
plan[1]['speaker_intent']+='\n对于表格和结构化记录，由程序映射字段。对于自由文本，由语言模型提取三元组并保留原句。图像中的文字与颜色分别绑定到铭牌区域和机身区域。'
plan[3]['speaker_intent']+='\n先判断每个片段与当前问题的关系，再核对适用范围。只有同一考生在同一场面试中只能有一个开场时段，上午和下午才构成互斥候选。'
ppt=Presentation()
ppt.slide_width,ppt.slide_height=Pt(960),Pt(540)
ppt.core_properties.title=plan[0]['title']
ppt.core_properties.subject='图文记忆统一表示、跨模态冲突消解、证据协作和充分性核验'
ppt.core_properties.author='研究方案'
ppt.core_properties.last_modified_by='研究方案'
ppt.core_properties.comments=''
ppt.core_properties.keywords='图文记忆,证据图,B1,B2'
N='122F47'; G='226E50'; B='185C91'; T='006E70'; X='FFFFFF'; W='F7FAFC'
GT='EFF7F1'; BT='EFF6FD'; TT='ECF8F7'; GB='BADECA'; BB='B4D6EC'; TB='9ED7D4'
R='B53530'; RT='FEF0ED'; O='AF510F'; OT='FFF5E9'; L='50677A'; K='D2E1EA'; A='244F70'; D='174367'
dk='143C5C'; yell='FFE27A'; report=[]
xcolor=lambda s:RGBColor.from_string(s)
def rgb(s): return xcolor(s)
def p(v):return Pt(float(v))
def radrect(shape,r):
 try:shape.adjustments[0]=r
 except (IndexError,ValueError):pass
def graphic(kind,x,y,w,h,fill,stroke=None,lw=1,lab='图形',r=None,dash=False):
 sh=sl.shapes.add_shape(kind,p(x),p(y),p(w),p(h));sh.name=lab
 if fill: sh.fill.solid();sh.fill.fore_color.rgb=rgb(fill)
 else:sh.fill.background()
 if not stroke:sh.line.fill.background()
 else:
  sh.line.color.rgb=rgb(stroke);sh.line.width=p(lw)
  if dash:sh.line.dash_style=DASH.DASH
 if r is not None:radrect(sh,min(.46,r/min(w,h)))
 if sh.has_text_frame:sh.text_frame.clear()
 return sh
def box(x,y,w,h,f=X,c=None,lw=1,r=3,lab='底色',dash=False):
 return graphic(S.ROUNDED_RECTANGLE if r else S.RECTANGLE,x,y,w,h,f,c,lw,lab,r if r else None,dash)
def circle(x,y,d,fill,c=None,lw=1,lab='圆形'):
 return graphic(S.OVAL,x-d/2,y-d/2,d,d,fill,c,lw,lab)
def line(x,y,xx,yy,c=B,lw=1.3,end=False,dash=False,lab=None):
 sh=sl.shapes.add_connector(CON.STRAIGHT,p(x),p(y),p(xx),p(yy)); sh.name=lab or ('方向箭头' if end else '连接线')
 sh.line.color.rgb=rgb(c);sh.line.width=p(lw)
 if dash:sh.line.dash_style=DASH.DASH
 if end:
  elem=OxmlElement('a:tailEnd'); elem.set('type','triangle');elem.set('w','med');elem.set('len','med')
  sh._element.spPr.get_or_add_ln().append(elem)
 return sh
def path(xys,c=B,lw=1.3,end=True,dash=False,lab=None):
 for i,(p0,p1) in enumerate(zip(xys,xys[1:])):line(*p0,*p1,c,lw,end and i==len(xys)-2,dash,lab)
def ar(x,y,x2,y2,c=B,lw=1.55):return line(x,y,x2,y2,c,lw,True)
def arrow(x,y,w,h,c,left=False,lab='指示箭头'):
 return graphic(S.LEFT_ARROW if left else S.RIGHT_ARROW,x,y,w,h,c,None,0,lab)
@lru_cache(None)
def face(b):
 ff=Path('C:/Windows/Fonts')/('msyhbd.ttc' if b else 'msyh.ttc')
 return ImageFont.truetype(str(ff),size=128)
def width(val,sz=14,b=False):return face(bool(b)).getlength(val)*sz/128
def run(pgh,s,sz,c,b):
 r=pgh.add_run();r.text=s
 f=r.font;f.name='微软雅黑';f.size=p(sz);f.bold=bool(b);f.color.rgb=rgb(c)
 rp=r._r.get_or_add_rPr();rp.set('lang','zh-CN');rp.set('altLang','en-US')
 ea=OxmlElement('a:ea');ea.set('typeface','微软雅黑');rp.append(ea)
 return r
def tx(x,y,w,h,val,sz=14,c=N,b=False,align='c',lab=None,allow=True):
 rows=val.split('\n') if isinstance(val,str) else [val]
 parts=[[(v,c,b)] if isinstance(v,str) else v for v in rows]
 full=' '.join(''.join(k[0] for k in row) for row in parts)
 msz=max(sum(width(s,sz,bb) for s,cc,bb in row) for row in parts)
 if allow and msz>w-1:
  a=math.floor(sz*(w-1)/msz*10)/10
  if sz-a>0.65:report.append((len(ppt.slides),full,sz,a))
  sz=a
 sh=sl.shapes.add_textbox(p(x),p(y),p(w),p(h));sh.name=lab or full[:32]
 tf=sh.text_frame;tf.clear();tf.auto_size=AS.NONE;tf.word_wrap=False
 tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
 tf.vertical_anchor=VA.MIDDLE
 for i,row in enumerate(parts):
  a=tf.paragraphs[0] if not i else tf.add_paragraph();a.alignment={'l':PA.LEFT,'c':PA.CENTER,'r':PA.RIGHT}[align]
  a.space_after=a.space_before=p(0);a.line_spacing=1.0
  for s,cc,bb in row:run(a,s,sz,cc,bb)
 return sh
@contextmanager
def gr(name):
 start=len(sl.shapes)
 yield
 li=list(sl.shapes)[start:]
 if len(li)>1:
  group=sl.shapes.add_group_shape(li);group.name=name
 elif len(li)==1:li[0].name=name
def lbl(x,y,w,h,s,f=BT,c=B,sz=14,b=True,bd=None,r=4,lab=None):
 with gr(lab or '标签　'+s[:22]):
  box(x,y,w,h,f,bd,.95,r)
  tx(x+3,y-.55,w-6,h,s,sz,c,b)
def num(x,y,val,col=B,d=21,sz=12.5,fg=X):
 with gr('序号 '+str(val)):
  circle(x,y,d,col);tx(x-d/2,y-d/2-.6,d,d,str(val),sz,fg,True)
def head(no,sec,color=B):
 global sl
 sl=ppt.slides.add_slide(ppt.slide_layouts[6]);s=plan[no-1];sl.notes_slide.notes_text_frame.text=s['speaker_intent']
 sl.background.fill.solid();sl.background.fill.fore_color.rgb=rgb(X)
 with gr('页眉'):
  box(27,15,5,24,color,None,0,0,'章节标志')
  tx(42,4,713,42,s['title'],22.2 if no!=1 else 22.4,N,True,'l')
  tx(731,11,200,28,sec,12.5,color,True,'r')
  line(27,49,933,49,'245A83',1.4)
 with gr('页脚'):
  line(28,511,932,511,'C5D7E3',.8)
  tx(28,513,660,22,['检索后、回答前　　模型标注证据关系，程序执行准入、组合与核验','视觉区域定位思路参考 Everaert 等，Visual Grounding for Object Questions，CVPR 2026','候选关系与核验思路参考 Li 等，GraphMemix，2026','B1　先判断片段与问题是否相关，再核对有效性及其对问题前提的支持或反驳。','B2　按待答项检查条件是否齐全、对应关系是否成立、未决分歧是否改变结论。'][no-1],10.6,L,False,'l')
  tx(825,513,108,22,f'{no:02d}   /   05',10.8,L,True,'r')
def question(s,extra='',c=B):
 with gr('当前问题'):
  tx(29,57,74,31,'当前问题',14,c,True,'l')
  line(104,64,104,83,'A8C3D6',1.15)
  tx(118,54,554,37,s,17.2,N,True,'l')
  if extra:tx(668,60,263,26,extra,11.9,L,False,'r')
def htitle(x,y,w,i,title,c,sz=15.3):
 with gr(title):
  num(x+11,y+13,i,c,21,12.3)
  tx(x+29,y-1.5,w-28,28,title,sz,c,True,'l')
def stripe(y,lab,a,c=T,bg=TT,h=43,x=28,w=904,dy=0,fs=15.1):
 with gr('结论　'+lab):
  box(x,y,w,h,bg,None,1,4)
  box(x,y,5,h,c,None,1,0)
  tx(x+17,y+dy,91,h,lab,14,c,True,'l')
  line(x+111,y+10,x+111,y+h-10,c,.95)
  tx(x+126,y+dy,w-141,h,a,fs,N,True,'l')
def tick(cx,cy,c=T,d=16,bad=False):
 with gr('排除' if bad else '确认'):
  circle(cx,cy,d,c)
  if bad:
   line(cx-d*.19,cy-d*.19,cx+d*.19,cy+d*.19,X,1.55)
   line(cx-d*.19,cy+d*.19,cx+d*.19,cy-d*.19,X,1.55)
  else:path([(cx-.24*d,cy),(cx-d*.055,cy+.19*d),(cx+d*.255,cy-d*.18)],X,1.7,False)
def icon(x,y,k='txt',c=B,h=19):
 with gr({'txt':'原文记录','pic':'图像记忆','bot':'原智能体','msg':'问题','clock':'时段'}.get(k,'标记')):
  s=h/20
  def lin(a,b,d,e):line(x+s*a,y+s*b,x+s*d,y+s*e,c,1.3*s)
  if k=='txt':
   box(x,y,16*s,20*s,X,c,1.3*s,1.3*s)
   for j in [5,10,15]:lin(3,j,13 if j!=15 else 10,j)
  if k=='pic':
   box(x,y+2*s,22*s,16*s,X,c,1.28*s,2*s)
   circle(x+16*s,y+6.6*s,2.8*s,c)
   lin(1,14,7,8);lin(7,8,12,13);lin(12,13,15,10);lin(15,10,21,15)
  if k=='bot':
   box(x+s,y+4*s,20*s,14*s,'ECF6FB',c,s*1.4,3*s)
   lin(11,1,11,4);circle(x+11*s,y+.6*s,2.6*s,c)
   box(x+4*s,y+7*s,14*s,7*s,c,None,0,3*s)
   for j in [8,14]:circle(x+j*s,y+10.5*s,2.2*s,X)
   lin(0,9,0,14);lin(22,9,22,14)
  if k=='msg':
   box(x,y+1*s,21*s,14*s,X,c,1.3*s,3*s)
   for j in [5,10.5,16]:circle(x+j*s,y+8*s,1.8*s,c)
   lin(5,15,5,19);lin(5,19,10,15)
  if k=='clock':
   circle(x+10*s,y+10*s,18*s,X,c,1.3*s)
   lin(10,4,10,10);lin(10,10,15,13)

def machine(cx,y,scale,red=True,plate='A17',mark=False):
 steel='557187'; inner='D8E5EC'; coat='D64A43' if red else '2978B8'
 side='A22C2B' if red else '195783'; shine='F58B7E' if red else '79B8EF'
 s=scale;xx=lambda x:cx+s*(x-50);yy=lambda j:y+j*s
 def rect(x,dy,w,h,f,bc=None,r=2.5,lw=1.15,n='机身部件'):
  return box(xx(x),yy(dy),s*w,s*h,f,bc,lw*s,r*s,n)
 def ball(x,dy,d,f,c=None):circle(xx(x),yy(dy),s*d,f,c,s,'关节')
 with gr(('红色' if red else '蓝色')+'机器人 '+plate):
  graphic(S.OVAL,xx(5),yy(111),90*s,8*s,'D5E3EB',None,1,'投影')
  for i in [24,57]:
   rect(i,87,19,23,steel,N,3)
   rect(i-4,104,27,10,inner,N,3)
   rect(i-2,109,23,4,steel,None,1)
  rect(36,33,28,17,steel,N,3)
  for i in [5,79]:
   rect(i,53,16,35,inner,steel,6)
   ball(i+8,55,15,coat,side)
   rect(i,77,16,14,steel,N,4)
  rect(17,43,66,52,coat,side,8,1.4,'机身颜色')
  rect(23,47,54,5,shine,None,2)
  rect(24,82,52,8,side,None,3)
  for j in range(4):rect(31+j*10,84,7,3,shine,None,1)
  rect(23,0,54,39,inner,steel,10,1.3,'头部')
  rect(18,11,7,18,steel,N,2);rect(75,11,7,18,steel,N,2)
  rect(27,6,46,23,N,None,7,1.0,'显示屏')
  for i in [39,61]:rect(i-3,12,6,10,'89F3F4',None,3)
  rect(43,32,14,2.5,steel,None,1)
  with gr('铭牌 '+plate):
   rect(29,57,42,20,'FFF9DF' if mark else X,N,2,1.25,'铭牌底板')
   for j in [32,68]:ball(j,67,1.8,steel)
   tx(xx(32),yy(56),36*s,21*s,plate,13.4*s,N,True)
  if mark:
   box(xx(25.5),yy(54),s*49,s*26,None,yell,1.9*s,2*s,'铭牌定位框')
def signage(x,y,w,h,emph=True,indices=False,labeled=False):
 with gr('电梯口导向牌'):
  box(x,y,w,h,'114669','0C3856',1,5,'导向牌底色')
  mid=x+w/2;u=h/2;f=min(w*.054,h*.222)
  line(mid,y+6,mid,y+h-6,'83B2CC',.95)
  for i in range(2):
   xx=x+i*w/2
   q=xx+(.115*w if not i else .012*w);z=w*.375
   acx=xx+(.057*w if i==0 else .443*w)
   arrow(acx-w*.043,y+h*.5-min(w*.052,h*.18),w*.086,min(w*.104,h*.36),X,not i)
   if labeled:
    line(q+1,y+u,q+z-1,y+u,'739DB4',.68)
   for j in range(2):
    idx=i*2+j+1;cy=y+u*(j+.5)
    highlight=idx==4 and emph
    if highlight:box(q+.6,cy-u*.386,z-1.2,u*.772,yell,None,0,2.6,'唯一满足两项条件的场次')
    col=N if highlight else X
    if indices:
     num(q+z*.155,cy,idx,'D8EBF8' if not highlight else N,min(17,u*.55),min(f*.73,11.5),N if not highlight else X)
     tx(q+z*.274,cy-u/2,z*.714,u,['B组 上午','A组 下午','A组 上午','B组 下午'][idx-1],f*.94,col,True)
    else:
     tx(q+1,cy-u/2,z-2,u,['B组 上午','A组 下午','A组 上午','B组 下午'][idx-1],f,col,True)
def table(x,y,ww,hh,rows,sizes,fillheads,fs=12.5,ts=12.2,colors=None,row_highlight=None):
 tot=sum(sizes);n=len(rows);h=hh/n
 with gr('结构化记录'):
  for i,row in enumerate(rows):
   fy=y+i*h
   rowcol=(row_highlight or {}).get(i,X if i%2 else W)
   box(x,fy,ww,h,fillheads if i==0 else rowcol,None,0,0,'表头' if not i else '记录行')
   fx=x
   for j,s in enumerate(row):
    cw=ww*sizes[j]/tot
    cc=(colors or {}).get((i,j),N)
    if j:line(fx,fy+3,fx,fy+h-3,'C9DDE9' if i else '94B8CA',.6)
    tx(fx+3,fy-.3,cw-6,h,s,ts if i==0 else fs,X if i==0 else cc,not i or cc!=N)
    fx+=cw
   if i>0:line(x,fy+h,x+ww,fy+h,K,.58)
  box(x,y,ww,hh,None,fillheads,.68,0,'记录边界')
def connector_label(x1,x2,y,label,col=B,dashed=False,fs=11.4):
 line(x1,y,x2,y,col,1.35,True,dashed)
 tx(x1-3,y-21,x2-x1+6,18,label,fs,col,True)

def page1():
 head(1,'总体技术路线',B)
 with gr('研究问题'):
  circle(35,72,9,'EE672F')
  tx(50,55,880,34,[('必要证据已检索齐全，智能体仍可能',N,True),('采信失效的记忆',R,True),('，或',N,True),('把不同场次的条件拼在一起',R,True),('。',N,True)],16.3,N,True,'l')
 with gr('上游输入'):
  icon(30,121,'msg',B,18);tx(55,114,109,30,'当前问题',13.6,N,True,'l')
  icon(29,160,'txt',O,16);icon(46,160,'pic',B,16);tx(68,154,88,28,'图文记忆',13.2,N,True,'l')
  path([(121,129),(144,129),(144,149),(171,149)],B,1.45)
  path([(130,168),(144,168),(144,149)],B,1.45,False)
  circle(144,149,5.4,B)
 with gr('记忆使用插件'):
  box(174,95,611,108,'F8FBFD',B,1.25,6,'插件边界')
  tx(186,97,587,28,'记忆使用插件',15.2,N,True)
  for x,co,bg,bd,h1,h2 in [(186,G,GT,GB,'①  图文记忆统一表示','构建候选证据图'),(391,B,BT,BB,'②  冲突消解与准入','保留适用的证据'),(596,T,TT,TB,'③  证据协作与核验','确定能回答的内容')]:
   with gr(h1):
    box(x,127,177,63,bg,bd,1,4)
    tx(x+3,130,171,26,h1,13.7,co,True)
    tx(x+3,157,171,25,h2,12.3,N)
  ar(365,158,389,158,B);ar(570,158,594,158,B)
 with gr('回答生成'):
  ar(786,149,832,149,B)
  tx(786,123,46,22,'证据',11.1,L,True)
  tx(786,152,46,22,'约束',11.1,L,True)
  icon(867,105,'bot',D,29)
  tx(831,138,102,26,'原智能体',14,N,True)
  tx(831,164,102,23,'生成回答',12.3,L)
 with gr('贯穿示例'):
  tx(29,210,80,36,'面试示例',14.5,B,True,'l')
  line(104,219,104,238,B,.9)
  tx(116,207,481,41,'我去面试，出电梯后往哪边走？',17.4,N,True,'l')
  line(420,229,930,229,BB,1.05)
 for x,co,name in [(28,G,'提取与问题有关的片段'),(334,B,'B1　核对更正通知的适用范围'),(640,T,'B2　确定场次对应的方向')]:
  box(x,249,292,194,None,co,1.14,4,name+'边框',True)
  tx(x+5,255,282,30,name,15,co,True)
  line(x+15,288,x+277,288,co,.72)
 with gr('提取通知和图片线索'):
  for k,nm,s,ty in [(0,'准考证','B 组，上午场','pic'),(1,'更正通知','本场改到下午','txt'),(2,'导向牌','四个场次，两个方向','pic')]:
   yy=297+32*k;icon(44,yy+4,ty,O if ty=='txt' else B,17)
   tx(69,yy,65,23,nm,12.7,L,True,'l')
   tx(136,yy,171,23,s,13,N,True,'l')
  lbl(41,400,266,32,'保留原文和图像区域的出处',GT,G,13)
 with gr('B1 核验时间与组别'):
  tx(346,294,268,25,'会务组确认更正已生效',12.7,N,True)
  lbl(349,327,79,30,'上午场',RT,R,13.5)
  ar(431,342,467,342,B)
  lbl(471,327,79,30,'下午场',BT,B,13.5)
  tick(578,342,T,17)
  tx(347,365,266,24,'只更改时段，组别仍为 B 组',12.35,N)
  lbl(347,400,266,32,'确认参加 B 组下午场',BT,B,13)
 with gr('B2 核验场次与方向'):
  signage(657,298,258,64,True)
  tx(648,366,276,23,'组别和时段须匹配同一场次',12.6,N)
  lbl(653,400,266,32,'右栏第二行同时满足两项条件',TT,T,12.9)
 arrow(320.5,336,13,13,B);arrow(626.5,336,13,13,B)
 stripe(455,'回答示例','你参加的是 B 组下午场，出电梯后向右走。',T,TT,44,fs=16.2)

def page2():
 head(2,'阶段 1　统一表示',G)
 question('验收照中，重 20 kg 的机器人是什么颜色？','同一批次的称重记录与验收照',G)
 htitle(28,102,243,1,'提取文本中的定位线索',G,15.1)
 htitle(292,102,332,2,'定位图像区域，保留对象与部件',G,15.1)
 htitle(650,102,281,3,'统一表示并保留出处',G,15.1)
 line(278,102,278,421,'C7DCCD',.88,False,True)
 line(637,102,637,421,'C7DCCD',.88,False,True)
 with gr('称重记录'):
  box(28,145,236,174,'F8FBFA',GB,1,4,'原始记录')
  icon(44,159,'txt',O,18)
  tx(68,153,188,29,'T1　称重记录',13.6,N,True,'l')
  table(41,192,210,107,[['设备编号','实测重量'],['A17','20 kg'],['B08','12 kg']],[1,1],G,14.3,12.4,{(1,0):G,(1,1):G},{1:'DBF2E2'})
  ar(146,322,146,341,G)
  lbl(28,346,236,35,'从 20 kg 找到编号 A17',GT,G,14.2)
  tx(28,387,236,30,'程序映射表格字段，保留行号',12.25,L)
 with gr('验收照及视觉区域'):
  box(294,145,327,174,'F2F7FB',BB,1,4,'验收照片示意')
  icon(306,156,'pic',B,18)
  tx(331,151,199,26,'I1　验收照（示意）',13.3,N,True,'l')
  line(306,293,609,293,'CFDFE7',1)
  machine(373,181,.91,True,'A17',True)
  machine(539,181,.91,False,'B08',False)
  box(340,218,66,52,None,G,1.35,4,'机身区域 R1',True)
  path([(396,243),(420,243),(420,218),(445,218)],O,1.3,False)
  circle(396,243,4,O)
  tx(426,192,61,23,'铭牌 L1',11.8,O,True)
  tx(317,293,111,24,'机身 R1',12.4,G,True)
  tx(482,293,114,24,'机身 R2',12.4,B,True)
  ar(457,322,457,341,G)
  lbl(294,346,327,35,'用编号定位铭牌，再检查它属于哪台机身',GT,G,13.4)
  tx(294,387,327,30,'局部区域保留细节，全图保留空间关系',12.25,L)
 arrow(267,222,21,15,G);arrow(625,222,21,15,G)
 with gr('证据记录与出处'):
  table(652,145,280,168,[['主体','关系','取值','出处'],['A17','重量','20 kg','T1 行 1'],['L1','编号','A17','I1 铭牌'],['R1','颜色','红色','I1 机身'],['R2','颜色','蓝色','I1 机身']],[.87,.89,1,1.22],G,12.75,12.5,{(1,0):G,(2,2):G,(3,2):R,(4,2):B})
  tx(651,322,281,24,'待核验的对应关系',12.4,O,True,'l')
  lbl(652,351,63,29,'L1',OT,O,13.4,True,'E0AF79')
  connector_label(717,866,366,'属于哪台机身？',O,True,11.6)
  lbl(869,351,63,29,'R1？',OT,O,13.4,True,'E0AF79')
  tx(651,387,281,30,'保留批次、时间和原图坐标',12.25,L)
 with gr('统一表示方法'):
  line(28,424,931,424,GB,1)
 stripe(442,'阶段输出','用“主体、关系、取值”统一表示图文片段，再附上出处与适用范围。',G,GT,49,fs=15.35)

def page3():
 head(3,'阶段 1 至 2　建图与核验',G)
 with gr('建边原则'):
  tx(28,54,915,36,[('同一记录内按',N,True),('行列与区域归属',G,True),('建边，跨记录按',N,True),('编号与事件',B,True),('提出候选对应，再核对适用范围。',N,True)],15.4,N,True,'l')
 with gr('证据图及边的类型'):
  box(28,98,904,167,'F7FAFC','BBCEDE',1,5)
  tx(44,102,570,28,'称重记录与验收照的候选证据图',14.4,N,True,'l')
  line(657,116,696,116,G,1.65,True)
  tx(701,104,65,24,'已核验',11.6,G,True,'l')
  line(773,116,812,116,O,1.5,True,True)
  tx(817,104,101,24,'待核验',11.6,O,True,'l')
  with gr('T1 称重记录中的结构关系'):
   box(43,137,267,106,GT,GB,.9,5)
   icon(55,146,'txt',O,16)
   tx(77,141,214,24,'T1　称重记录',12.6,G,True,'l')
   lbl(56,182,76,39,'20 kg',X,G,14.4,True,GB)
   connector_label(134,214,202,'同一行',G,False,11.3)
   lbl(218,182,77,39,'A17',G,X,14.8)
  with gr('I1 验收照里的对象和属性'):
   box(441,137,473,106,BT,BB,.9,5)
   icon(454,146,'pic',B,16)
   tx(479,141,400,24,'I1　验收照',12.6,B,True,'l')
   lbl(454,182,105,39,'铭牌 L1 · A17',X,B,13.2,True,BB)
   connector_label(561,635,202,'属于？',O,True,11.5)
   lbl(638,182,90,39,'机身 R1',X,B,13.8,True,BB)
   connector_label(731,816,202,'机身主色',G,False,11.4)
   lbl(819,182,80,39,'红色',RT,R,14.3,True,'E9B8B3')
  connector_label(297,451,202,'编号相同',O,True,12.45)
  tx(309,205,132,26,'批次一致吗？',11.6,L)
 with gr('核验依据'):
  htitle(28,280,368,1,'如何核验候选关系？',G)
  for j,(hd,sub) in enumerate([('编号','核对同一批次中编号是否唯一。'),('归属','回看原图，核对铭牌安装位置。'),('范围','归属不明时保留候选，暂不采信。')]):
   yy=320+j*38
   lbl(30,yy,59,28,hd,GT,G,12.9)
   tx(98,yy-1,300,29,sub,12.65,N,False,'l')
 line(404,283,404,431,K,1.1)
 with gr('铭牌交换对照'):
  htitle(423,280,503,2,'只改变铭牌位置，答案会怎样变化？',B,15.15)
  for j in range(2):
   x=425+264*j
   box(x,317,243,114,'F3F8FC',BB,.9,4)
   tx(x+6,320,231,23,['场景一　A17 在左侧','场景二　A17 在右侧'][j],12.5,B,True)
   machine(x+44,346,.64,True,['A17','B08'][j],not j)
   machine(x+115,346,.64,False,['B08','A17'][j],j)
   tx(x+151,351,85,23,'A17 机身',11.8,N)
   lbl(x+155,378,76,30,['红色','蓝色'][j],['D24840','2579B1'][j],X,13.9)
  arrow(672,368,15,13,B)
 stripe(450,'建边规则','同名、相邻或语义相似可用于发现候选。核实对象与归属后，才能组合证据。',G,GT,48,fs=14.6)

def page4():
 head(4,'阶段 2　证据关系判定与准入',B)
 question('我的面试在哪一层？出电梯后往哪边走？','同一次面试 · 同一位考生',B)
 with gr('两份记忆和局部冲突'):
  box(28,98,904,110,W,'BBD4E5',1,4)
  box(43,109,342,87,X,BB,1,4)
  icon(57,120,'pic',B,19)
  tx(84,113,241,29,'准考证截图',14,B,True,'l')
  tx(269,114,101,27,'考号 C17',11.8,L,False,'r')
  line(55,145,371,145,BB,.8)
  tx(56,152,99,35,'北馆 3 层',14.9,N,True)
  tx(163,152,75,35,'B 组',14.9,N,True)
  lbl(254,153,113,32,'上午场',RT,R,14.1)
  tx(395,113,170,28,'只在时段上冲突',13.6,R,True)
  line(385,169,576,169,'C97C76',1.1,False,True)
  circle(480,169,34,RT,'DB9994',1)
  tx(458,146,44,42,'≠',22.7,R,True)
  box(575,109,341,87,X,'E2C9AA',1,4)
  icon(590,120,'txt',O,19)
  tx(614,113,182,29,'面试通知原文',14,O,True,'l')
  tx(796,114,105,27,'考号 C17',11.8,L,False,'r')
  line(589,145,901,145,'E2C9AA',.8)
  lbl(591,153,113,32,'下午场',OT,O,14.1)
  tx(714,152,70,35,'B 组',14.9,N,True)
  tx(794,152,109,35,'北馆 3 层',14.9,N,True)
 with gr('真实冲突识别'):
  htitle(28,223,262,1,'是否真的冲突？',B)
  for i,s in enumerate(['同一考生、同一次面试','两份记录都说明开场时段','该考生只能参加其中一场']):
   yy=263+34*i
   tick(40,yy+11,T,14)
   tx(54,yy-2,228,25,s,12.25,N,False,'l')
  lbl(28,370,253,40,'只需裁定哪个时段有效',BT,B,13.05)
 arrow(285,314,18,15,B)
 with gr('采信与未决分支'):
  htitle(312,223,311,2,'冲突时应该采信谁？',B)
  tx(314,258,301,26,'查发布者、适用对象和生效说明',12.5,N,True,'l')
  lbl(311,293,300,41,'会务组确认已改到下午',BT,B,13.7,True,BB)
  lbl(311,357,300,41,'没有依据判明哪一版生效',OT,O,13.7,True,'E5C6A2')
  tx(312,400,297,23,'仅凭上传时间无法判断哪一版生效',11.45,L)
 ar(613,314,653,314,B,1.5)
 ar(613,377,653,377,O,1.5)
 with gr('限制争议范围'):
  htitle(654,223,283,3,'无法裁定时还能用什么？',B)
  tx(656,258,275,26,'楼层和组别都有一致依据',12.5,N,True,'l')
  box(656,288,276,51,GT,GB,.9,4)
  tx(661,290,266,23,'采用下午场，排除旧时段',13.1,G,True)
  tx(661,312,266,23,'保留北馆 3 层和 B 组',12.15,N)
  box(656,352,276,51,OT,'E5C6A2',.9,4)
  tx(661,354,266,23,'保留楼层和组别，时段待定',12.9,O,True)
  tx(661,376,266,23,'只能按不同时段说明方向',12.15,N)
 with gr('准入动作'):
  line(28,435,932,435,BB,.9)
  tx(28,446,113,47,'准入结果',14.2,B,True,'l')
  tx(113,444,819,27,[('正向准入',G,True),('　楼层、组别及已核实的时段',N,False),('      拒绝准入',R,True),('　已失效的时段',N,False)],13.5,N,True,'l')
  tx(113,473,817,27,[('反证准入',B,True),('　若问题仍以“上午面试”为前提，用已生效的更正通知纠正这一前提。',N,False)],13.45,N,True,'l')

def page5():
 head(5,'阶段 3　组合证据与限定回答',T)
 question('我去面试，出电梯后往哪边走？','已确认参加 B 组下午场',T)
 with gr('关系识别规则'):
  box(28,98,904,48,'F0F7FA','C3DEE8',.95,4)
  tx(41,101,134,41,'先判断协作关系',14.3,N,True,'l')
  line(177,108,177,136,'9EBFCE',1)
  tx(187,102,337,39,[('多个条件须同时满足',N,False),('　→　互补协作',G,True)],13.75)
  line(529,108,529,136,'9EBFCE',1)
  tx(534,102,390,39,[('后一步需要前一步的结果',N,False),('　→　链式协作',B,True)],13.75)
 with gr('导向牌和跨行误用'):
  htitle(28,163,315,1,'按场次拆分导向牌',T)
  tx(29,193,315,25,'四条指引，分属左右两栏',12.8,L,True,'l')
  signage(28,224,313,104,True,True,True)
  line(107,261,134,261,'FFA393',2.1,lab='误配线索一')
  line(146,312,175,312,'FFA393',2.1,lab='误配线索二')
  tick(39,354,R,16,True)
  tx(55,340,293,27,'误用左栏会得出“向左”',13.1,R,True,'l')
  tx(29,369,314,24,'第 1 项有 B 组，第 2 项有下午。',12.3,N,False,'l')
  tx(29,393,314,24,'两个条件分属不同场次，不能合用。',12.3,N,False,'l')
 line(353,163,353,419,K,1.1,False,True)
 with gr('互补协作与场次交集'):
  htitle(366,163,298,2,'互补协作　按场次求交集',G,14.85)
  tx(367,194,283,24,'两项条件须落在同一条指引上',12.6,L,False,'l')
  for idx,(hd,ids) in enumerate([('组别为 B',[1,4]),('时段为下午',[2,4])]):
   yy=227+idx*53
   box(366,yy,245,39,GT,GB,.9,4)
   tx(373,yy,128,39,hd,13.5,N,True)
   for j,nm in enumerate(ids):
    num(525+j*52,yy+19.5,nm,G if nm==4 else 'D1E6DA',23,13.3,X if nm==4 else G)
  path([(612,246),(633,246),(633,300),(612,300)],G,1.55,False)
  path([(633,300),(633,340),(509,340),(509,353)],G,1.5,True)
  circle(633,300,4.6,G)
  lbl(378,355,262,37,'只剩第 4 项　B 组下午场',G,X,13.55)
  tx(373,395,277,25,'用第 4 项定位对应的箭头',11.9,L)
 line(662,163,662,419,K,1.05,False,True)
 with gr('链式协作与方向推理'):
  htitle(674,163,260,3,'链式协作　沿关系找方向',B,14.2)
  tx(679,194,255,24,'先确定所在分栏，再读取箭头',12.25,L,False,'l')
  lbl(685,227,239,38,'第 4 项　B 组下午场',BT,B,13.3,True,BB)
  ar(805,265,805,284,B)
  lbl(685,287,239,38,'该场次位于右栏',BT,B,13.35,True,BB)
  ar(805,325,805,344,B)
  box(685,347,239,45,B,None,0,5)
  tx(693,347,175,45,'右栏箭头指向右侧',13.45,X,True)
  arrow(870,359,37,20,X)
  tx(679,396,251,24,'每一步都保留对应的图像区域',11.9,L)
 with gr('逐项核验证据充分性'):
  line(28,432,932,432,TB,1)
  tx(29,446,130,45,'充分性核验',14.5,T,True,'l')
  tick(162,454,G,15)
  tx(178,441,741,25,[('时段已确认',G,True),('　你参加 B 组下午场，出电梯后向右走。',N,True)],13.55,N,True,'l')
  circle(162,485,15,O)
  tx(155.5,476,13,17,'?',11.3,X,True)
  tx(178,471,742,27,[('时段仍有争议',O,True),('　B 组上午场向左，下午场向右，需先确认时段。',N,False)],13.55,N,False,'l')

for i in range(1,len(plan)+1):
 fun=globals().get('page'+str(i))
 if fun:fun()
for page in ppt.slides:
 for el in page._element.xpath('.//a:effectRef'):el.set('idx','0')
print('font adjustments',report)
ppt.save(root/'deck.pptx')
