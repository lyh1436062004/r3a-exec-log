"""Generate the editable A2 roadmap. Run with python-pptx 1.x."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE as Kind, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent
STEM = 'A2_检索后文本记忆准入技术路线图_事实级'
NAVY,INK,WHITE = '132F44','142F43','FFFFFF'
AX,GRAY,QUIET = '245674','435969','647E8B'
G,B,T = '246D50','185C91','006D70'
G0,G1,G2,GL='F0F7F1','E1F2E6','CFEBD9','B5D9C3'
B0,B1,B2,BL='F0F6FC','E0EEFA','CDE5F8','B0D3EB'
T0,T1,T2,TL='EDF8F8','DDF3F4','C9EBEC','A2D5D7'
FONT='Microsoft YaHei'
p=Presentation()
p.slide_width=Pt(1200)
p.slide_height=Pt(775)
p.core_properties.title='A2 检索后文本记忆准入方法'
p.core_properties.subject='异构记忆的统一表示、事实级准入与证据充分性核验'
p.core_properties.author='A2'
s=p.slides.add_slide(p.slide_layouts[6])
s.background.fill.solid()
s.background.fill.fore_color.rgb=RGBColor.from_string(WHITE)
rgb=RGBColor.from_string

def prop(tag,**attrs):
    e=OxmlElement('a:'+tag)
    for k,v in attrs.items():
        e.set(k,str(v))
    return e

def group(label,objects):
    g=s.shapes.add_group_shape(objects)
    g.name=label
    return g

def block(n,x,y,w,h,fill=None,stroke=None,kind=Kind.ROUNDED_RECTANGLE,dash=False):
    a=s.shapes.add_shape(kind,Pt(x),Pt(y),Pt(w),Pt(h))
    a.name=n
    if fill:
        a.fill.solid()
        a.fill.fore_color.rgb=rgb(fill)
    else:
        a.fill.background()
    if stroke:
        a.line.color.rgb=rgb(stroke)
        a.line.width=Pt(1.75)
        if dash:
            a._element.spPr.get_or_add_ln().append(prop('prstDash',val='dash'))
    else:
        a.line.fill.background()
    if kind==Kind.ROUNDED_RECTANGLE:
        a.adjustments[0]=min(.16,5/min(w,h))
    a.shadow.inherit=False
    return a

def write(a,st,size,color=INK,bold=False,align='c',font=FONT):
    tf=a.text_frame
    tf.word_wrap=False
    tf.auto_size=MSO_AUTO_SIZE.NONE
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=Pt(0)
    tf.vertical_anchor=MSO_ANCHOR.MIDDLE
    for i,line in enumerate(st.split('\n')):
        para=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        para.alignment={'c':PP_ALIGN.CENTER,'l':PP_ALIGN.LEFT,'r':PP_ALIGN.RIGHT}[align]
        para.line_spacing=1
        para.space_before=para.space_after=Pt(0)
        run=para.add_run()
        run.text=line
        run.font.name=font
        run.font.bold=bold
        run.font.size=Pt(size)
        run.font.color.rgb=rgb(color)
        rp=run._r.get_or_add_rPr()
        rp.set('lang','zh-CN')
        rp.set('altLang','en-US')
        rp.append(prop('ea',typeface=FONT))
        rp.append(prop('cs',typeface=font))
    return a

def txt(n,st,x,y,w,h,size=16,c=INK,bold=False,align='c'):
    a=s.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h))
    a.name=n
    return write(a,st,size,c,bold,align)

def label(n,st,x,y,w,h,fill,c,size=16,bold=True,kind=Kind.ROUNDED_RECTANGLE):
    return write(block(n,x,y,w,h,fill,kind=kind),st,size,c,bold)

def line(n,x,y,X,Y,c=AX,weight=1.55,arrow=False):
    a=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x),Pt(y),Pt(X),Pt(Y))
    a.name=n
    a.line.color.rgb=rgb(c)
    a.line.width=Pt(weight)
    a.shadow.inherit=False
    if arrow:
        a._element.spPr.get_or_add_ln().append(prop('tailEnd',type='triangle',w='med',len='med'))
    return a

def arrow(n,x,y,X,Y,c=AX,weight=1.8):
    return line(n,x,y,X,Y,c,weight,True)

def node(n,x,y,w,h,head,detail,bg,fg,fs=17,ds=14):
    return group(n,[block(n+'底色',x,y,w,h,bg),
        txt(n+'标题',head,x+2,y+(h-51)/2,w-4,27,fs,fg,True),
        txt(n+'说明',detail,x+2,y+(h-51)/2+26,w-4,25,ds,INK)])

def panel(i,x,x2,title,method,color,tint):
    y=75
    w=x2-x
    block(title+'虚线框',x,y,w,471,None,color,Kind.RECTANGLE,True)
    group(title+'模块标题',[
        label('阶段编号 '+str(i),str(i),x+14,89,30,30,color,WHITE,19,True,Kind.OVAL),
        txt('阶段名称 '+str(i),title,x+52,86,w-59,35,20.4,color,True,'l'),
        txt('执行方式 '+str(i),method,x+14,120,w-28,26,14.1,GRAY,False,'l')])
    line(title+'输出分隔',x+15,491,x2-15,491,tint,1.05)

group('图题',[
    txt('方法名称','A2 检索后文本记忆准入方法',14,1,760,48,30.5,NAVY,True,'l'),
    txt('插件位置','固定检索结果   ·   回答生成前',775,6,411,39,18.5,AX,False,'r'),
    line('页眉横线',13,55,1187,55,AX,1.9)])
panel(0,14,354,'异构记忆的统一表示','程序映射字段，LLM 提取文本中的事实',G,GL)
panel(1,380,777,'证据关系判定与动作准入','LLM 判定关系，程序逐条决定事实能否准入',B,BL)
panel(2,803,1186,'证据充分性核验','纯程序联合核验已准入的事实',T,TL)
for ix,left in enumerate((354,777)):
    arrow('模块间传递 '+str(ix),left+3,104,left+23,104,AX,2.1)

# The complete path bypasses fallback. Both routes retain source and validity metadata.
node('一级解析',28,156,312,66,'一级　结构化解析','映射已有字段，提取主体、属性与取值',G0,G,17.5,14.1)
arrow('字段齐全时直接输出',67,222,67,365,G)
label('直接解析条件','信息\n完整',32,268,70,54,WHITE,G,14,False,Kind.RECTANGLE)
arrow('触发原文回溯',227,222,227,267,G)
txt('回溯条件','字段缺失或格式未知',94,231,124,25,13.2,G)
node('二级回溯',109,267,231,72,'二级　原始上下文回溯','回查原文，补全缺失信息',G1,G,16.6,14.1)
arrow('回溯后统一表示',227,339,227,365,G)
group('统一事实表示',[
    block('事实表示底色',28,365,312,111,G2),
    txt('结构标题','统一事实表示',36,372,296,29,17.7,G,True),
    txt('核心事实字段','主体　｜　属性　｜　取值',34,402,300,29,16.1,INK,True),
    txt('保留上下文','保留时间、适用条件和原文编号',33,435,302,26,14.5,INK)])
txt('第一模块输出','输出可追溯的事实集合',24,499,320,36,16.5,G,True)

# All three tests are binary. Only eligible facts reach premise checking.
for index,(y,st,detail) in enumerate([(156,'相关性判断','与问题前提或所问内容有关吗？'),
                                       (242,'有效性判断','在所问时间和情境下有效吗？')]):
    node('事实判断 '+str(index+1),395,y,209,53,st,detail,[B0,B1][index],B,16.6,13.5)
    arrow('进入下一层 '+str(index+1),499.5,y+53,499.5,y+86,B)
    txt('条件 '+str(index+1),['有关','有效'][index],511,y+54,68,29,14.1,B,True,'l')
    line('拒绝路径 '+str(index+1),604,y+26.5,658,y+26.5,QUIET,1.45)
    txt('拒绝条件 '+str(index+1),['无关','失效'][index],607,y+1,48,23,13.6,GRAY)
line('汇合拒绝路径',658,182.5,658,268.5,QUIET,1.45)
arrow('拒绝准入路径',658,225.5,675,225.5,QUIET,1.65)
label('拒绝准入','拒绝准入',675,199,88,53,'E7EDF1',GRAY,15.7)
node('前提冲突判断',395,328,368,52,'前提冲突判断','该事实是否反驳问题中的前提？',B2,B,16.6,13.7)
for x,cond,act,fg in [(483,'不反驳','正向准入',B),(674.5,'反驳','反证准入','224968')]:
    arrow(cond+'分支',x,380,x,423,fg)
    txt('前提判断 '+cond,cond,x+9,386,69,27,14.1,fg,True,'l')
    label(act,act,x-88,423,176,53,fg,WHITE,17.5)
txt('事实间关系','标注事实间的更新、继承、补充与矛盾关系',389,498,379,38,15,B,True)

# The verifier sees the whole admitted set. It does not call another model.
node('问题条件',817,156,355,58,'确定回答所需的证据','按问题类型列出要核实的前提和属性',T0,T,17,14.2)
arrow('按必要条件核验',994.5,214,994.5,232,T,1.55)
node('联合核验',817,232,355,60,'联合核验正向证据与反证','逐项检查证据是否齐全、彼此是否一致',T1,T,17,14.1)
arrow('生成对应约束',994.5,292,994.5,310,T,1.55)
for i,(evidence,rule) in enumerate([('证据充分','据实回答'),('反证足以否定前提','纠正错误前提'),
        ('仅部分结论有依据','限定回答范围'),('缺少关键证据','说明信息不足'),('证据冲突未解决','说明冲突')]):
    y=310+34*i
    group('回答约束 '+str(i+1),[
        block('约束行底色',817,y,355,30,[T0,T1][i%2]),
        txt('核验结果 '+str(i+1),evidence,820,y,153,30,14.6,T,True),
        arrow('对应回答要求',981,y+15,1009,y+15,T,1.5),
        txt('回答要求 '+str(i+1),rule,1016,y,151,30,14.8,NAVY,True)])
group('输出至原智能体',[
    txt('送回的内容','准入证据与回答约束',816,499,174,36,16,T,True),
    arrow('交给生成端',999,517,1028,517,T,1.7),
    txt('外部生成端','原智能体作答',1036,499,135,36,16,NAVY,True)])

# Worked example aligns each input record with its fact-level decision.
group('示例提问',[
    txt('示例','示例',14,557,60,37,20,NAVY,True,'l'),
    txt('提问','“周五去哪里开会？”',71,557,228,37,20,NAVY,True,'l'),
    line('示例分隔线',300,576,1186,576,'AFC6D4',1.15)])
group('两条检索记忆',[
    block('原始记忆底色',14,603,340,154,G0),
    txt('记录栏','检索到的两条记忆',25,612,318,31,17.5,G,True),
    line('输入分隔线',30,651,338,651,GL,1),
    txt('记录号一','M1',24,658,45,37,16,G,True),
    txt('记录号二','M2',24,704,45,37,16,G,True),
    txt('记录一时间','9 月 3 日',72,658,77,37,14.2,G),
    txt('记录二时间','9 月 4 日',72,704,77,37,14.2,G),
    txt('记录一原文','周五在北馆开会',161,658,184,37,15.7,INK,True,'l'),
    txt('记录二原文','改到周六，地点不变',161,704,184,37,15.7,INK,True,'l')])
demo=[block('事实级准入结果底色',380,603,397,154,B0),
      txt('事实来源','来源',388,612,58,31,15,B,True),
      txt('日期事实','会议日期',448,612,151,31,16.2,B,True),
      txt('地点事实','会议地点',606,612,165,31,16.2,B,True),
      line('事实分隔线',393,651,764,651,BL,1),
      line('属性分隔线',598,615,598,744,BL,1)]
for j,(value,action,loc,fg) in enumerate([('周五','拒绝','北馆',GRAY),('周六','反证','地点不变','224968')]):
    y=658+j*46
    demo.extend([txt('来源 '+str(j),'M'+str(j+1),388,y,58,37,16,B,True),
        txt('日期 '+value,value,454,y,57,37,15.5,INK),
        label('日期准入 '+action,action,516,y+4,61,29,'E0E8ED' if not j else 'D2E3F0',fg,14.5),
        txt('地点 '+loc,loc,606,y,83,37,15.1,INK),
        label('地点准入 '+loc,'正向',693,y+4,61,29,B2,B,14.5)])
group('同一记录的事实分别准入',demo)
group('联合核验结果与回答',[
    block('核验输出底色',803,603,383,154,T0),
    txt('核验解释','纠正会议日期，沿用原地点',812,612,365,31,17,T,True),
    line('结论分隔线',819,651,1170,651,TL,1),
    txt('最终回答','会议已改到周六，\n地点仍是北馆。',815,658,359,84,20.3,T,True)])
for ix,left in enumerate((354,777)):
    arrow('示例传递 '+str(ix),left+3,680,left+23,680,AX,2.1)

s.notes_slide.notes_text_frame.text=(
    '在检索结果固定、回答尚未生成时，A2 接收当前问题及检索到的文本记忆。三个模块可以分别消融。\n'
    '阶段 0 优先映射已有结构，保留来源和原文引用。信息不完整时回溯原始上下文，无法补全的字段保留为空。'
    '事实表示只用于本次回答，不改写记忆库。\n'
    '阶段 1 结合当前问题所指的对象、时间与适用条件，判断事实是否相关、是否有效，再判断它是否反驳问题前提。'
    '旧值在问题指定的时间范围中仍可能有效。仅把正向事实与反证送入下一步，并保留事实间关系。\n'
    '阶段 2 由程序按照问题类型和已标注的事实关系，核验每个待答属性。反证足以推翻前提时先纠正，再回答有依据的部分。'
    '若冲突未解或仍缺少必要条件，就明确告知用户。原智能体依据准入证据和回答约束生成回答。\n'
    '示例假定两条记录指向同一场会议。周六取代周五，地点不变关联到原记录的北馆。')
p.save(ROOT/(STEM+'.pptx'))
