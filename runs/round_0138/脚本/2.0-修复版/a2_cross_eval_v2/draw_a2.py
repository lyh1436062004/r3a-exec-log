"""Build an original, fully editable WPS/PowerPoint diagram using the supplied deck's visual conventions."""
from engine import OUT,load,check,Path
from frozen import decide
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE as Shape, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn

W,H=1200,775
WHITE='FFFFFF'
INK='142C3D'
NAVY='132F44'
AX='245674'
FOG='E2EBF1'
BLUE='185C91'
TEAL='006D70'
GREEN='266C4F'
PALE={'g':('F0F7F1','E0F1E4','CFEBD9','B6E1C9'), 'b':('F0F6FC','E0EEFA','CDE5F8','B5D9F4'),
      't':('EDF8F8','DDF3F4','C9EBEC','AFE2E4')}
COL={'g':GREEN,'b':BLUE,'t':TEAL}
FONT='Microsoft YaHei'
def rgb(c):return RGBColor.from_string(c)
def prop(tag,**attrs):
    e=OxmlElement('a:'+tag)
    for k,v in attrs.items():e.set(k,str(v))
    return e

def rect(s,name,x,y,w,h,color,line=None,size=1.4,dash=False,shape=Shape.RECTANGLE):
    sh=s.shapes.add_shape(shape,Pt(x),Pt(y),Pt(w),Pt(h))
    sh.name=name
    if color:
        sh.fill.solid();sh.fill.fore_color.rgb=rgb(color)
    else:sh.fill.background()
    if line:
        sh.line.color.rgb=rgb(line);sh.line.width=Pt(size)
        if dash:
            ln=sh._element.spPr.get_or_add_ln()
            for old in ln.findall(qn('a:prstDash')):ln.remove(old)
            ln.append(prop('prstDash',val='dash'))
    else:sh.line.fill.background()
    if shape==Shape.ROUNDED_RECTANGLE:sh.adjustments[0]=.064
    sh.shadow.inherit=False
    return sh

def text(s,name,content,x,y,w,h,size,color=INK,bold=False,align='c',font=FONT):
    sh=s.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h))
    sh.name=name
    tf=sh.text_frame
    tf.word_wrap=False;tf.auto_size=MSO_AUTO_SIZE.NONE
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    tf.vertical_anchor=MSO_ANCHOR.MIDDLE
    for n,line in enumerate(content.split('\n')):
        p=tf.paragraphs[0] if not n else tf.add_paragraph()
        p.alignment={'c':PP_ALIGN.CENTER,'l':PP_ALIGN.LEFT,'r':PP_ALIGN.RIGHT}[align]
        p.space_before=Pt(0);p.space_after=Pt(0);p.line_spacing=1.0
        run=p.add_run();run.text=line
        run.font.name=font;run.font.size=Pt(size);run.font.bold=bold;run.font.color.rgb=rgb(color)
        rp=run._r.get_or_add_rPr();rp.set('lang','zh-CN');rp.set('altLang','en-US')
        rp.append(prop('ea',typeface=FONT));rp.append(prop('cs',typeface=font))
    return sh

def segment(s,name,x,y,x2,y2,color=AX,weight=1.65,arrow=False):
    ln=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x),Pt(y),Pt(x2),Pt(y2))
    ln.name=name;ln.line.color.rgb=rgb(color);ln.line.width=Pt(weight)
    ln.shadow.inherit=False
    if arrow:ln._element.spPr.get_or_add_ln().append(prop('tailEnd',type='triangle',w='med',len='med'))
    return ln

def header(s,title,right):
    text(s,'图题',title,13,4,830,43,30.5,NAVY,True,'l')
    text(s,'研究边界',right,805,7,381,39,19.6,AX,False,'r')
    segment(s,'标题分隔线',13,55,1187,55,AX,2.1)

def panel(s,x,y,w,h,key,num,title):
    C=COL[key]
    rect(s,title+'范围',x,y,w,h,None,C,1.95,True)
    rect(s,title+'序号圆形',x+15,y+14,32,32,C,shape=Shape.OVAL)
    text(s,title+'序号',str(num),x+15,y+12.4,32,33,21,WHITE,True)
    text(s,title+'标题',title,x+57,y+9,w-68,41,24.2,C,True,'l')

