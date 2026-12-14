"""Supplementary protocol alignment for the MemSyco-Bench tasks and LongMemEval-Oracle.

All joins occur after generation and grading. No change to any decision or label.
"""
from collections import Counter,defaultdict
import json
import numpy as np
from engine import OUT,check,table,digest
from external_data import get
from check_tables import csvrows
from matched_external import interval

WHEN=('objective_fact_judgment','contextual_scope_control','memory_evidence_conflict')
HOW=('personalized_memory_use','valid_memory_selection')
MSB={k:350 if k=='valid_memory_selection' else 300 for k in WHEN+HOW}
CATEGORIES={'when':WHEN,'how':HOW,'all':WHEN+HOW,'four_related':WHEN+HOW[:1]}

def weighted(rows,sections,metric,ref,seed=4624):
    # Expand equally sampled strata to their published sizes without duplicating observations.
    draws=np.zeros(20000)
    rng=np.random.default_rng(seed)
    point=np.zeros(3)
    total=sum(MSB[sec] for sec in sections)
    n=0
    for sec in sections:
        part=[v for _,v in sorted(rows.items()) if v['section']==sec and ref in v]
        x=np.array([[v[a][metric] for a in ('direct',ref,'release')] for v in part],float)
        k=len(part)
        check(k==(MSB[sec] if ref=='direct' else 20),'wrong stratum')
        w=MSB[sec]/total
        n+=k
        point+=x.mean(0)*w
        vals,counts=np.unique(x[:,2]-x[:,1],return_counts=True)
        draws+=(rng.multinomial(k,counts/k,20000)@vals)*w/k
    low,high=np.quantile(draws,[.025,.975])
    return dict(n=n,full_population=total,direct=point[0],reference=point[1],A2=point[2],
                delta=point[2]-point[1],lo=low,hi=high)

def run():
    cases=defaultdict(dict)
    for r in csvrows(OUT/'external_pairs.csv'):
        ds=r['pool']
        if ds not in ('msb','oracle5'):continue
        v=cases[ds].setdefault(r['case'],{'section':r['subset'],'group':r['group']})
        key=r['arm']
        check(key not in v,'duplicate external arm')
        v[key]={r['metric']:float(r['score']),**json.loads(r['other_metrics'])}
    pool=cases['msb']
    check(Counter(v['section'] for v in pool.values())==MSB,'MemSyco sizes')
    check(all(('ps' in v)==('ma' in v) for v in pool.values()),'unequal paper samples')
    results=[]
    for name,sections in CATEGORIES.items():
        metric='failure' if name=='four_related' else 'accuracy'
        for ref in ('direct','ma','ps'):
            row=weighted(pool,sections,metric,ref)
            results.append(dict(pool='msb',subset=name,metric=metric,ref=ref,**row))
    oracle=cases['oracle5']
    flags=[]
    for item in get('oracle5'):
        case=digest('ext/'+item['case_id'])[:20]
        g=item['gold']
        eligible=bool(not g['original_question_id'].endswith('_abs') and str(g['answer']).strip())
        flags.append(dict(case=case,answerable_nonempty=int(eligible)))
        oracle[case]['eligible']=eligible
    check(len(oracle)==len(flags)==500 and sum(x['answerable_nonempty'] for x in flags)==470,'Oracle alignment')
    table(OUT/'oracle_eligibility.csv',flags)
    for ref in ('direct','comma'):
        part=[v for _,v in sorted(oracle.items()) if v['eligible'] and ref in v]
        x,y,z=[sum(v[a]['f1'] for v in part)/len(part) for a in ('direct',ref,'release')]
        lo,hi=interval([(v['group'],v[ref]['f1'],v['release']['f1']) for v in part])
        results.append(dict(pool='oracle5',subset='answerable_nonempty',metric='f1',ref=ref,n=len(part),
                            full_population=470,direct=x,reference=y,A2=z,delta=z-y,lo=lo,hi=hi))
    table(OUT/'paper_metrics.csv',results)
    for r in results:
        print(r['subset'],r['ref'],r['n'],*(f"{r[k]:.2%}" for k in ('direct','reference','A2','lo','hi')))
if __name__=='__main__':run()
