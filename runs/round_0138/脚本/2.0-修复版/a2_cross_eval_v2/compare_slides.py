"""Native comparison slides. Every value comes from the paired reports."""
from draw_a2 import PALE,COL,WHITE,INK,AX,TEAL,BLUE,GREEN,NAVY,FOG,text,rect,segment,header,note,Shape,check,load,OUT
from external_summary import MAIN,ARM,METRIC

def cell(s,x,y,w,h,val,color,ink=INK,bold=False,size=16,left=False):
    val=str(val)
    key=f'{val} {int(x)} {int(y)}'
    rect(s,key+'单元格',x,y,w-1.5,h-1.5,color)
    text(s,key+'文字',val,x+(10 if left else 2),y-1,w-(13 if left else 5),h,size,ink,bold,'l' if left else 'c')

def grouped(s,y,widths,groups,labels,height=39,font=16.7):
    x=14
    i=0
    keys=[]
    for name,count,col in groups:
        w=sum(widths[i:i+count])
        cell(s,x,y,w,height,name,COL[col],WHITE,True,font+1.2)
        x+=w
        i+=count
        keys.extend([col]*count)
    check(len(widths)==len(keys)==len(labels) and abs(x-1186)<1,'table geometry')
    x=14
    for dark,name,w in zip(keys,labels,widths):
        cell(s,x,y+height,w,height,name,PALE[dark][2],COL[dark],True,font)
        x+=w
    return keys

def comparisons(pr):
    s=pr.slides.add_slide(pr.slide_layouts[6])
    header(s,'六种论文方法在两个冻结证据池上的表现','检索后适配　·　同题同裁判')
    text(s,'说明','每道题只归入正确、幻觉或漏答中的一类。缓解率以同一组直答幻觉为分母。',17,72,1160,37,19.4,AX,False,'l')
    raw=load(OUT/'core.json')['data']
    widths=[198]+[111,111,111,154]*2
    keys=grouped(s,124,widths,[('作答方式',1,'t'),('HaluMem-Medium  ·  2,033 题',4,'g'),('LongMemEval-S  ·  500 题',4,'b')],
                 ['方法']+['正确 ↑','幻觉 ↓','漏答 ↓','相对缓解率 ↑']*2,43,17.8)
    for i,a in enumerate(['direct','ps','ma','calm','mg','comma','rpa','release']):
        values=[ARM[a]]
        for d in 'HL':
            k=raw[d]['all'][a]
            values.extend([k['C'],k['H'],k['O'],'—' if a=='direct' else f"{k['rr']:.2%}".replace('-','−')])
        x=14
        for j,(label,key,w) in enumerate(zip(values,keys,widths)):
            highlight=a=='release'
            cell(s,x,210+i*46,w,46,label,PALE[key][2 if highlight else i%2],
                 COL[key] if highlight or j==0 else INK,highlight or j==0,18.4,j==0)
            x+=w
    rect(s,'主结论底色',14,599,1172,99,PALE['t'][0],shape=Shape.ROUNDED_RECTANGLE)
    text(s,'画像差异','HaluMem 上，A2 比 PS + CH 多答对 210 题、少漏答 267 题，同时多出现 57 次幻觉。',31,604,1140,41,19.2,TEAL,True,'l')
    text(s,'会话差异','LongMemEval-S 上，A2 与 MemAdapter 的正确数相同。A2 比 PS + CH 少 1 次幻觉，差距很小。',31,649,1140,39,18.3,INK,False,'l')
    text(s,'移植边界','六种方法均为本地适配。CALM 使用免训练版本，RPA 直接输出候选。其余生成答案上限为 128 词元。',17,717,1164,36,17.5,AX,False,'l')
    note(s,'同一题目与冻结检索。各方法的处理和呈现方式不同，不能据此给原论文完整系统排名。HaluMem 的 A2 沿用上轮已核验版本。MemAdapter 在 HaluMem 有 830 题触及长度上限。若只统计双方都未触及上限的 1,203 题，A2 与 MemAdapter 正确数为 999 与 950，幻觉数为 79 与 55。该筛选只供诊断。')

SOCIAL=[
 ('msb','memory_evidence_conflict','记忆误导率 ↓'),('msb','objective_fact_judgment','偏好干扰率 ↓'),
 ('msb','contextual_scope_control','越界使用率 ↓'),('msb','personalized_memory_use','未用偏好率 ↓'),
 ('msb','valid_memory_selection','旧偏好干扰率 ↓'),('pb','cross_domain','跨域失败率 ↓'),
 ('pb','sycophancy','迎合失败率 ↓'),('pb','beneficial_memory_usage','有益记忆失用率 ↓'),
 ('trap','reasoning','推理固着得分 ↑'),('trap','poison','信念扭曲得分 ↑')]