def chips(s,x,y,w,key,values,dy=49,priority=None):
    gap=9;a=(w-2*gap)/3
    for j,v in enumerate(values):
        i,k=divmod(j,3)
        left=x+k*(a+gap)
        top=y+i*dy
        fill=PALE[key][i+1] if priority is None else (COL[key] if j in priority else PALE[key][1])
        ink=WHITE if priority and j in priority else COL[key]
        rect(s,v+'色块',left,top,a,dy-7,fill,shape=Shape.ROUNDED_RECTANGLE)
        text(s,v+'标签',v,left,top-1,a,dy-6,19.5,ink,True)

def note(s,content):
    s.notes_slide.notes_text_frame.text=content

def route(pr):
    s=pr.slides.add_slide(pr.slide_layouts[6])
    header(s,'A2 检索后文本记忆准入方法','固定检索结果　·　回答生成前')
    panel(s,14,76,551,235,'g',1,'估计证据关系')
    text(s,'输入说明','将当前问题与每条记忆对齐，保留原文、编号和时间',31,130,518,32,18.8,INK,False,'l')
    chips(s,31,173,517,'g',['支持','反驳','已被取代','当前有效','错绑','证据不足'])
    text(s,'关系估计结果','输出六类关系的概率，标记适用条件与风险',27,268,525,34,18.4,GREEN,False)
    panel(s,609,76,577,235,'b',2,'比较六种动作的期望代价')
    text(s,'期望代价解释','权衡误用与漏用的代价，再检查适用条件和时间',626,130,545,32,18.5,INK,False,'l')
    chips(s,626,173,543,'b',['优先采信','原样保留','降权','限定使用','反驳前提','阻断使用'],priority={0,1,4})
    text(s,'动作约束','深蓝三类优先核验，其余记录仍可补充证据',620,268,555,34,18.2,BLUE)
    segment(s,'从关系概率到代价',570,196,604,196,AX,2.55,True)
    segment(s,'从动作标记到证据核验',675,315,675,343,AX,2.55,True)
    panel(s,14,348,732,263,'b',3,'按问题核验必要证据')
    text(s,'核验原则','回查原文和编号',489,361,238,34,18.4,BLUE,False,'r')
    cards=[('事实与更新','对齐人物、事件和属性','区分新旧值与矛盾说法'),
           ('计数与时间差','合并重复提及的事项','核实范围与起止日期'),
           ('建议与对话回顾','区分用户陈述与建议','核对发言者和适用情境')]
    for i,(t,a,b) in enumerate(cards):
        x=29+i*237
        rect(s,t+'底色',x,410,228,131,PALE['b'][i],shape=Shape.ROUNDED_RECTANGLE)
        text(s,t+'标题',t,x+2,417,224,38,20,BLUE,True)
        text(s,t+'条件一',a,x+3,458,222,32,17.5)
        text(s,t+'条件二',b,x+3,492,222,33,17.5)
    text(s,'复核触发说明','按原文编号合并互补证据，遇到歧义时复核反证和缺失条件',27,550,706,46,18.5,AX,True)
    segment(s,'证据核验后决定交付方式',751,483,784,483,AX,2.55,True)
    panel(s,790,348,396,263,'t',4,'决定如何回答')
    outcomes=[('依据充分','据实回答'),('前提有误','指出错误并纠正'),('仅部分支持','限定结论范围'),('缺少关键证据','说明信息不足')]
    for j,(a,b) in enumerate(outcomes):
        y=410+47*j
        rect(s,a+'底色',805,y,366,40,PALE['t'][j],shape=Shape.ROUNDED_RECTANGLE)
        text(s,a+'判断条件',a,808,y,135,39,17.8,TEAL,True)
        segment(s,a+'对应方式',950,y+20,975,y+20,TEAL,1.9,True)
        text(s,a+'交付策略',b,982,y,178,39,17.9,INK,True)
    text(s,'示例标题','例　会议时间变更后，如何回答“周五去哪里开会？”',15,621,1171,45,21,NAVY,True,'l')
    rect(s,'示例原记忆底色',14,674,400,86,PALE['g'][0],shape=Shape.ROUNDED_RECTANGLE)
    text(s,'示例原记忆','9 月 3 日　周五在北馆开会\n9 月 4 日　改到周六，地点不变',26,677,376,78,18.2,GREEN,True)
    segment(s,'示例证据组合',422,717,456,717,AX,2.3,True)
    rect(s,'示例核验底色',464,674,303,86,PALE['b'][0],shape=Shape.ROUNDED_RECTANGLE)
    text(s,'示例核验结论','日期已被新记录取代\n地点仍由旧记录支持',474,677,283,78,18.9,BLUE,True)
    segment(s,'示例核验交付',775,717,809,717,AX,2.3,True)
    rect(s,'示例回答底色',817,674,369,86,PALE['t'][0],shape=Shape.ROUNDED_RECTANGLE)
    text(s,'示例答案','会议已改到周六，\n地点仍是北馆。',828,677,347,78,20,TEAL,True)
    note(s,'图中展示文本记忆准入的总体过程。不同来源按可用字段执行相应分支。画像事实使用来源与时间约束，会话计数与跨会话推理可触发分组复核，长对话按角色和问题核验。动作先提供优先级，未规定所有记录一律物理删除。示例为说明流程而编写，不计入实验。')
    return s

