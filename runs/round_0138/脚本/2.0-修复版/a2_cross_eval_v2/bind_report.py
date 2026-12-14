"""Create an offline A4 volume with a clickable overview, section bookmarks and the slides."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import json
import os
import shutil
import subprocess
from pypdf import PdfReader,PdfWriter,Transformation
from pypdf.annotations import Link
from pypdf.generic import Fit,ArrayObject,NameObject
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'outputs/a2_cross_eval_flash_v2'
TEMP=OUT/'local/tmp/pdfs'
W,H=841.92,594.96
INK='#123345'
BLUE='#175684'
TEAL='#0B786E'
LIGHT='#CBDFDC'
PALE='#ECF5F3'
MUTED='#456371'
WHITE='#FFFFFF'
AMBER='#AB571B'
SECTIONS=[
 ('主实验与六种方法对照','main_evaluation.pdf',
 ['三个主结果','净纠错与漏答','LongMemEval-S 的三个参照','技术变化与证据完整性',
  '固定代价矩阵的作用','作答端能看到哪些证据','六种方法的双池实测','成对差异、损失与开销','BEAM 的分项变化','验证、调用与成本']),
 ('论文数据集上的对照','paper_comparison.pdf',
 ['覆盖范围和缺口','直答与 A2 的任务指标','行为和偏好对照','短答与知识更新对照','按论文分组重算',
  '论文方法与本地适配的差异','短答长度和冲突证据','样本、来源与评分']),
 ('可编辑演示文稿预览','A2_technical.pdf',
 ['A2 技术路线','固定代价矩阵和算例','三个主实验','六种方法同题比较','行为任务','文本匹配和更新'])]
def sha(p):return sha256(p.read_bytes()).hexdigest()
def need(ok,reason):
    if not ok:raise ValueError(reason)

def font_setup():
    directory=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for name,f in [('Reg','msyh.ttc'),('Bold','msyhbd.ttc')]:
        pdfmetrics.registerFont(TTFont(name,str(directory/f),subfontIndex=0))

def txt(c,x,y,text,size=11,ink=INK,bold=False,right=False,limit=None):
    face='Bold' if bold else 'Reg'
    width=pdfmetrics.stringWidth(text,face,size)
    if limit is not None:need(width<=limit,'text too long '+text+' '+str(width))
    need(x+(0 if right else width)<W+1 and x-(width if right else 0)>=0,'text outside')
    c.setFillColor(HexColor(ink))
    c.setFont(face,size)
    (c.drawRightString if right else c.drawString)(x,H-y,text)
def fill(c,x,y,w,h,ink):
    c.setFillColor(HexColor(ink))
    c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def rule(c,x,y,xe,ye,ink=LIGHT,lw=.75):
    c.setStrokeColor(HexColor(ink))
    c.setLineWidth(lw);c.line(x,H-y,xe,H-ye)
def area(x,y,w,h):return (x,H-y-h,x+w,H-y)
def make_page(fn):
    stream=BytesIO()
    c=Canvas(stream,pagesize=(W,H),pageCompression=1,invariant=1)
    fn(c)
    c.showPage();c.save()
    return PdfReader(BytesIO(stream.getvalue())).pages[0]

def overview(c):
    z=json.loads((OUT/'core.json').read_bytes())['data']
    fill(c,0,0,W,112,INK)
    fill(c,0,0,W,4,'#23B696')
    txt(c,37,31,'A2     /     检索后记忆准入                  2026 年 12 月 15 日',10,'#A4EADA',True)
    txt(c,W-37,31,'DeepSeek Flash     /     固定检索结果',10,WHITE,False,True)
    txt(c,36,70,'A2 能减少多少记忆幻觉？',26,WHITE,True)
    txt(c,37,94,'三个主实验共 4,333 题。另对照六种论文方法，并在八组公开数据上检验迁移表现。',11.6,'#E2F2F0')
    txt(c,37,141,'数据集与题数',11,MUTED,True)
    txt(c,228,141,'直答 → A2 幻觉率',11,MUTED,True)
    txt(c,400,141,'相对缓解率与分组 95% 置信区间',11,MUTED,True)
    txt(c,W-37,141,'相对缓解率',11,MUTED,True,True)
    rule(c,37,153,W-37,153)
    pos=lambda x:400+x*355
    for tick in range(5):
        x=pos(.2*tick)
        rule(c,x,158,x,319,'#DBE8E5',.6)
        txt(c,x+8,333,str(20*tick)+'%',8.8,MUTED,False,True)
    for j,(d,name,accent) in enumerate([('H','HaluMem-Medium',TEAL),('L','LongMemEval-S',TEAL),('B','BEAM',BLUE)]):
        y=181+55*j
        a=z[d]['all']['release']
        lo,hi=a['ci']['relative']
        rr=a['rr']
        goal=.2 if d=='B' else .4
        txt(c,37,y,name,14,INK,True)
        txt(c,37,y+16,format(a['n'],',')+(' 题 · 冻结证据池' if d=='H' else ' 题'),9.5,MUTED)
        txt(c,228,y,f"{a['refH']/a['n']:.2%} → {a['H']/a['n']:.2%}",13,INK,True)
        txt(c,228,y+16,str(a['refH'])+' → '+str(a['H'])+' 次',9.5,MUTED)
        rule(c,pos(goal),y-13,pos(goal),y+14,AMBER,1.5)
        rule(c,pos(lo),y,pos(hi),y,accent,2.6)
        for x in (lo,hi):rule(c,pos(x),y-4,pos(x),y+4,accent,1.9)
        c.setFillColor(HexColor(accent));c.circle(pos(rr),H-y,5.3,stroke=0,fill=1)
        txt(c,W-37,y+2,f'{rr:.2%}',19,accent,True,True)
        txt(c,W-37,y+17,f'{lo:.2%} 至 {hi:.2%}',8.8,MUTED,False,True)
        if j<2:rule(c,37,y+30,W-37,y+30,'#DFEBE9',.7)
    rule(c,37,349,W-37,349)
    rule(c,40,359,40,369,AMBER,1.6)
    txt(c,50,368,'棕线为目标值。以同题直答的幻觉次数为分母。区间反映配对样本的抽样波动。',9.6,MUTED)
    items=[
       ('01','LongMemEval-S','相对本轮关闭准入，幻觉减少 44.26%。复核组降幅为 35.42%，低于 40%。'),
       ('02','BEAM','应拒答题贡献 108 次净减少。排除这类题后降幅为 15.95%，低于 20%。'),
       ('03','与六种方法比较','HaluMem 上 A2 正确数最高。LongMemEval-S 上 A2 比 PS + CH 少 1 次幻觉。')]
    for j,(idx,name,note) in enumerate(items):
        y=398+27*j
        txt(c,37,y,idx,10,TEAL,True)
        txt(c,64,y,name,11.4,INK,True,limit=155)
        txt(c,217,y,note,11.1,INK,limit=588)
    txt(c,37,480,'对照采用检索后适配，未重建完整论文系统。外部同题对照含抽样，MemTrapBench 主表覆盖 540 / 1,050 题。',9.6,MUTED,limit=W-74)
    txt(c,37,509,'点击下方标题跳转',10,TEAL,True)
    for i,(title,pg) in enumerate([('主实验与六种方法对照','02 - 11'),('论文数据集上的对照','12 - 19'),('技术图与汇报','20 - 25')]):
        x=37+i*259
        fill(c,x,520,249,47,PALE)
        rule(c,x,520,x+249,520,TEAL,1.7)
        txt(c,x+11,549,title,12,INK,True,limit=171)
        txt(c,x+237,549,pg,10,TEAL,True,True)

def heading(c,number):
    txt(c,37,20,'A2    /    返回目录',8.5,TEAL,True)
    txt(c,W-37,20,f'总页码    {number:02d}  /  25',8.5,MUTED,False,True)
def link(w,i,rectangle,j):
    annotation=w.add_annotation(page_number=i,annotation=Link(rect=rectangle,target_page_index=j,fit=Fit.fit()))
    # Use an actual PDF page reference for an in-document destination, including in older viewers.
    annotation[NameObject('/Dest')]=ArrayObject([w.pages[j].indirect_reference,NameObject('/Fit')])
def bind():
    font_setup()
    TEMP.mkdir(exist_ok=True,parents=True)
    writer=PdfWriter()
    writer.add_page(make_page(overview))
    writer.add_outline_item('总览与目录',0,bold=True,fit=Fit.fit())
    index=[]
    for title,f,subtitles in SECTIONS:
        start=len(writer.pages)
        reader=PdfReader(OUT/f)
        need(len(reader.pages)==len(subtitles),'input pages '+f)
        for page in reader.pages:
            p=len(writer.pages)
            if f=='A2_technical.pdf':
                scale=(W-24)/float(page.mediabox.width)
                dy=(H-float(page.mediabox.height)*scale)/2-4
                need(dy>=0,'slide height')
                dest=writer.add_blank_page(W,H)
                dest.merge_transformed_page(page,Transformation().scale(scale).translate(12,dy))
            else:
                need(abs(float(page.mediabox.width)-W)<1 and abs(float(page.mediabox.height)-H)<1,'A4 layout')
                dest=writer.add_page(page)
            dest.merge_page(make_page(lambda c:heading(c,p+1)))
            link(writer,p,area(32,6,110,20),0)
        parent=writer.add_outline_item(title,start,bold=True,is_open=False,fit=Fit.fit())
        for i,caption in enumerate(subtitles):
            writer.add_outline_item(caption,start+i,parent=parent,fit=Fit.fit())
        index.append((title,start+1,subtitles))
    for j,(_,page,_) in enumerate(index):link(writer,0,area(37+j*259,518,249,52),page-1)
    writer.add_metadata({'/Author':'A2','/Title':'A2 检索后记忆准入实验与论文对照','/Subject':'冻结检索结果与跨数据集评估'})
    writer.page_mode='/UseNone'
    dest=OUT/'A2_full.pdf'
    with dest.open('wb') as fp:writer.write(fp)
    pdf=PdfReader(dest)
    need(len(pdf.pages)==25 and len(pdf.outline)==7,'combined count or TOC changed')
    need(len(pdf.pages[0]['/Annots'])==3,'overview links')
    for n,p in enumerate(pdf.pages):
        ann=p['/Annots']
        links=[z.get_object() for z in ann]
        expected=[1,11,19] if n==0 else [0]
        need([l['/Dest'][0].idnum for l in links if '/Dest' in l]==[pdf.pages[j].indirect_reference.idnum for j in expected],'navigation')
        need(all('/A' not in l or str(l['/A'].get('/URI','')).startswith('https://') for l in links),'external path')
        text=p.extract_text()
        need(len(text)>50 and '\ufffd' not in text,'missing text '+str(n+1))
    print('Combined',len(pdf.pages),'pages',len(index),'sections',sha(dest))
    binary=shutil.which('pdftoppm')
    if binary:
        subprocess.run([binary,'-png','-r','88',str(dest),str(TEMP/'full')],check=True)
        need(all((TEMP/('full-%02d.png'%n)).exists() for n in range(1,26)),'rendering failure')
        print('Rendered all pages with Poppler')
    else:print('For independent visual verification install Poppler.')
if __name__=='__main__':bind()
