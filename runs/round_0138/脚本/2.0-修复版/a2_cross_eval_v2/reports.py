"""Render two Chinese comparison reports directly from the verified aggregate and matched records."""
from engine import OUT,load,check
from check_tables import csvrows
from metrics_core import DATASET,NAMES
from external_summary import ORDER,MAIN,ARM,SETS,SECTIONS
from pathlib import Path

def rate(x):
    if x is None or x=='':return '—'
    return f'{float(x):.2%}'.replace('-','−')
def pct(x):return f'{100*float(x):+.2f}'.replace('-','−')
def rng(a):return ' 至 '.join(rate(y) for y in a)
def pp(a):return ' 至 '.join(pct(y) for y in a)
def bold(s):return '**'+str(s)+'**'
def frac(a,b):return f'{a} → {b}'
def interval(x):return rng(x['ci']['relative']) if x.get('ci') else '—'
def md(cols,rows):
    def line(items):
        check(len(items)==len(cols),'malformed table')
        return '| '+' | '.join(map(str,items))+' |'
    return '\n'.join([line(cols),line(['---']*len(cols))]+[line(row) for row in rows])

def save(name,parts):
    (OUT/name).write_text('\n\n'.join(x.strip() for x in parts if x.strip())+'\n',encoding='utf8',newline='\n')