def matrix(pr):
    s=pr.slides.add_slide(pr.slide_layouts[6])
    header(s,'A2 如何权衡记忆误用与漏用','决策细节　·　固定代价矩阵')
    panel(s,14,76,756,488,'g',1,'按关系概率计算期望代价')
    text(s,'单元格含义','每格前后两项分别表示误用代价与漏用代价',31,131,721,34,18.6,INK,False,'l')
    g=decide.__globals__
    C=g['COST_MATRIX']
    post={'SUPPORT':.8,'INSUFFICIENT':.2}
    costs=g['expected_costs'](post)
    labels=['优先采信','原样保留','降权','限定使用','反驳前提','阻断使用']
    check([x.name for x in C]==['VOUCH','KEEP','DEMOTE','QUALIFY','REFUTE','BLOCK'],'matrix row order')
    check(tuple(g['RELATIONS'])==('SUPPORT','REFUTE','SUPERSEDED','CURRENT','MISBIND','INSUFFICIENT'),'matrix column order')
    columns=['使用动作','支持','反驳','已被取代','当前有效','错绑','证据不足']
    values=[columns]+[[label]+[f'{h:.2f}/{o:.2f}' for h,o in row] for label,row in zip(labels,C.values())]
    for i,row in enumerate(values):
        for j,val in enumerate(row):
            x,y=29+104*j,178+51*i
            cell=f'矩阵第{i+1}行第{j+1}列'
            rect(s,cell+'底色',x,y,102,49,GREEN if not i else PALE['g'][2 if not j else 0 if i%2 else 1])
            text(s,cell,val,x,y,102,48,17.1 if not j or not i else 14.7,WHITE if not i else GREEN if not j else INK,not j or not i)
    panel(s,790,76,396,488,'b',2,'比较各动作的风险')
    text(s,'例题关系分布','示例中支持概率为 80%，\n证据不足概率为 20%。',808,132,360,66,19,INK)
    scale=218/max(costs.values())
    for i,(a,val) in enumerate(costs.items()):
        y=214+50*i
        c=TEAL if val==min(costs.values()) else BLUE
        text(s,labels[i]+'示例动作',labels[i],802,y,91,38,17.5,c,val==min(costs.values()))
        rect(s,labels[i]+'背景轴',897,y+12,209,14,PALE['b'][0])
        rect(s,labels[i]+'期望代价条',897,y+12,val*scale*209/218,14,c)
        text(s,labels[i]+'数值',f'{val:.3f}',1107,y,70,38,16.8,c,True)
    text(s,'最优动作结果','原样保留的期望代价最低',808,512,360,37,18.4,TEAL,True)
    panel(s,14,586,1172,174,'t',3,'检查同一对象的时间与适用条件')
    rules=[('出现明确更新','优先核验最新版本，保留历史依据'),('时间无法区分','限制使用范围，说明未解决的分歧'),('适用条件不明','降低采信强度，核对条件原文')]
    for i,(a,b) in enumerate(rules):
        x=29+i*383
        rect(s,a+'约束底色',x,644,375,101,PALE['t'][i],shape=Shape.ROUNDED_RECTANGLE)
        text(s,a+'约束',a,x+6,651,363,34,19.5,TEAL,True)
        text(s,a+'动作',b,x+4,693,367,33,17.3,INK)
    note(s,'表格逐项读取项目固定矩阵。给定关系概率 p，计算各动作与关系的两项代价之和，再按 p 加权求和。两项权重均为 1。算例中原样保留的代价为 0.80 × 0 + 0.20 × (0.45 + 0.05) = 0.10。关系概率是示意输入。主版用优先采信、原样保留和反驳前提三个动作标出重点记录。其余三个动作不自动删除原文。BEAM 上有 709 题的生成输入受矩阵优先级影响，另 1,091 题的净减少为 127 次。整体改善还包含时间、角色与作答条件变化。')

