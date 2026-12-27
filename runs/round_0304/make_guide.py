# coding: utf-8
"""Create a linked reading guide and its plain-text reference version from the checked records."""
import json, os, re
from pathlib import Path
import fitz

base=Path(__file__).resolve().parent
cfg=json.loads((base/'papers.json').read_text(encoding='utf-8-sig'))
rows=cfg['rows']
assert len(rows)==len(set(r['primary'] for r in rows))==37
assert sum(r['prev'] is not None for r in rows)==9 and sum(r['ppt'] for r in rows)==6
assert sum(bool(r['ed']) for r in rows)==3 and sum(bool(r['prev']) and not r['ed'] for r in rows)==7
assert all(r['venue'].split(' ')[0] in ['UIST','ICML','ICLR','NeurIPS','CVPR','ICCV','ACL'] for r in rows)
assert all(not any(word in r['primary'] for word in ('findings','short','workshop')) for r in rows)

def origin(r):
    marks=[]
    if r['prev']:marks.append('原清单 '+str(r['prev']))
    if r['report']:marks.append('报告 ['+str(r['report'])+']')
    if r['ppt']:marks.append('PPT 7')
    return '  ·  '.join(marks) if marks else '前次讨论'

def links(r):
    ls=[('论文' if r['key']!='vgoq' else '项目页',r['primary'])]
    if r['other']:ls.append(tuple(r['other']))
    if r['ed']:
        ls.append(('会议记录','https://neurips.cc/virtual/2026/poster/'+str(r['ed'])))
    return ls

def mdlink(t,u):
    return f'[{t}]({u})'

def venue(r):
    return r['venue']+(' · E&D' if r['ed'] else '')

def guide():
    m=['# 智能体记忆使用幻觉研究｜CCF A 类会议论文导读','',
       '截至 '+cfg['date']+'。以下仅整理前期讨论、26 篇答辩清单、9.0 版报告及答辩稿中涉及的工作。正文按论文所研究的对象与问题归类。“课题联系”是结合本课题所作的分析。','',
       '## 筛选口径','',
       '- 依据 '+mdlink('CCF 第七版说明',cfg['catalog'])+'、'+mdlink('人工智能类会议表',cfg['grade'])+'和'+mdlink('人机交互类会议表',cfg['uist'])+'。仅保留正式会议长文，排除期刊、短文、演示、Findings、研讨会及仅有预印本的工作。','- 共 37 篇，含 34 篇主赛道论文和 3 篇 NeurIPS 2026 Evaluations & Datasets（E&D）论文。'+mdlink('官方说明',cfg['faq'])+'确认 E&D 论文与主赛道论文同入正式论文集，可在'+mdlink('会议名单',cfg['nips'])+'按英文题名检索。仅限主赛道时可跳过标有 E&D 的三篇。','- 原 26 篇答辩清单中，主会长文为原编号 2、3、7、11、12、22、26。另有两篇 E&D 论文，原编号 15 和 17。前两节逐篇列出这 9 篇。','- “报告 [n]”沿用开题报告 9.0 参考文献编号，“PPT 7”指答辩稿第 7 页。各来源有重叠。','']
    for i,(title,lead) in enumerate(cfg['titles'],1):
        m+=['## '+str(i)+'　'+title,'',lead,'']
        for r in rows:
            if r['pg']!=i:continue
            m+=[f"### {r['number']:02}　{r['name']} ｜ {venue(r)}",'',mdlink(r['title'],r['primary']),'',r['tag']+'　｜　'+origin(r),'',r['desc'],'','**课题联系**　'+r['note'],'']
            if len(links(r))>1:m+=[' · '.join(mdlink(a,b) for a,b in links(r)[1:]),'']
    (base/'CCF-A.md').write_text('\n'.join(m).rstrip()+'\n',encoding='utf-8')

W,H=612,864
P=fitz.Point; R=fitz.Rect
def color(k):
    return tuple(int(k[i:i+2],16)/255 for i in (0,2,4))
ink='142F47';blue='105F84';teal='006D6D';gray='465E70';line='BBCECF'
fontdir=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
fonts={'n':fontdir/'msyh.ttc','b':fontdir/'msyhbd.ttc','a':fontdir/'arial.ttf','ab':fontdir/'arialbd.ttf'}
ff={k:fitz.Font(fontfile=str(v)) for k,v in fonts.items()}
def measure(s,z,k='n'):
    return ff[k].text_length(s,fontsize=z)
def write(x,y,s,z=10,c=ink,k='n',right=False,mx=582,url=None):
    n=measure(s,z,k)
    if right:x-=n
    assert x+n<=mx+1 and x>=20 and y<H-10,(s,x,n,y,mx)
    page.insert_text(P(x,y),s,fontname=k,fontsize=z,color=color(c),overlay=True)
    if url:page.insert_link({'kind':fitz.LINK_URI,'from':R(x,y-z-2,x+n,y+3),'uri':url})
    return x+n
def hr(y,c=line,w=.6,x=36,u=576):
    page.draw_line(P(x,y),P(u,y),color=color(c),width=w)
def wrap(s,w,z,k='n'):
    result=[];s0=''
    for part in re.findall(r'[a-zA-Z0-9][a-zA-Z0-9.+%()/_-]*|.',s):
        if s0 and measure(s0+part,z,k)>w:
            if part in '、，。！？：）”“】' and len(s0)>1:
                result.append(s0[:-1]);s0=s0[-1]+part
            elif s0[-1] in '（“':
                result.append(s0[:-1]);s0=s0[-1]+part
            else:result.append(s0.rstrip());s0=part.lstrip()
        else:s0+=part
    if s0:result.append(s0)
    return result