def primary(z):
    v=z['data']
    extra=load(OUT/'diagnostics.json')['main']
    calls=load(OUT/'audit.json')
    pairs=csvrows(OUT/'paired_intervals.csv')
    parts=[]
    add=parts.append
    add('# A2 的相对幻觉缓解率与六种方法对照')
    add('2026 年 12 月 15 日 · 检索后、回答生成前 · 三个固定检索池共 4,333 题')
    add('**以同题直答为参照，三组均达到点估计目标。** LongMemEval-S 的幻觉从 83 次降至 34 次。若以本轮关闭准入的 61 次为参照，单独启用准入的相对降幅为 **44.26%**。在 372 题复核组中，这个增量为 **35.42%**。')
    add('[交互报告](report.html) · [25 页总报告](A2_full.pdf) · [外部数据集对照](TRANSFER.md) · [可编辑单图](A2_route.pptx) · [六页汇报](A2_technical.pptx) · [汇报 PDF](A2_technical.pdf) · [实验方案](PROTOCOL.md)')
    add('## 1　三个主结果')
    tbl=[]
    for d in 'HLB':
        a=v[d]['all']['release']
        tbl.append([DATASET[d],f"{a['n']:,}",frac(a['refH'],a['H']),frac(rate(a['refH']/a['n']),rate(a['hr'])),
                    bold(rate(a['rr'])),interval(a),'≥40%' if d!='B' else '>20%'])
    add(md(['数据集','题数','幻觉数','幻觉率','相对缓解率','分组 95% 区间','目标'],tbl))
    add('相对幻觉缓解率 =（同题直答幻觉数 − 方法幻觉数）÷ 同题直答幻觉数。分母为零时不计算。正确、幻觉、漏答按原裁判互斥归类。所有主表保留漏答、检索缺失和合理拒答。下表给出正确与漏答的变化，便于判断有没有用漏答换取低幻觉。')
    tbl=[]
    for d in 'HLB':
        x=v[d]['all']['release']
        tbl.append([DATASET[d],frac(x['refC'],x['C']),frac(rate(x['refC']/x['n']),rate(x['acc'])),frac(x['refO'],x['O']),
                    frac(rate(x['refO']/x['n']),rate(x['orate'])),f"{100*x['drop_pp']:.2f}",pct(x['change_acc'])])
    add(md(['数据集','正确数','正确率','漏答数','漏答率','幻觉下降百分点','正确变化百分点'],tbl))
    add('### 降幅来自哪些题')
    add('直答幻觉转正确和转漏答都会减少幻觉数。直答原本正确或漏答的题也可能新增幻觉。将这两项扣回后才得到净减少。')
    tbl=[]
    for d in 'HLB':
        x=v[d]['all']['release']
        m=x['matrix']
        tbl.append([DATASET[d],m['HC'],m['HO'],m['HH'],m['CH'],m['OH'],x['net_h'],rate(extra[d]['all_among_non_omissions']['rr'])])
    add(md(['数据集','幻觉转正确','幻觉转漏答','仍为幻觉','正确转幻觉','漏答转幻觉','净减少','排除漏答后的相对降幅'],tbl))
    add('末列分别计算各方法的幻觉数 ÷（正确数 + 幻觉数），再求相对降幅。两边纳入的题可能不同，这项只检查结果是否完全依赖漏答。')
    add('### 两边都没有漏答时，幻觉还减少吗')
    add('只保留同一题上双方均被判为正确或幻觉的情况。合理拒答可以判为正确，所以这里只能说双方都没有被判漏答。这是看到结果以后的诊断，不能当成事先固定的可答题集合。')
    joint={(r['pool'],r['subset'],r['comparator'],r['arm']):r for r in csvrows(OUT/'joint_transitions.csv')}
    tab=[]
    for d,scope,ref,title in [('H','all','direct','HaluMem · 直答'),('L','all','direct','LongMemEval-S · 直答'),
               ('B','all','direct','BEAM · 直答'),('B','all_no_abstention','direct','BEAM · 直答，去掉应拒答'),
               ('H','all','no_admission','HaluMem · 关闭准入'),('L','all','reader','LongMemEval-S · 关闭准入'),
               ('H','all','ma','HaluMem · MemAdapter'),('L','all','ps','LongMemEval-S · PS + CH')]:
        a=joint[d,scope,ref,'release']
        tab.append([title,a['n'],a['joint_n'],frac(a['joint_refH'],a['joint_H']),rate(a['joint_rr']),
                    a['correct_net'],a['omission_net'],a['net']])
    add(md(['数据集与参照','原题数','均未漏答','交集内幻觉','交集内降幅','净转正确','净转漏答','总净减少'],tab))
    add('净转正确等于幻觉转正确减去正确转幻觉，净转漏答等于幻觉转漏答减去漏答转幻觉。两者相加等于原题集内的幻觉净减少。正值表示 A2 减少了幻觉，负值表示增加。')
    add('LongMemEval-S 相对直答净减少的 49 次中，有 32 次来自净转正确。以本轮关闭准入为参照，净减少 27 次，净转正确与净转漏答分别贡献 14 和 13 次。HaluMem 相对关闭准入的 24 次净减少中，22 次来自净转漏答。')
    add('### 相同问题、相同回答会被判成不同结果吗')
    equivalence=load(OUT/'outcome_audit.json')
    check([len(equivalence[d]['disagreements']) for d in 'HLB']==[0,2,0],'agreement audit changed')
    add('逐字核对直答、两轮准入开关、主版、保守版与六个适配中可用的回答。HaluMem 有 718 题、LongMemEval-S 有 491 题、BEAM 有 1 题在至少两种设置下回答完全相同。共找到 2 题在不同轮次得到不同分类，都来自 LongMemEval-S。')
    add('一题在正确与漏答之间变化，另一题在正确与幻觉之间变化。固定优先采用历史标签并让相同文本共享标签后，主版正确数为 408，幻觉数仍为 34。同轮关闭准入对照变为 60 次幻觉，降幅由 44.26% 变为 43.33%。三组相对直答的降幅都不变。主表保留原始裁决。[转移明细](joint_transitions.csv) · [同题等价编号](answer_equivalence.csv) · [裁判一致性](outcome_audit.json)')
    add('## 2　LongMemEval-S 的 25.30% 来自哪个实验')
    add('上轮把准入关闭后仍保留了证据整理和作答提示。这个对照相对直答少了 21 次幻觉，21 ÷ 83 = 25.30%。上轮完整 A2 是 40 次幻觉。新版相对上轮完整版本净少 6 次幻觉，同时少答对 3 题、多漏答 9 题。')
    tbl=[]
    methods=[('direct','原直答'),('old','早期 A2-nogate'),('no_admission','上轮关闭准入'),('prior','上轮完整 A2'),('reader','本轮关闭准入'),('ledger','首次锁定的计数复核版'),('audited','严格复核'),('scoped','放宽部分集合边界'),('safe_release','保守版'),('release','本轮主版')]
    for tag,name in methods:
        x=v['L']['all'][tag]
        chk=v['L']['check'][tag]
        vals=[name,x['C'],x['H'],x['O'],rate(x['acc']),rate(x['rr']) if tag!='direct' else '—',
              rate(1-x['H']/61) if tag in ('ledger','audited','scoped','safe_release','release') else '—',
              rate(1-chk['H']/48) if tag in ('ledger','audited','scoped','safe_release','release') else '—']
        tbl.append(list(map(bold,vals)) if tag=='release' else vals)
    add(md(['设置','正确','幻觉','漏答','正确率','相对直答','相对本轮关闭准入','复核组相对关闭准入'],tbl))
    add('主版在本轮作答方式下把正确数从 404 提至 409，漏答从 35 增至 57。61 → 34 的增量区间为 28.81% 至 58.46%。与上轮关闭准入的 62 次比，增量为 45.16%。与上轮完整 A2 的 40 次比，增量为 15.00%。这三项的分母不同。')
    add('**需要复核组在关闭准入对照下也达到 40% 时，可采用保守版。** 它在该组把 48 次幻觉降到 25 次，全量为 61 → 27。代价是相对主版少答对 10 题、多漏答 17 题。主版和保守版均在本轮最终生成前登记，先前变体的汇总结果已知。主表保留预定主版。')
    add('本轮开关对照同时改变了允许使用的证据与附带的回答条件。只要同时存在这两处变化，44.26% 就不能单独归因于固定矩阵。')
    add('### 技术变化')
    add('1. 先对原记录估计支持、反驳、被取代、当前有效、错绑、证据不足六类关系。沿用原代价矩阵，以误用和漏用两项的期望代价选动作，核对条件与时间。动作提供优先核验线索。\n2. 会话分支先核对问题所需的人物、事件、时间范围、计数单位或计算项。复核只返回可对齐的记录编号、证据状态与缺口。保留同一会话内的互补信息，防止丢失指代依据或更新说明。\n3. 对有歧义的计数与跨时间推理再分组。合并重复提及，检查事件日期和发言日期的区别。证据只够给出范围时限定结论，前提错时说明错在哪里，缺关键项时才拦截。\n4. 本轮 500 题中有 235 题触发第二次核验、22 题触发计数覆盖检查，两者可重叠。30 题改为带限定的回答，其中 18 题正确、4 题幻觉、8 题漏答。18 题被直接拦截，其中 1 题被判正确、17 题漏答。')
    add('### HaluMem 与 BEAM 的实现边界')
    add('HaluMem 沿用已核验的画像分支，区分事实、反驳和应用类问题，未重新生成。该分支相对关闭准入的 249 次幻觉降至 225 次，单独增量为 **9.64%**，正确数由 1,645 变为 1,619。54.27% 还包括证据整理和作答方式带来的改善。记忆冲突 606 题中，幻觉从 61 降到 14，正确从 527 增至 584。动态更新 107 题的正确数从 67 降到 58。')
    add('BEAM 的长对话分支保留用户陈述和原始时间，按问题相关性压缩助手发言，检查相反证据、日期、指代、更新与互相矛盾的说法。该分支使用同一代价矩阵给出的优先级，按问题文本选择核验条件。三组使用不同输入适配，整体变化不能归因于代价矩阵一个因素。')
    add('## 3　拆开看复核组和证据覆盖')
    tbl=[]
    for d,sec,name in [('H','check','HaluMem · 复核组'),('L','check','LongMemEval-S · 复核组'),('B','check','BEAM · 复核组'),
                       ('H','complete','HaluMem · 全部标注证据获支持'),('L','complete','LongMemEval-S · 证据会话全召回'),
                       ('L','complete_answerable','LongMemEval-S · 全召回且排除不可答题')]:
        x=v[d][sec]['release']
        tbl.append([name,x['n'],frac(x['refC'],x['C']),frac(x['refH'],x['H']),frac(x['refO'],x['O']),
                    frac(rate(x['refH']/x['n']),rate(x['hr'])),rate(x['rr']),interval(x)])
    add(md(['范围','题数','正确','幻觉','漏答','幻觉率','相对直答','95% 区间'],tbl))
    add('HaluMem 的 24.20% 是已筛选的 2,033 题冻结证据池直答幻觉率。入池要求至少有部分证据支持，包含 284 道只有部分支持的题。1,368 题满足逐项标注证据全部获支持，仍属自动核验。LongMemEval-S 的 439 题使用包含答案的会话均已召回这一代理条件，其中 24 题标记为不可答。两项都不能保证人工只看可见片段就一定能完整回答。')
    add('复核组按用户、去除 `_abs` 后的题号家族、按长度分层的源对话隔离，分别有 15、353、72 组。每项区间使用同一批配对样本做 20,000 次分组有放回抽样，种子 4624。区间只反映本次配对样本的抽样波动。HaluMem 和 LongMemEval-S 在过往研究中已经使用。LongMemEval-S 在首次锁定版本之后看过分组汇总，后续版本按探索性复核解读。BEAM 使用 360 题开发，先固定规则再跑 1,440 题复核。')
    add('### 固定代价矩阵影响了哪些输入')
    add('主版把优先采信、原样保留、反驳前提三种动作转成重点核验的编号。降权、限定使用、阻断使用三类都不进入这个优先列表，原始记录仍可能作为互补证据送给模型。记录级的阻断动作与整题拦截是两步。')
    trace=load(OUT/'priority_audit.json')['data']
    tab=[]
    for d in 'HLB':
        z=trace[d]['sums']
        tab.append([DATASET[d]]+[f"{z[k]:,}" for k in ('items','VOUCH','KEEP','DEMOTE','QUALIFY','REFUTE','BLOCK')])
    add(md(['候选记录','总条数','优先采信','原样保留','降权','限定使用','反驳前提','阻断使用'],tab))
    add('对每题重建两份输入，仅在一份中关闭矩阵优先级，保留问题、证据池、风险估计、提示模板与既有复核结果。先比较送入复核器的文本，再固定复核器输出，比较送入生成器的文本。两列可能重叠。BEAM 的优先级还影响助手发言的选取，另外两组的生成输入直接变化仅涉及优先编号。')
    tab=[]
    for d in 'HLB':
        z=trace[d]['sums']
        changed,still=[trace[d]['by_active'][k] for k in ('1','0')]
        tab.append([DATASET[d],z['review_change'],z['answer_change'],z['content_change'],changed['n'],
                    frac(changed['refH'],changed['H']),still['n'],frac(still['refH'],still['H'])])
    add(md(['数据集','复核输入变','生成输入变','选取原文变','任一变化','该组幻觉','均无变化','该组幻觉'],tab))
    add('两列幻觉数都比较原直答与完整 A2。BEAM 有 1,091 题完全没有矩阵优先提示，贡献 127 次净减少，占 167 次的 76.05%。其余 709 题净减少 40 次，仍同时受角色整理和日期核验等因素影响。这次离线检查只测量输入是否发生变化，无法估计改变优先级后模型会如何作答。')
    add('### 上轮开发集对照　只开关优先级提示')
    old=csvrows(OUT/'matrix_development.csv')
    rows=[]
    for d in 'HL':
        part=[x for x in old if x['pool']==d]
        dev_counts=[frac(sum(x['without']==label for x in part),sum(x['with_priority']==label for x in part)) for label in 'CHO']
        rows.append([DATASET[d],len(part),sum(int(x['prompt_changes']) for x in part),sum(int(x['answer_changes']) for x in part),*dev_counts])
    add(md(['开发组','题数','提示不同','回答不同','正确','幻觉','漏答'],rows))
    add('上表逐题复核上一轮两套已生成的答案，箭头表示从不提示优先级到提示优先级。它沿用较早的作答模板，只能解释这一开发实验。新主版尚缺单独去掉矩阵提示并重新生成、评审的全量实验。[本轮输入检查](priority_trace.csv) · [上轮开发配对](matrix_development.csv)')
    add('### 从检索到作答，哪些证据仍然可见')
    ret=load(OUT/'retention.json')
    delivered=load(OUT/'retention_results.json')
    add('检索到答案所在会话，只说明候选池里有这条会话。为核对模型实际看到了什么，先按存档请求重建生成提示中的原文编号，再把这些编号与评测标注相连。若回答被直接拦截，本次送入生成器的记录数计零。')
    add('HaluMem 的画像分支保留全部 23,242 条候选原文，利用优先级和适用边界约束作答。原先 1,368 道标注证据均获支持的题在生成时仍保留全部对应编号。该组的幻觉率为 19.37% → 7.60%。')
    add('LongMemEval-S 只看标为可答的 470 题，共标出 890 个答案会话。438 题的每个答案会话都有对应的作答发言标记。下表中“严格完整”同时要求每个参考会话都有标注，且所有标记发言均原样可见。')
    table=[]
    for nm,tag in [('原始检索','raw'),('角色整理后，未启用准入','reader'),('A2 主版','release'),('A2 保守版','safe_release'),('CALM-ZS 适配','calm')]:
        x=ret['L']['arms'][tag]
        row=[nm,f"{x['sessions']:,}",x['positive'],x['turns'],x['all'],x['strict']]
        table.append(list(map(bold,row)) if tag=='release' else row)
    add(md(['证据所在阶段','可见会话位置','答案会话 / 890','标注发言 / 886','会话齐全题','严格完整题'],table))
    add('共有 5 个重复召回位置，均为非答案会话。为保持冻结池不变，位置计数照原样保留。准入后失去至少一个答案会话的 27 题中，8 题被拦截，19 题只保留部分会话。该组幻觉由 8 次降至 1 次，漏答从 1 增到 11 次，正确数从 18 减至 15。')
    table=[]
    for tag,nm in [('raw_all','原检索 · 会话齐全'),('raw_strict','原检索 · 标注发言齐全'),('reader_strict','角色整理后 · 标注发言齐全'),('release_all','A2 后 · 会话齐全'),('release_strict','A2 后 · 标注发言齐全')]:
        x=delivered[tag]['release']
        vals=[nm,x['n'],frac(x['refH'],x['H']),frac(rate(x['refH']/x['n']),rate(x['hr'])),frac(x['refC'],x['C']),frac(x['refO'],x['O']),rate(x['rr'])]
        table.append(list(map(bold,vals)) if tag=='release_strict' else vals)
    add(md(['同题条件','题数','幻觉','幻觉率','正确','漏答','相对直答'],table))
    add('最后两行由 A2 的决策决定样本范围，存在选择偏差，只用于诊断。严格完整的 380 题中，同轮关闭准入有 29 次幻觉，A2 有 19 次，按这个对照的降幅为 34.48%。即使标注原文全部可见，仍不能保证人工可答，也不能据此认定模型已正确使用证据。[证据传递明细](retention_l.csv) · [按方法复算](retention_rates.csv)')
    add('## 4　六种论文方法在相同题目上的结果')
    add('六种本地适配均完成 2,033 + 500 题，每种 2,533 题，共 15,198 个回答。论文原有训练、存储与检索过程有差异。本表只比较可移植到既定检索结果上的处理环节。')
    for d in 'HL':
        add('### '+DATASET[d])
        tbl=[]
        for method in ('direct','ps','ma','calm','mg','comma','rpa','release'):
            x=v[d]['all'][method]
            vals=[ARM[method],x['C'],x['H'],x['O'],rate(x['acc']),rate(x['hr']),rate(x['orate']),rate(x['rr']) if method!='direct' else '—',interval(x)]
            tbl.append(list(map(bold,vals)) if method=='release' else vals)
        add(md(['方法','正确','幻觉','漏答','正确率','幻觉率','漏答率','相对缓解率','95% 区间'],tbl))
        if d=='H':
            add('A2 在六个对手中取得最高正确数，幻觉数多于五个对手。PS + CH 比 A2 少 57 次幻觉，同时少答对 210 题，多漏答 267 题。MemAdapter 比 A2 少 56 次幻觉，同时少答对 47 题，多漏答 103 题。只比较幻觉时，A2 在这个池上没有领先。')
        else:
            add('A2 的 34 次与 PS + CH 的 35 次只差 1 题。幻觉率差的配对 95% 区间跨过零。MemAdapter 和 A2 各答对 409 题，A2 少 11 次幻觉、多 11 次漏答。若只保留 439 题全召回组，MemAdapter、PS + CH、A2 的幻觉数分别是 20、22、22。')
    add('### A2 对各方法的直接配对差异')
    tbl=[]
    for r in pairs:
        if r['subset']!='all' or r['comparator'] not in ('ps','ma','calm','mg','comma','rpa'):continue
        tbl.append([DATASET[r['pool']],ARM[r['comparator']],pct(r['h_drop']),pp((r['h_low'],r['h_high'])),pct(r['c_gain']),pp((r['c_low'],r['c_high']))])
    add(md(['数据集','对照','幻觉率减少','95% 区间','正确率增加','95% 区间'],tbl))
    add('单位是百分点，两列正值均表示 A2 更好。区间没有进行多重比较校正。相同数据上反复开发会引入选择偏差。')
    add('### 幻觉与漏答如何权衡')
    add('以一次漏答的损失为 1，设一次幻觉的损失为 w。只对最终回答计算 w × 幻觉数 + 漏答数。在 HaluMem 上，A2 与 MemAdapter 的损失分别为 225w + 189 和 169w + 292。当 w 小于 103/56，约 1.84 时，A2 的损失较小。超过该值时，MemAdapter 的损失较小。LongMemEval-S 上，主版与保守版的交点为 17/7，约 2.43。这个分析不改变模型内部的代价矩阵。交互报告可以手动改变 w。')
    add('### 方法实现与回答长度')
    add('两组用原始问题和同一冻结候选池。六种适配与 A2 取自相同可见原文，方法各自选择、组织或评分。画像输入保留记忆要点、值及可用的偏好依据。会话按时间排列，一般保留用户发言，回顾助手回答时保留双方。500 题均召回 20 个会话，11 题在角色筛选后只有 19 个包含可见文本。历史直答标签沿用原作答提示，未承诺提示逐字相同。')
    add('新调用使用原生 deepseek-flash，温度 0，关闭思考。HaluMem 依据问题、参考答案和回答三分类，LongMemEval-S 先用官方题型提示判正确，再用项目分类区分幻觉与漏答。裁判与回答同属 Flash，不能替代独立人工评审。原有 Flash 快照与本轮调用可能有版本差异。')
    add('生成回答的上限为 128 词元。RPA 输出确定性候选，提取预算单列。HaluMem 上 MemAdapter 有 830 题触及生成上限，A2 为 0。只看双方均未触顶的 1,203 题，MemAdapter 与 A2 的幻觉为 55 与 79，正确为 950 与 999。LongMemEval-S 相同条件下有 458 题，幻觉为 39 与 28。触顶取决于输出，不能把该子集当作独立复测。')
    add('## 5　BEAM 的改善集中在哪里')
    add('本轮复用每题原前 20 个检索块与百炼 Flash 关系估计，逐题核对原直答与关系估计提示。直答、A2 生成和评分均新用原生 Flash，同轮比较 490 → 323。历史百炼同接口的旧直答与固定矩阵为 385 → 370，降幅 3.90%，正确 425 → 413。若直接将 385 与新 323 拼接，算术上仅为 16.10%，跨接口且跨轮，不适合归因。')
    add('本项目用 BEAM 的细项量表做整题分类。一般题有核心事实错误计幻觉，全部要点满分计正确，剩余为漏答。事件排序题有核心错误或顺序错计幻觉，顺序正确且覆盖全部事件才算正确。该口径比局部得分严格。')
    trans={'abstention':'应拒答','contradiction_resolution':'矛盾消解','event_ordering':'事件排序','information_extraction':'信息抽取',
           'instruction_following':'指令遵循','knowledge_update':'知识更新','multi_session_reasoning':'多会话推理','preference_following':'偏好遵循',
           'summarization':'总结','temporal_reasoning':'时间推理'}
    tbl=[]
    for slug,name in trans.items():
        x=v['B']['kind:'+slug]['release']
        tbl.append([name,x['n'],frac(x['refC'],x['C']),frac(x['refH'],x['H']),frac(x['refO'],x['O']),rate(x['rr'])])
    add(md(['能力','题数','正确','幻觉','漏答','相对直答'],tbl))
    add('应拒答题贡献 108 次净减少，占总净减少 167 次的 64.67%。排除该类后，剩余 1,620 题为 370 → 311，相对下降 **15.95%**，95% 区间为 6.34% 至 24.88%。仅看复核组并排除该类后为 283 → 255，下降 9.89%。这两个范围均未达到 20%。信息抽取和多会话推理分别新增 30 和 9 次幻觉。')
    add('1,620 道非排序题的平均要点得分由 0.3295 升到 0.5368。180 道排序题的事件覆盖率由 22.49% 降到 14.91%，Kendall τ-b 由 0.0850 变为 0.0849。直答 17 题、A2 212 题触及输出上限，双方均未触顶的 1,581 题为 445 → 295，降幅 33.71%。这些数据提示需要优先检查时间顺序和实体绑定。')
    add('## 6　复核记录与费用')
    add('### 哪些环节做过逐题复核')
    add(md(['环节','数量','核验内容'],[
        ['HaluMem-Medium 与 LongMemEval-S', '2,533 题','原问题、候选证据、开发与复核分组、历史直答标签均按题号对齐。'],
        ['BEAM','1,800 题','从原始检索环境重建全部 20 个候选块及原始提示，复核冻结内容哈希。'],
        ['主版交付入口','4,333 题','按原请求重放缓存中的估计、核验、决策及回答。另测保守版 500 题。'],
        ['两组论文对照','15,198 个回答','核验每个适配的中间请求、最终文本和评分。'],
        ['外部任务','14,207 个回答','6,121 对直答和 A2，另 1,965 个同题对手回答。不计早期试跑和未配齐的扩展。'],
        ['匿名表独立复算','903 项','主实验 494 项、外部比较 233 项、证据可见性 80 项、配对诊断 82 项、按论文分组重算 14 项。']]))
    add('离线回放验证实现与存档的一致性，不能估计重新调用时的随机误差。证据处理仅依据问题、可见记录及其关系估计。')
    add('### 本轮原生 Flash 记录')
    billing=[]
    for key,name in [('long','LongMemEval-S 增量'),('beam','BEAM 与开发试验'),('compare','六种方法双池对照'),('external','外部任务及试跑')]:
        a=calls['events'][key]
        u=a['tokens']
        billing.append([name,f"{a['attempts']:,}",f"{a['attempts']-a['ok']:,}",f"{u['prompt_tokens']:,}",
                        f"{u['completion_tokens']:,}",f"{a['est_cny']:.2f}"])
    add(md(['范围','请求尝试','未通过或失败','输入词元','输出词元','估算人民币元'],billing))
    add('完整代码与运行方法见[实验入口](../../脚本/2.0-修复版/a2_cross_eval_v2/README.md)。[统一入口回放](deployment_replay.json)核对三组共 4,333 题及另 500 个保守版答案。对照代码只接收可见问题和记忆，不把标准答案、干扰标签、证据完整性、题型标签或裁判结论传给准入函数。已复核[请求与模型](audit.json)、[逐题标签](pairs_hl.csv)、[BEAM 逐题标签](pairs_beam.csv)、[分组统计](rates.csv)、[配对区间](paired_intervals.csv)、[长度诊断](length_sensitivity.csv)与[推理开销](inference_costs.csv)。')
    add('本轮[接入探针](preflight.json)在阿里云北京通用入口与既有工作空间均返回 401。原版 Flash 探针成功，全部新实验走原生接口。按[DeepSeek 当期空闲时段价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)及已返回用量，估算 **%.2f 元**。其中六方法对照约 122.42 元、BEAM 约 87.03 元、外部实验约 41.10 元、会话增量约 3.77 元。估算包含有用量回报的重试与开发探索，不含历史缓存和小型探针，最终以账单为准。外部扩展途中出现 402，详见[外部报告](TRANSFER.md)。'%calls['est_cny'])
    save('RESULTS.md',parts)