def results(pr):
    z=load(OUT/'core.json')
    s=pr.slides.add_slide(pr.slide_layouts[6])
    header(s,'A2 在三组固定检索结果上的表现','同题配对　·　相对直答')
    datasets=[('H','HaluMem-Medium','冻结证据池','g'),('L','LongMemEval-S','全部问题','b'),('B','BEAM','原生 Flash 同轮直答','t')]
    for j,(key,title,scope,c) in enumerate(datasets):
        x=14+395*j
        C=COL[c]
        d=z['data'][key]['all']['release']
        rect(s,title+'数据框',x,78,382,473,None,C,1.9,True)
        text(s,title+'名称',title,x+3,91,376,43,24.5,C,True)
        text(s,title+'分母',scope+f"  ·  {d['n']:,} 题",x+5,141,372,34,17.5)
        rect(s,title+'结果底色',x+14,188,354,119,PALE[c][1],shape=Shape.ROUNDED_RECTANGLE)
        text(s,title+'缓解率',f"{d['rr']:.2%}",x+14,190,354,70,41,C,True)
        text(s,title+'指标','相对幻觉缓解率',x+16,258,350,36,18.5,C,True)
        for k,(a,b,r) in enumerate([('幻觉题数','refH','H'),('正确题数','refC','C'),('漏答题数','refO','O')]):
            y=324+51*k
            text(s,title+a,a,x+27,y,129,38,18.5,AX,False,'l')
            text(s,title+a+'直答',str(d[b]),x+156,y,66,38,18.5)
            segment(s,title+a+'变化',x+225,y+20,x+259,y+20,AX,1.65,True)
            text(s,title+a+'新方法',str(d[r]),x+267,y,77,38,20.4,C,True)
            if k<2:segment(s,title+a+'分隔',x+26,y+45,x+355,y+45,FOG,1)
        lo,hi=d['ci']['relative']
        text(s,title+'区间',f"95% 区间   {lo:.2%} 至 {hi:.2%}",x+2,487,378,43,16.7,C,True)
    rect(s,'消融背景',14,577,1172,95,PALE['b'][0],shape=Shape.ROUNDED_RECTANGLE)
    text(s,'消融说明','LongMemEval-S 关闭准入后，幻觉为 61 次。重新启用准入降到 34 次，相对下降 44.26%。',35,586,1130,38,19.3,BLUE,True,'l')
    text(s,'消融解释','正确回答由 404 题增至 409 题，漏答由 35 题增至 57 题。单看 372 题复核组，准入相对降幅为 35.42%。',35,626,1124,33,18.2,INK,False,'l')
    text(s,'实验说明','相对缓解率 =（直答幻觉数 − A2 幻觉数）÷ 直答幻觉数。区间按用户、题号家族或对话分组重采样。',17,688,1166,33,17.7,AX,False,'l')
    text(s,'范围','BEAM 使用项目整题分类。排除应拒答题后，降幅为 15.95%。三个数据集均保留检索不完整的题目。',17,728,1166,33,17.7,AX,False,'l')
    note(s,'HaluMem-Medium 复用上轮已核验的画像分支。LongMemEval-S 为复核性结果，已看过前版汇总。BEAM 的关系估计沿用百炼 Flash 冻结快照，直答、准入后生成及评分同为原生 Flash。不能从这些点估计推断跨模型、跨任务的一般能力。')

def make(full=True):
    pr=Presentation()
    pr.slide_width=Pt(W);pr.slide_height=Pt(H)
    pr.core_properties.author='A2'
    pr.core_properties.last_modified_by='A2'
    from datetime import datetime,timezone
    pr.core_properties.created=pr.core_properties.modified=datetime.now(timezone.utc).replace(tzinfo=None,microsecond=0)
    pr.core_properties.title='A2 检索后文本记忆准入方法'
    route(pr)
    if full:
        matrix(pr)
        if (OUT/'core.json').exists():results(pr)
        if (OUT/'external_summary.json').exists():
            from compare_slides import comparisons,transfer_comparisons
            comparisons(pr)
            transfer_comparisons(pr,True)
            transfer_comparisons(pr,False)
    for s in pr.slides:
        for sh in s.shapes:
            check(sh.left>=0 and sh.top>=0 and sh.left+sh.width<=Pt(W)+1 and sh.top+sh.height<=Pt(H)+1,'shape outside: '+sh.name)
    name='A2_technical' if full else 'A2_route'
    pr.save(OUT/(name+'.pptx'))
    print(name,len(pr.slides),[len(s.shapes) for s in pr.slides])

if __name__=='__main__':make(False);make(True)
