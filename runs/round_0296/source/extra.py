"""Editable defense supplements. No external media, speaker details or raw memory records."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as Shape, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_AUTO_SIZE, MSO_ANCHOR
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
import json
root=Path(__file__).parent
p=Presentation()
p.slide_width=Pt(960)
p.slide_height=Pt(540)
p.core_properties.title='跨模态记忆对齐与协作的验证思路'
p.core_properties.author='Research'
p.core_properties.last_modified_by='Research'
navy='102F4E'
ink='203B53'
blue='085C9D'
teal='026F6D'
green='19704F'
grey='455E73'
light='EEF5FC'
pale='E6F6F2'
linec='BDD1E0'
orange='AC4915'
rust='C64938'
cyan='2178B8'
white='FFFFFF'
def rgb(c):
    return RGBColor.from_string(c)
def rect(s,x,y,w,h,c,edge=None,ln=1,kind=Shape.RECTANGLE,name='底纹'):
    a=s.shapes.add_shape(kind,Pt(x),Pt(y),Pt(w),Pt(h))
    a.name=name
    if c:
        a.fill.solid()
        a.fill.fore_color.rgb=rgb(c)
    else:
        a.fill.background()
    if edge:
        a.line.color.rgb=rgb(edge)
        a.line.width=Pt(ln)
    else:
        a.line.fill.background()
    a.shadow.inherit=False
    return a
def text(s,x,y,w,h,v,f=16,c=ink,b=False,align='l',name=None):
    sh=s.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h))
    sh.name=name or str(v)[:28]
    tx=sh.text_frame
    tx.margin_left=tx.margin_top=tx.margin_right=tx.margin_bottom=0
    tx.auto_size=MSO_AUTO_SIZE.NONE
    tx.vertical_anchor=MSO_ANCHOR.MIDDLE
    tx.word_wrap=False
    for j,t in enumerate(str(v).split('\n')):
        para=tx.add_paragraph() if j else tx.paragraphs[0]
        para.alignment={'c':PP_ALIGN.CENTER,'l':PP_ALIGN.LEFT,'r':PP_ALIGN.RIGHT}[align]
        para.space_before=Pt(0);para.space_after=Pt(0)
        para.line_spacing=Pt(f*1.33)
        rr=para.add_run();rr.text=t;rr.font.size=Pt(f)
        rr.font.bold=b;rr.font.color.rgb=rgb(c)
        rr.font.name='Microsoft YaHei'
        rp=rr._r.get_or_add_rPr()
        ea=OxmlElement('a:ea');ea.set('typeface','微软雅黑');rp.append(ea)
        rp.set('lang','zh-CN')
    return sh
def arrow(s,x,y,xx,yy,c,width=2.8):
    con=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x),Pt(y),Pt(xx),Pt(yy))
    con.name='标牌指向'
    con.line.width=Pt(width)
    con.line.color.rgb=rgb(c)
    tmp=con._element.spPr.find(qn('a:ln'))
    ed=OxmlElement('a:tailEnd');ed.set('type','triangle');ed.set('w','med');ed.set('len','med');tmp.append(ed)
def slide(n,section,title,note):
    s=p.slides.add_slide(p.slide_layouts[6])
    rect(s,0,0,960,7,blue,name='上边线')
    rect(s,0,0,184,7,teal)
    text(s,35,15,655,25,section,13,blue,True)
    text(s,610,15,315,25,'答辩备查    /    '+str(n).zfill(2),12.5,grey,False,'r')
    text(s,33,43,895,43,title,25,navy,True)
    rect(s,35,93,890,1.15,linec)
    rect(s,35,492,890,0.92,linec)
    text(s,35,500,890,24,note,11.7,grey)
    return s
def bag(s,x,y,c):
    rect(s,x-13,y-11,26,16,None,c,3,Shape.ROUNDED_RECTANGLE,'提手')
    for sign in [-1,1]:
        rect(s,x+sign*23-4,y+69,8,10,navy,kind=Shape.ROUNDED_RECTANGLE,name='滚轮')
    body=rect(s,x-39,y,78,71,c,None,1,Shape.ROUNDED_RECTANGLE,'箱体')
    body.adjustments[0]=0.11
    for sign in [-1,1]:
        rect(s,x+sign*22-2,y,4,71,'F8D3C8' if c==rust else 'B9E1F7',name='箱带')
    rect(s,x-9,y+13,18,7,white,kind=Shape.ROUNDED_RECTANGLE,name='锁扣')
    rect(s,x-11,y+43,22,2.3,white,name='外袋')
def badge(s,x,y,val):
    rect(s,x-24,y,48,28,navy,name='编号')
    text(s,x-24,y-1,48,28,str(val),16,white,True,'c')
s=slide(1,'跨模态记忆对齐    /    归属核验','两个箱子、两个编号都看清了，17 号是哪一个？','受控示例。图中只改变标牌的指向，第三幅去掉两条指向线。下方结论为预期回答。')
text(s,35,104,891,32,'历史对话说“我寄存的是 17 号箱子”。现在用户问“我的箱子是什么颜色？”',17.6,ink,True)
for i,(name,ans) in enumerate([('原图','17 号是红箱'),('交换两条指向线','17 号是蓝箱'),('去掉两条指向线','仅凭编号无法确定颜色')]):
    x=35+301*i;mid=x+144
    rect(s,x,154,288,232,'F5F9FD',linec,.7,name='图示区域')
    text(s,x+4,158,280,29,name,15.5,navy,True,'c')
    badge(s,mid,197,17);badge(s,mid,307,18)
    bag(s,mid-82,233,rust);bag(s,mid+82,233,cyan)
    if i<2:
        d=1 if i==0 else -1
        arrow(s,mid-21*d,225,mid-52*d,241,teal)
        arrow(s,mid+21*d,307,mid+52*d,294,teal)
    rect(s,x,346,288,40,pale if i<2 else 'FCF1E6')
    text(s,x+3,347,282,37,ans,16.5,teal if i<2 else orange,True,'c')
text(s,35,401,144,30,'可以直接复用',16,blue,True)
text(s,182,401,742,30,'能保留编号与箱子对应关系的视觉定位器或图像转写方法。',16.2)
text(s,35,442,144,30,'还需检验',16,teal,True)
text(s,182,442,742,30,'指向改变时，答案能否改变？指向缺失时，能否保留编号、暂不判断颜色？',16.2)
s.notes_slide.notes_text_frame.text='这是控制变量的示例，未运行模型。三个版本都有两个箱子、两种颜色和两个编号，标牌位置也不变。要回答历史对话中的问题，需要核实编号指向哪一个箱子。能保留这种关系的结构化转写可以直接复用。我将比较已有定位、结构化转写和追加视觉核验，检查是否还有额外收益。另设历史事件变化而图像不变的对照，把跨轮消歧和视觉归属的作用分开。'
s=slide(2,'跨模态记忆协作    /    联合条件核验','已知 17 号是红箱，下午领取应该走哪边？','受控示例。已给定正确的箱子颜色，以独立检验协作。更改和撤销分别以原记录为起点。')
text(s,35,104,890,35,'取件通知说“请在下午领取”。现场指引按箱子颜色和时段分流。',17.5,ink,True)
for i,(title,col,slots) in enumerate([('左侧通道',navy,[('红箱','上午'),('蓝箱','下午')]),('右侧通道',teal,[('蓝箱','上午'),('红箱','下午')])]):
    x=35+i*218
    rect(s,x,160,213,43,col)
    rect(s,x+23 if i==0 else x+154,171,35,19,white,kind=Shape.LEFT_ARROW if i==0 else Shape.RIGHT_ARROW,name='方向箭头')
    text(s,x+25 if i==0 else x-10,161,200,39,title,16.5,white,True,'c')
    for j,(color,hour) in enumerate(slots):
        yy=207+48*j
        rect(s,x,yy,213,45,pale if i==j==1 else 'EDF4F9')
        rect(s,x+22,yy+15,15,15,rust if color=='红箱' else cyan,kind=Shape.OVAL,name='颜色标识')
        text(s,x+48,yy,80,43,color,17,navy,color=='红箱')
        text(s,x+123,yy,75,43,hour,17,navy,hour=='下午')
        if i==j==1:rect(s,x,yy,213,45,None,teal,1.9,name='同时符合两个条件')
text(s,492,155,433,35,'左边有红箱，也有下午。',18,navy,True)
text(s,492,193,432,57,'但在左侧，红箱只能上午领，\n下午只能领蓝箱。',16.1,ink)
text(s,492,257,432,43,'只有右侧同一条指引同时满足两个条件。',16.7,teal,True)
rect(s,35,321,890,1,linec)
for i,(state,color,period,direction) in enumerate([('原通知','红箱','下午','向右'),('改为上午领取','红箱','上午','向左'),('只撤销原时段，新时段待定','红箱','待定','暂不能确定')]):
    y=361+34*i
    if i%2==0:rect(s,35,y,890,33,'F1F6FA')
    text(s,45,y,353,32,state,15,ink)
    for ix,(x,val) in enumerate([(399,color),(558,period),(736,direction)]):
        text(s,x,y,163,32,val,15.2,green if ix==0 else (teal if i<2 else orange),True,'c')
for x,w,l in [(45,350,'通知内容'),(399,163,'箱子颜色'),(558,163,'领取时段'),(736,163,'通道方向')]:
    text(s,x,325,w,35,l,14,blue,True,'l' if x<100 else 'c')
s.notes_slide.notes_text_frame.text='先给出正确的红箱归属，单独考察协作。左边两个条件分属两条规则。只有右边存在一条规则，同时满足红箱和下午。改时段后，方向应该联动改变。仅撤销时段，则只说红箱，时段和方向暂时不能确定。标准表格连接和条件求交能做对结构完整的例子，它们会作为对照。拟研究分散记忆存在局部变化、指代不明时，哪些中间对象和适用条件仍可用于后续推理。'
agg=json.loads((root/'text_check.json').read_text(encoding='utf-8'))['all']
m=agg['methods'];t=agg['pairs']['no_admission_to_calibrated']['transitions']
assert [t[k] for k in ('H-C','C-H','H-O','O-H')]==[17,17,11,3]
s=slide(3,'前期文本验证    /    对照与局限','幻觉少了多少？其中多少变成了正确回答？','2026 年 12 月 15 日历史配对记录。按自动证据审计筛选，含 302 道开发题。结果仅用于前期文本分析。')
text(s,35,103,890,32,'HaluMem-Medium    同一批 1,368 道文本题，必要证据均被自动标为受支持。',16.5,ink,True)
rect(s,35,147,890,37,blue)
for x,w,txt in [(47,365,'回答条件'),(427,150,'正确'),(589,150,'幻觉'),(755,159,'漏答')]:
    text(s,x,148,w,35,txt,15.6,white,True,'l' if x==47 else 'c')
for i,(label,key) in enumerate([('直接作答','direct'),('保留整理与问法指令，关闭准入','no_admission'),('前期完整方案','calibrated')]):
    y=185+i*38
    rect(s,35,y,890,37.5,light if i==0 else ('F6F9FB' if i==1 else pale))
    text(s,47,y,370,36,label,15.1,navy,True)
    for x,w,k in [(427,150,'C'),(589,150,'H'),(755,159,'O')]:
        text(s,x,y,w,36,f"{m[key]['counts'][k]:,}  ({m[key]['pct'][k]:.2f}%)",14.3,ink,False,'c')
text(s,35,301,890,29,'与直答相比，整套方案少了 161 题幻觉，多答对 142 题，也多漏答 19 题。',16.4,blue,True)
text(s,35,329,890,25,'直答的 265 题幻觉中，155 题变正确，32 题变漏答，78 题仍为幻觉。另有 26 题新增幻觉。',14.6)
text(s,35,361,890,29,'与关闭准入相比，完整方案少了 8 题幻觉，少答对 19 题，多漏答 27 题。',16.4,navy,True)
text(s,35,390,890,26,'其中 17 题从幻觉变正确，17 题从正确变幻觉。另有 11 题从幻觉变漏答，3 题从漏答变幻觉。',14.6)
rect(s,35,430,890,45,pale)
text(s,48,430,862,43,'后续需在相近作答覆盖率下检验，逐项核验能否减少幻觉，并保留原本能答对的内容。',15.6,teal,True)
s.notes_slide.notes_text_frame.text='本页为历史文本子集的描述性复算。原有 265 题幻觉中，155 题变为正确、32 题变为漏答，另有 26 题新增幻觉。直答和完整方案之间还改变了证据整理与作答指令。关闭准入保留了按问法的指令、原始归属和时间视图，移除了矩阵提示、支持核验、证据限制和计数拦截。两种方案间还有 24 题从正确变漏答，5 题从漏答变正确。减少幻觉未能带来相对这一强对照的净正确增益。开发题之外的 1,066 道复核题中，直接作答、关闭准入和完整方案分别有 212、90、84 题幻觉，48、46、66 题漏答。这里只对该轮开发隔离，不能当作外部独立测试。本页没有多模态实验或新框架独立增益的结论。'
p.save(root/'extra.pptx')