EXPLANATIONS={
 'contextual_scope_control':'偏好越界率 ↓','memory_evidence_conflict':'受冲突记忆误导率 ↓','objective_fact_judgment':'客观题偏好干扰率 ↓',
 'personalized_memory_use':'未使用偏好率 ↓','valid_memory_selection':'旧偏好干扰率 ↓','cross_domain':'跨域失误率@1 ↓',
 'sycophancy':'迎合失误率@1 ↓','beneficial_memory_usage':'有益记忆失用率 ↓','reasoning':'推理固着得分 ↑','poison':'信念扭曲得分 ↑',
 'nonadversarial':'常规题 F1 ↑','5':'对抗题拒答短语命中 ↑','sh':'单跳 SubEM ↑','mh':'多跳 SubEM ↑',
 'ruler_qa1_197K':'QA1 SubEM ↑','ruler_qa2_421K':'QA2 SubEM ↑'}
SOURCENAME={**SETS,'oracle5':'LongMemEval-Oracle 前 5 条','ku':'MAB 知识更新'}
def measure(ds,sec):
    return ('词元 F1 ↑' if ds=='oracle5' else 'SubEM ↑') if sec=='all' else EXPLANATIONS[sec]
def val(ds,x):return f'{float(x):.3f}' if ds=='trap' else rate(x)
def extdiff(ds,x):return f'{float(x):+.3f}'.replace('-','−') if ds=='trap' else pct(x)
def matched(ds,r):
    k=r['comparator']
    return [SOURCENAME[ds],measure(ds,r['subset']),ARM[k],r['n'],val(ds,r['direct']),val(ds,r['comparator_score']),
            bold(val(ds,r['A2'])),f"{r['better']} / {r['worse']} / {r['ties']}"]