def para(x,y,s,z,w,k='n',c=ink,pitch=None):
    for li in wrap(s,w,z,k):
        write(x,y,li,z,c,k,mx=x+w+.6)
        y+=pitch or z*1.48
    return y
def clickline(x,y,its,z=8.4):
    for a,b in its:
        xe=write(x,y,a,z,blue,'n',url=b)
        hr(y+2.5,blue,.45,x,xe);x=xe+15
    return x

guide()
doc=fitz.open()
toc=[]
for i,(topic,intro) in enumerate(cfg['titles'],1):
    page=doc.new_page(width=W,height=H)
    for k,path in fonts.items():page.insert_font(fontname=k,fontfile=str(path))
    group=[r for r in rows if r['pg']==i];n=len(group)
    toc.append([1,topic,i])
    write(36,34,'智能体记忆使用幻觉研究',10,teal,'b')
    write(576,34,'CCF A 类会议论文导读     /     '+cfg['date'].replace('-','.'),9,gray,'n',True)
    hr(45,teal,1.25)
    write(36,78,topic,20.0,ink,'b')
    write(576,76,('原清单精选' if i<3 else '补充阅读')+'   '+str(n)+' 篇',9,teal,'b',True)
    if i==1:
        intro='共 37 篇，含 34 篇主赛道论文和 3 篇 NeurIPS 评测与数据集赛道论文（E&D）。前两页对应原答辩清单中的 9 篇。点击论文标题或页内链接可查阅来源。'
    lead=para(36,100,intro,10.1,538,'n',gray)
    top=125 if lead>119 else 113
    end=785
    step=(end-top)/n
    for j,r in enumerate(group):
        toc.append([2,r['name']+'  ·  '+venue(r),i])
        y=top+step*j
        hr(y, '9DB8BE' if j==0 else line)
        write(36,y+21,f"{r['number']:02}",11.7,teal,'ab')
        ex=write(63,y+21,r['name'],13.5,ink,'b',url=r['primary'])
        assert ex<326,(ex,r)
        write(576,y+20.6,venue(r)+'   /   '+r['tag'],9.0,teal,'n',True)
        ts=9 if n==4 else 8.9
        while measure(r['title'],ts,'a')>510:ts-=.1
        assert ts>=8
        write(63,y+36,r['title'],ts,blue,'a',url=r['primary'])
        z={4:10.65,5:10.5,6:10.0}[n]; h={4:16.8,5:15.8,6:13.5}[n]
        yy=y+(57 if n<6 else 51.0)
        for lbl,field in [('研究内容','desc'),('课题联系','note')]:
            write(63,yy,lbl,9.3,ink if field=='desc' else teal,'b')
            yy=para(114,yy,r[field],z,461,'n',ink if field=='desc' else gray,h)+({4:5,5:3,6:1}[n])
        linky=y+step-11
        assert yy-h+11<=linky,(i,r['name'],yy-h,linky,step)
        x=clickline(63,linky,links(r))
        assert x<576-measure(origin(r),8.3)-8
        write(576,linky,origin(r),8.3,gray,'n',True)
    hr(786,teal,1.0)
    foot={1:'E&D 论文收入 NeurIPS 正式论文集。若仅限主赛道，请跳过 03、04、14。',2:'“原清单”沿用 26 篇答辩文献的编号。“课题联系”为本文分析。',3:'“报告”沿用 9.0 版参考文献编号。“PPT 7”指答辩稿第 7 页。',4:'证据选择、回答准确率与回答级幻觉率各有不同的分母，应分别报告。',5:'同一张图片可能与问题高度相关，但仍缺少回答所需的部分信息。',6:'检索前的记忆组织与检索后的记忆使用可用分阶段对照分别评价。',7:'收录范围为前期讨论与开题材料中的相关工作。仅有预印本的工作未列入。'}[i]
    write(36,806,foot,9,gray)
    clickline(36,828,[('CCF 第七版',cfg['catalog']),('人工智能',cfg['grade']),('人机交互',cfg['uist']),('NeurIPS 正式名单',cfg['nips']),('E&D 收录说明',cfg['faq'])])
    write(576,827,f'{i:02}   /   07',10,ink,'ab',True)
doc.set_toc(toc)
doc.set_metadata({'title':'智能体记忆使用幻觉研究｜CCF A 类会议论文导读','subject':'原清单 9 篇及补充阅读 28 篇'})
doc.subset_fonts()
doc.save(base/'CCF-A.pdf',garbage=4,deflate=True,clean=True)
doc.close()
with fitz.open(base/'CCF-A.pdf') as doc:
    assert len(doc)==len(cfg['titles'])==7
    for i,p in enumerate(doc,1):
        vis=p.get_text().replace('\u00a0',' ')
        links_in=[u.get('uri','') for u in p.get_links()]
        assert all(r['primary'] in links_in and r['name'].replace(' ','') in vis.replace(' ','') for r in rows if r['pg']==i)
        for w in p.get_text('words'):
            assert w[0]>=15 and w[1]>=12 and w[2]<=W-15 and w[3]<=H-12,(i,w)
        if os.getenv('PREVIEW'):p.get_pixmap(matrix=fitz.Matrix(1.24,1.24)).save(Path(os.environ['PREVIEW'])/f'guide-{i}.png')
    print('checked',len(rows),'papers,',len(doc),'pages,',len(doc.get_toc()),'bookmarks,',sum(len(p.get_links()) for p in doc),'links')
