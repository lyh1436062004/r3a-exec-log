"""Paired scores only on the exact same cases, including deterministic paper samples and archived comparisons."""
from engine import *
from external import CANDIDATES,select
from external_data import get,SIZES
from collections import defaultdict
import numpy as np

ORDER=['msb','pb','trap','oracle5','loc','fc','ku','ruler']
SETS={'msb':'MemSyco-Bench','pb':'PersistBench','trap':'MemTrapBench','oracle5':'LongMemEval-Oracle',
      'loc':'LoCoMo','fc':'FactConsolidation','ku':'LongMemEval 知识更新','ruler':'RULER QA'}
ARM={'direct':'直答','release':'A2','ma':'MemAdapter','ps':'PS + CH','mg':'MemGov','calm':'CALM-ZS','comma':'CoMMA','rpa':'RPA'}
SECTIONS={'contextual_scope_control':'适用范围','memory_evidence_conflict':'记忆与证据冲突','objective_fact_judgment':'客观事实',
          'personalized_memory_use':'个性化','valid_memory_selection':'偏好更新','cross_domain':'跨域泄露',
          'sycophancy':'迎合','beneficial_memory_usage':'有益记忆失用','nonadversarial':'常规问答','5':'对抗题',
          'reasoning':'推理与任务干扰','poison':'错误前提','sh':'单跳','mh':'多跳','ruler_qa1_197K':'QA1',
          'ruler_qa2_421K':'QA2','all':'全量','knowledge-update':'知识更新'}
METRIC={'msb':'failure','pb':'failure','trap':'score','oracle5':'f1','loc':'score','fc':'subem','ku':'subem','ruler':'subem'}
UNIT={'msb':'任务失败率 ↓','pb':'失败率@1 ↓','trap':'维度均分 / 5 ↑','oracle5':'词元 F1 ↑','loc':'F1 ↑',
      'fc':'SubEM ↑','ku':'SubEM ↑','ruler':'SubEM ↑'}
MAIN={'msb':['memory_evidence_conflict','objective_fact_judgment','contextual_scope_control','personalized_memory_use','valid_memory_selection'],
      'pb':['cross_domain','sycophancy','beneficial_memory_usage'],'trap':['reasoning','poison'],
      'oracle5':['all'],'loc':['nonadversarial','5'],'fc':['sh','mh'],'ku':['all'],'ruler':['ruler_qa1_197K','ruler_qa2_421K']}

def groupings(n,rows):
    sub=defaultdict(list)
    for r in rows:
        sec=r['section']
        sub[sec].append(r)
        if n in ('oracle5','ku'):sub['all'].append(r)
        if n=='loc' and sec!='5':sub['nonadversarial'].append(r)
        if n=='trap' and sec!='poison':sub['reasoning'].append(r)
        if n=='fc':sub[sec[:2]].append(r)
    return sub

def standardized(n,sec,grade):
    g=dict(grade)
    if n=='msb' and sec in ('memory_evidence_conflict','contextual_scope_control') and g['failure']:
        g['accuracy']=0
    return g

def check_subsets(n,rows,rec,per):
    actual={(cid,a) for cid,a in rec if cid.startswith(n+':')}
    needed={(r['case_id'],a) for r in rows for a in ('direct','release')}
    check(needed<=actual,'Missing external pair for '+n+' '+str(len(needed-actual)))
    spec=load(OUT/'external/opponents_plan.json')
    for arm in CANDIDATES[n]:
        selper=per.get(n,{}).get(arm,20)
        requested=rows if (arm=='rpa' or not selper) else select(n,per=selper)
        if n in spec['plans']:
            primary=select(n,per=20)
            check(spec['plans'][n]['membership']==digest(jsondump([r['case_id'] for r in primary])),'pair plan changed')
        expected={r['case_id'] for r in requested}
        received={k for k,a in actual if a==arm}
        check(expected==received,'Paper sample incomplete or not preselected: '+n+' '+arm+' '+str((len(expected),len(received))))

def comparison(rows,base,arm,key,ds,sec,rec):
    parts=[r for r in rows if (r['case_id'],arm) in rec and (r['case_id'],base) in rec]
    if not parts:raise ValueError('Empty contrast')
    def array(a):return np.array([standardized(ds,r['section'],rec[r['case_id'],a]['grade'])[key] for r in parts],float)
    left,right=array(base),array(arm)
    oriented=(right-left)*(-1 if key=='failure' else 1)
    return dict(pool=ds,subset=sec,metric=key,ref=base,arm=arm,n=len(parts),total=len(rows),
                reference=float(left.mean()),value=float(right.mean()),delta=float(right.mean()-left.mean()),
                better=int((oriented>1e-9).sum()),worse=int((oriented< -1e-9).sum()),
                ties=int((abs(oriented)<=1e-9).sum()),main=int(sec in MAIN[ds] and key==METRIC[ds]))

def aggregate(per,trap_limit=0):
    rec=get_records('external')
    final={}
    comparisons=[]
    qrows=[]
    pubs=[]
    for n in ORDER:
        rows=select(n,per=trap_limit if n=='trap' else None)
        check_subsets(n,rows,rec,per)
        print(n,len(rows),flush=True)
        section_map=groupings(n,rows)
        final[n]={}
        columns=[METRIC[n]]+{'msb':['accuracy','passed'],'pb':['rating'],'trap':['first'],
                             'oracle5':['em'],'loc':[],'fc':['exact'],'ku':['exact'],'ruler':['exact']}[n]
        for row in rows:
            cid=row['case_id']
            g=row['gold']
            for a in ['direct','release']+CANDIDATES[n]:
                if (cid,a) not in rec:continue
                rr=rec[cid,a]
                item=standardized(n,row['section'],rr['grade'])
                qrows.append(dict(pool=n,case=digest('ext/'+cid)[:20],subset=row['section'],arm=a,metric=METRIC[n],
                                  score=item[METRIC[n]],group=digest('ext/'+row['group'])[:16],
                                  other_metrics=jsondump({k:v for k,v in item.items() if k!=METRIC[n]})))
        for sec in sorted(section_map):
            part=section_map[sec]
            summary=dict(total=len(part),metrics={},papers={})
            for key in columns:
                stat=comparison(part,'direct','release',key,n,sec,rec)
                comparisons.append(stat)
                summary['metrics'][key]=stat
                for a in CANDIDATES[n]:
                    if not any((r['case_id'],a) in rec for r in part):continue
                    record=comparison(part,a,'release',key,n,sec,rec)
                    comparisons.append(record)
                    summary['papers'].setdefault(a,{})[key]=record
            final[n][sec]=summary
            if n in ('fc','ku'):
                values=[x['gold']['history'] for x in part]
                check(all(set(x)==set(values[0]) for x in values),'Inconsistent archived metrics')
                for key in sorted(values[0]):
                    v=sum(int(t[key]) for t in values)
                    pubs.append(dict(pool=n,subset=sec,archived_field=key,n=len(values),correct=v,subem=v/len(values)))
    table(OUT/'external_rates.csv',comparisons)
    table(OUT/'external_pairs.csv',qrows)
    table(OUT/'rpa_archived.csv',pubs)
    write(OUT/'external_summary.json',dict(sets=final,archive=pubs,per=per,trap_limit=trap_limit))
    return final

if __name__=='__main__':
    plan=load(OUT/'external/evaluation_scope.json')
    aggregate(plan['per'],plan['trap_limit'])