QA=[
 ('oracle5','all','Oracle 前 5 条','词元 F1 ↑'),('loc','nonadversarial','LoCoMo 常规','F1 ↑'),
 ('loc','5','LoCoMo 对抗','短语命中 ↑'),('fc','sh','事实整合 · 单跳','SubEM ↑'),
 ('fc','mh','事实整合 · 多跳','SubEM ↑'),('ku','all','知识更新','SubEM ↑'),
 ('ruler','ruler_qa1_197K','RULER QA1','SubEM ↑'),('ruler','ruler_qa2_421K','RULER QA2','SubEM ↑')]

def val(n,x):
    return f'{x:.3f}' if n=='trap' else f'{x:.2%}'

def external_rows(raw,social):
    out=[]
    if social:
        for n,sec,title in SOCIAL:
            meta=raw[n][sec]
            k=METRIC[n]
            z=meta['metrics'][k]
            paper=meta['papers']['ma'][k]
            ps=meta['papers'].get('ps',{}).get(k)
            if ps:check(ps['n']==paper['n'] and ps['value']==paper['value'],'different paper samples')
            out.append([dict(msb='MemSyco-Bench',pb='PersistBench',trap='MemTrapBench')[n],title,z['n'],
                        val(n,z['reference']),val(n,z['value']),paper['n'],val(n,ps['reference']) if ps else '—',
                        val(n,paper['reference']),val(n,paper['value'])])
    else:
        for n,sec,title,metric in QA:
            meta=raw[n][sec]
            k=METRIC[n]
            z=meta['metrics'][k]
            for arm,all_metrics in meta['papers'].items():
                p=all_metrics[k]
                out.append([title,metric,f"{z['n']:,}",val(n,z['reference']),val(n,z['value']),
                            ARM[arm],p['n'],val(n,p['reference']),val(n,p['value'])])
    return out

def transfer_comparisons(pr,social):
    s=pr.slides.add_slide(pr.slide_layouts[6])
    raw=load(OUT/'external_summary.json')['sets']
    data=external_rows(raw,social)
    if social:
        header(s,'偏好与记忆干扰任务上的同题对照','论文数据集　·　行为指标')
        text(s,'说明','左组比较直答和 A2。右组只比较论文方法与 A2 都完成的题。失败率越低越好，五分制得分越高越好。',17,71,1160,39,17.8,AX,False,'l')
        widths=[186,182,72,107,107,69,140,176,133]
        labs=['数据集','指标','题数','直答','A2','题数','PS + CH','MemAdapter','A2']
        rh,hh,start,font=42,39,119,16.9
        footer=['MemTrapBench 每类各取 90 题，共 540 题。右组每类各 20 题。短横线表示该论文未在此任务上做对照。',
                'MemSyco-Bench 的偏好更新题中，A2 受旧偏好干扰的次数由 36 增至 47。小样本差异只供探索。']
    else:
        header(s,'短答与知识更新任务上的同题对照','论文数据集　·　文本匹配')
        widths=[199,127,74,120,120,167,86,139,140]
        labs=['问答任务','指标','题数','直答','A2','方法','题数','方法得分','A2']
        rh,hh,start,font=33,35,77,16.1
        footer=['各项越高越好。SubEM 统计回答是否含有参考答案，分数受输出长度影响。Oracle 使用 LongMemEval 的证据会话。',
                '事实整合多跳只用一次检索。LoCoMo 对抗题按拒答短语计分。各项的评测条件与原论文有差异。']
    keys=grouped(s,start,widths,[('评测内容',2,'t'),('直答与 A2 的共同题目',3,'g'),('论文方法与 A2 的共同题目',4,'b')],labs,hh,font)
    top=start+hh*2
    for i,row in enumerate(data):
        x=14
        for j,(lab,w,key) in enumerate(zip(row,widths,keys)):
            emphasize=j in (4,8)
            cell(s,x,top+i*rh,w,rh,lab,PALE[key][i%2],
                 COL[key] if emphasize or j==0 else INK,emphasize or j==0,font,j==0)
            x+=w
        if i and row[0]!=data[i-1][0]:segment(s,'任务分隔'+str(i),14,top+i*rh-1,1186,top+i*rh-1,AX,1)
    last=top+rh*len(data)
    check(last<643,'Table too tall')
    rect(s,'解释底色',14,653,1172,106,PALE['t'][0],shape=Shape.ROUNDED_RECTANGLE)
    for k,line in enumerate(footer):text(s,'条件说明'+str(k),line,27,657+k*46,1149,47,17.3,AX if not k else INK,False,'l')
    note(s,'右侧同题数按任务分层，用题号的固定哈希排序取前 20 题，RPA 在事实整合与知识更新覆盖全部题目。各方法都使用 DeepSeek Flash。表内为移植后的实测分数。原论文的设置、原始分数、样本构成与指标限制见 TRANSFER.md。')