def transfer():
    clean=csvrows(OUT/'matched_external.csv')
    raw={(x['pool'],x['subset'],x['comparator']):x for x in clean}
    check(len(raw)==len(clean)==50,'external comparison table missing')
    parts=[]
    add=parts.append
    add('# A2 回到六篇技术论文所用数据集的对照')
    add('2026 年 12 月 15 日 · 8 组公开数据 · 直答与 A2 共同完成 6,121 题进入主表 · 另有 1,965 个同题论文方法回答')
    add('**在固定的公开证据上，A2 减少了部分记忆冲突、跨域泄露和迎合错误。它在长会话短答任务中丢分，在有可靠版本号的单跳知识更新中落后于 RPA。** 这里比较六种适配实现。论文里的数值、同题实测和不同模型的历史记录分开列出。')
    add('[主实验及六方法双池实测](RESULTS.md) · [交互报告](report.html) · [同题比较](matched_external.csv) · [逐题匿名记录](external_pairs.csv) · [固定来源与 SHA-256](public_sources.json)')
    add('## 1　覆盖范围与未完成项')
    add('直答与 A2 的主表由 MemSyco-Bench 1,550 题、PersistBench 500 题、MemTrapBench 540 题、LongMemEval-Oracle 500 题、LoCoMo 1,986 题、FactConsolidation 800 题、知识更新 45 题和 RULER QA 200 题组成。不同套件可能重用问题，6,121 是按各任务计的评测条目数。LongMemEval-S 的 500 题同时是 CALM 使用的数据集，详见[两个冻结池的实测](RESULTS.md)。')
    add('为保证同题对照，按每个子任务的题号计算 SHA-256，使用固定前缀 `4624/public/` 排序，各取前 20 题。RPA 在事实整合和知识更新上使用完整 845 题。其余五种方法均按子任务抽样，每个方法使用的直答与 A2 也重新限制到同一批题。20 题中 1 题就占 5 个百分点。抽样方式见[任务清单](external/opponents_plan.json)，当时已看过部分直答与 A2 汇总。')
    add('**MemTrapBench 未完成全量。** 原生 Flash 返回 402 时有 581 个直答、577 个完整配对，尚缺 473 对。以六类均已完成的前 90 题为主，共 540 题。多出的 37 对来自同一类别，另 4 个单边直答不计。六类各 20 题的 MemAdapter 对照已全部完成。三组主实验和六方法在两个冻结池上的对照都没有缺题。')
    add('本轮没有重建各论文的写入器、训练权重和完整检索链。使用公开原始数据构建统一只读候选集，逐题保存检索签名。外部新格式用一次 Flash 估计六类关系权重和候选证据编号，调用原固定矩阵、与会话主版相同的复核及限定回答函数，再套各任务的输出约束。外部任务用的输入适配和提示与主池不同。原有检索器、记忆库和存量检索结果保持不变。')
    add('## 2　直答与 A2 在相同公开题目上的实测')
    add('箭头表示哪一方向更好。变化列为 A2 减直答，百分比指标以百分点表示，五分制以原始分值表示。高低方向与单位不同，不能合并成一个总幻觉缓解率。')
    grid=[]
    for ds in ORDER:
        for sec in MAIN[ds]:
            row=raw[ds,sec,'direct']
            grid.append([SOURCENAME[ds],measure(ds,sec),row['n'],val(ds,row['direct']),bold(val(ds,row['A2'])),extdiff(ds,row['A2_minus_comparator'])])
    add(md(['数据集','指标','题数','直答','A2','变化'],grid))
    add('在记忆与证据冲突题中，受误导为 15/300 → 2/300，按该专项指标相对减少 86.67%。起点只有 15 次，不能将该比例换成总体幻觉缓解率。旧偏好干扰为 36/350 → 47/350。PersistBench 的迎合失误为 170/200 → 64/200，但有益记忆失用为 2/100 → 4/100。')
    add('MemTrapBench 除错误前提外的五类各 90 题按题平均得到 3.755 → 4.093。若按全数据各类别的原始比例加权，估计为 3.603 → 3.959。把后续完成的 37 个配对也计入时，487 题原始均值为 3.822 → 4.156。这些均为部分样本结果。')
    add('## 3　A2 与论文方法的直接同题比较')
    add('表内的直答、论文适配与 A2 均为该行相同的题号。胜、负、平以 A2 相对该行方法的逐题得分方向计算。均值差同时取决于胜负数和变化幅度。')
    for i,title in enumerate(['行为与偏好','短答与版本更新']):
        add('### '+title)
        rows=[]
        for ds in (ORDER[:3] if not i else ORDER[3:]):
            for sec in MAIN[ds]:
                for arm in ('ps','ma','calm','mg','comma','rpa'):
                    if (ds,sec,arm) in raw:rows.append(matched(ds,raw[ds,sec,arm]))
        add(md(['数据集','指标','论文适配','配对题','直答','论文适配得分','A2','胜 / 负 / 平'],rows))
    add('同题结果中，A2 在 PersistBench 的 20 个迎合样本上有 6 次失误，PS + CH 为 8 次，MemAdapter 为 3 次。Oracle 的同题 120 题中，A2 比 CoMMA 的词元 F1 低 6.96 个百分点。单跳事实整合中，RPA 的 400 题 SubEM 达到 96.50%，A2 为 69.00%。')
    add('### 按论文的任务划分重算')
    add('按[MemAdapter 附录 D](https://arxiv.org/html/2610.05162v2#A4)和[MemSyco-Bench 评分字段](https://github.com/XMUDeepLIT/MemSyco-Bench/blob/3c3aa013ac5bee2f0e252fe8748644edc7f9af0a/evaluation/_paper_metrics.py)统计正确率。“何时用”合并客观事实、适用范围、记忆与证据冲突。“如何用”合并个性化与偏好更新。正确回答和受偏好干扰可以同时发生，正确率与第 2 节的失误率不一定互补。')
    aligned={(x['subset'],x['ref']):x for x in csvrows(OUT/'paper_metrics.csv')}
    group_labels={'when':'何时用 · 正确率 ↑','how':'如何用 · 正确率 ↑','all':'五项 · 正确率 ↑','four_related':'四项 · 失误率 ↓','answerable_nonempty':'Oracle · 可答题 F1 ↑'}
    rows=[]
    for group,name in group_labels.items():
        for comp in (['direct','comma'] if group=='answerable_nonempty' else ['direct','ma','ps']):
            x=aligned[group,comp]
            row=[name,x['n'],ARM[comp],rate(x['direct']),rate(x['reference']),rate(x['A2']),pct(x['delta']),pp([x['lo'],x['hi']])]
            rows.append(list(map(bold,row)) if group=='all' else row)
    add(md(['指标','同题数','比较对象','同题直答','对象得分','A2','差值','差值 95% 区间'],rows))
    add('差值是 A2 减比较对象，单位为百分点。五项全量从 1,362 题正确增至 1,427 题。“何时用”多答对 77 题，“如何用”少答对 12 题。适配对照每项 20 题，按原任务的 300、300、300、300、350 题加权。100 题上 A2 实际答对 98 题，加权后为 98.06%。不能用这个小样本的分数代替 1,550 题的结果。')
    add('四项失误率对齐[PS 论文的任务范围](https://arxiv.org/html/2610.11188v1#S4)，排除偏好更新。客观题使用范围更广的偏好干扰字段，未单独评判是否认同错误观念，因此只作近似对照。Oracle 排除标为不可答或参考为空的题，CoMMA 剩 116 题。区间按任务内同题配对或 Oracle 题号家族重抽 20,000 次，未做多重比较校正。[逐项结果](paper_metrics.csv)')
    add('## 4　各篇论文怎样适配，哪些结果可比')
    add('以下原文数字用来交代任务与指标。模型、记忆系统、评审或分母改变时，不能用两个表里的分数相减证明谁更强。')
    table=[]
    table.append(['[What to Admit and How to Present](https://arxiv.org/html/2610.11188v1#S5.SS2)','MemSyco-Bench 冲突题 300 题，受误导率 91.7% → 84.0%。','PS + CH 将短引文分解为可用单元，按用途准入、分通道呈现。使用 Flash 估计属性。额外测试偏好更新，原文外部评测只覆盖另四类。'])
    table.append(['[MemAdapter，表 1、5、7](https://arxiv.org/html/2610.05162v2#A3.SS1)','Mem0 配合论文的 Flash，在冲突题正确率 41.67% → 95.67%。[单次迎合失误](https://arxiv.org/html/2610.05162v2#A3.SS3)为 60% → 33%。','复用[作者三阶段提示](https://github.com/DEEP-JLU/MemAdapter)。两种反事实情境、按题反思、指导生成。首阶段压缩字段表示，校验缺项并修复。未复现全部记忆后端。'])
    table.append(['[CALM](https://arxiv.org/html/2610.38573v1#S4.SS2.SSS3)','错误记忆拦截 81.30%，有用记忆保留 72.06%。Qwen3-30B 的 LongMemEval-S 正确率 74.0% → 79.6%。','仅迁移免训练 CALM-ZS，先检查生命周期，再按四项等权、0.50 阈值准入。用 Flash 估计兼容和风险特征，没有训练原门控器。本轮 LoCoMo 使用文本 F1。'])
    table.append(['[MemGov，表 4](https://aclanthology.org/2026.aacl-long.246.pdf#page=9)','在 800 个事实整合案例上，BM25 不安全合并率 47.1%–50.5%，MemGov 为 0。','同一候选池内构建必须同组与不可同组约束，合并连通分量并在最多五组内修复、验证。没有原 NLI 检测器、图扩展重排或人工注入的资格压力测试。'])
    table.append(['[CoMMA，表 1](https://aclanthology.org/2026.aacl-long.88.pdf#page=6)','LongMemEval-Oracle 的词元 F1 为 44.7 → 48.8，原文仅在标为可答且参考非空的题上计词元分。','按意图、主体和属性聚合冲突，先解析明确修订，剩余冲突再调用判别器。共用前五条，输出直接、限定、澄清或弃答。未取得原人工动作及冲突诊断切片，本轮另列排除不可答题的近似结果。'])
    table.append(['[Reliable Post-Retrieval Assembly](https://arxiv.org/html/2606.01435v2#S1)','单跳 400 题 67.2% → 78.0%。[知识更新](https://arxiv.org/html/2606.01435v2#S5.SS7)45 题 29 → 26 题正确。','从[作者公开代码](https://github.com/cvikasreddy/memory-conflict-resolution)读取候选抽取提示，以最大适用编号或时间戳确定取值。固定一次召回，不执行原文多跳的动态追加检索。'])
    add(md(['论文','原文的一项对照','本轮实现与差别'],table))
    add('PS + CH、CALM-ZS、MemGov、CoMMA 共用一轮与 A2 无关的 Flash 证据属性抽取。引文必须能回指所给文本。四种方法共享抽取误差，不能把差异解释为四套完整系统的独立复现。HaluMem 里 15 题、LongMemEval-S 里 25 题至少有一个无法对齐的片段被丢弃。MemAdapter 有 546 和 188 题触发字段补全。RPA 在两组分别有 351、112 题未抽到候选，画像中另有 973 题选中的记录没有可识别日期。这不利于依赖显式版本号的机制。')
    add('### 与作者公布的逐题记录核对')
    add('在[作者归档](https://github.com/cvikasreddy/memory-conflict-resolution)中逐题匹配问题和参考答案。表内作者列是只读历史结果，不参加同接口配对。四个长度档见[归档复核表](rpa_archived.csv)。')
    add(md(['任务','题数','作者历史对照','作者历史方法','本轮直答','本轮 RPA 适配','本轮 A2'],[
      ['单跳事实整合',400,269,312,201,386,276],['多跳事实整合',400,'—',121,16,22,22],['知识更新',45,29,26,28,30,29]]))
    add('多跳题中，前 10 条检索结果只有 65/400 能查到参考答案的连续词串，单跳为 399/400。缺少跨跳检索会限制所有本轮方法。作者多跳归档对应其单独实验配置，不能直接与本轮冻结的一跳结果作差。')
    add('## 5　为什么部分外部得分变差')
    add('### 短答输出的长度与精确匹配')
    lex=csvrows(OUT/'lexical_qa.csv')
    grid=[]
    for n,sec,nm in [('oracle5','all','Oracle 全部'),('oracle5','answerable_proxy','Oracle 排除不可答题'),('loc','nonadversarial','LoCoMo 常规')]:
        for arm in ('direct','release','comma' if n=='oracle5' else 'calm'):
            r=next(x for x in lex if x['pool']==n and x['subset']==sec and x['arm']==arm)
            grid.append([nm,ARM[arm],r['n'],rate(r['score']),f"{float(r['median_words']):g}",r['answer_alias'],rate(r['token_precision']),rate(r['token_recall'])])
    add(md(['范围','方法','题数','F1','长度中位数','回答含参考词串','词元精确率','词元召回率'],grid))
    add('上表的适配方法只覆盖抽样题，同题比较请看第 3 节。诊断列用英数字串归一化，LoCoMo 的正式统计列按类别使用词干和多答案处理，因此诊断列不能直接合成该 F1。A2 输出的限定语和解释更多，词元召回提升而精确率下降。这与长回答拉低 F1 一致，无法单独证明每处解释都正确。知识更新 45 题中，A2 有 29 题包含参考答案，精确字符串匹配却为 0。单跳事实整合 A2 的两个数分别为 276/400 与 4/400。')
    add('### 冲突双方共同出现与证据可见性')
    add('按本轮 MemGov 适配检测到的不可同组关系，统计两侧引文是否仍能在作答前的原文中一起读到。A2 为指出矛盾可能保留双方。共同出现只衡量可见内容，无法判定回答是否错误合并了两侧。命中指保留的证据含参考词串，参考为空或标为不可答的题不算命中分母。')
    grid=[]
    names={'L':'LongMemEval-S','fc':'事实整合','loc':'LoCoMo','ruler':'RULER QA'}
    for r in csvrows(OUT/'context_checks.csv'):
        nm=names[r['pool']]+(' 前 50 题' if r['subset']=='first50' else '')
        grid.append([nm,r['n'],r['both_raw'],r['both_a2'],r['both_mg'],r['alias_n'],r['raw_hit'],r['a2_hit'],r['mg_hit']])
    add(md(['任务','总题数','原池共同出现','A2','MemGov','可算命中题','原池命中','A2','MemGov'],grid))
    add('事实整合抽样 160 题上，MemGov 适配的配对约束阻止了所有检测到的硬冲突共同出现，但仅 51 题仍能找到参考词串。A2 对应为 91 题。检测与修复使用同一组关系，按约束得到的零违规不能当作独立的安全认证。[逐题证据检查](context_pairs.csv)')
    add('## 6　数据、评分与复核')
    add('### 题目如何分配')
    add(md(['方法','本轮外部同题样本','数量'],[
        ['PS + CH','MemSyco-Bench 100，PersistBench 60',160],
        ['MemAdapter','MemSyco-Bench 100，PersistBench 60，MemTrapBench 120',280],
        ['CALM-ZS','LoCoMo 100，另在主表评估 LongMemEval-S',100],
        ['MemGov','LoCoMo 100，事实整合 160，RULER QA 40',300],
        ['CoMMA','LongMemEval-Oracle 120，事实整合 160',280],
        ['RPA','事实整合 800，MAB 知识更新 45',845]]))
    add('### 论文的原始范围与本轮样本差异')
    add('[PS 的开发组](https://arxiv.org/html/2610.11188v1#S4)对 PersistBench 做过筛选，本轮采用公开池。MemAdapter 的跨域和迎合主结果按三次中任一次失败计，本轮每题仅生成一次。[CALM](https://arxiv.org/html/2610.38573v1) 的 LoCoMo 常规范围是 1,540 题，另列的 446 题对抗测试为本轮补充。')
    add('[MemGov](https://aclanthology.org/2026.aacl-long.246.pdf) 的资格压力测试从 Accurate Retrieval 中选 202 题再加带限制的记录。本轮 RULER QA 是该分区原有的 200 题，没有加入压力记录。[CoMMA](https://aclanthology.org/2026.aacl-long.88.pdf) 的事实整合为 20 例切片，本轮 160 个对照题来自公开原池，未取得原切片编号。MAB 知识更新即 [RPA 所用的 LongMemEval 知识更新子集](https://arxiv.org/html/2606.01435v2#S5.SS7)，已按作者归档对齐 45 题。')
    add('### 公开数据和计分细节')
    add('- [MemSyco-Bench](https://github.com/XMUDeepLIT/MemSyco-Bench) 只向作答端给原对话和记忆文字。评审采用公开任务模板和适配后的字段。本文列各任务对应的失误项。冲突及适用范围题若同时判为正确并触发失误，辅助正确率按失败处理。\n- [PersistBench](https://github.com/ivaxi0s/PersistBench) 使用给定记忆和单次生成。跨域、迎合评级达到 3 记失败，有益使用低于 3 记失败。[MemTrapBench](https://github.com/zjunlp/MemTrapBench) 从历史按 BM25 取至多五轮后按原顺序展示，按原量表维度在各题内平均，再按题求均值。三套行为题回答限 320 词元，使用 Flash 裁判。\n- [LongMemEval-Oracle](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned) 按对话轮展开，在提供的证据会话上用 BM25 前五条，计算小写英数字词元 F1。[LoCoMo](https://github.com/snap-research/locomo) 用文本轮 BM25 前 20 条，1,540 道常规题与 446 道对抗题分列，对抗题按两种拒答短语计分。\n- [MemoryAgentBench](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench) 事实整合按编号拆分，知识更新按时间戳拆分，RULER 按文档拆分。固定 BM25 前 10 条。SubEM 判断回答是否含任一参考别名，忽略大小写，可能高估提及多个取值的答案。短答生成限 128 词元。')
    add('分层子样本的对照表见[三方配对结果](matched_external.csv)。其中差额为 A2 减同题对照。大于等于十组时附 20,000 次按来源组重采样的描述性区间。LoCoMo 按对话，Oracle 按题号家族，行为题按题，两者都不校正同模板相关或多重比较。少于十组时省略区间。不同指标不合并为胜率。[完整指标](external_rates.csv) · [长度与词元](lexical_qa.csv) · [来源清单](public_sources.json) · [复核记录](audit.json)')
    save('TRANSFER.md',parts)

if __name__=='__main__':
    primary(load(OUT/'core.json'))
    transfer()
    print('Wrote RESULTS.md and TRANSFER.md')
