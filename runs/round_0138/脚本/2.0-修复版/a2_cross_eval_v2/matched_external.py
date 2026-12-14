"""Add a direct control on each paper sample using anonymized records only."""
from __future__ import annotations
from engine import OUT,table,check
from check_tables import groups,csvrows
from collections import defaultdict
from statistics import mean
from math import isclose
import numpy as np

def interval(rows,seed=4624,iters=20000):
    groups=defaultdict(list)
    for group,ref,value in rows:groups[group].append(value-ref)
    g=len(groups)
    if g<10:return None,None
    rng=np.random.default_rng(seed)
    arr=np.array([[len(v),sum(v)] for k,v in sorted(groups.items())],float)
    boot=[]
    for i in range(0,iters,500):
        draws=rng.multinomial(g,np.full(g,1/g),size=min(iters-i,500))@arr
        boot.append(draws[:,1]/draws[:,0])
    return list(np.quantile(np.concatenate(boot),[.025,.975]))

def main():
    by=defaultdict(dict)
    for x in csvrows(OUT/'external_pairs.csv'):
        for sec in groups(x['pool'],x['subset']):
            by[x['pool'],sec].setdefault(x['case'],{'group':x['group']})[x['arm']]=float(x['score'])
    out=[]
    for z in csvrows(OUT/'external_rates.csv'):
        if z['main']!='1':continue
        pool,sub,a=z['pool'],z['subset'],z['ref']
        subdata=by[pool,sub]
        part=[v for k,v in sorted(subdata.items()) if a in v]
        n=len(part)
        check(int(z['n'])==n,'unpaired')
        direct=mean(v['direct'] for v in part)
        method=mean(v[a] for v in part)
        a2=mean(v['release'] for v in part)
        check(isclose(method,float(z['reference']),abs_tol=1e-12) and isclose(a2,float(z['value']),abs_tol=1e-12),'unmatched means')
        triples=[(v['group'],v[a],v['release']) for v in part]
        lo,hi=interval(triples)
        out.append(dict(pool=pool,subset=sub,metric=z['metric'],higher_is_better=int(z['metric']!='failure'),
                        comparator=a,n=n,total=len(subdata),direct=direct,comparator_score=method,A2=a2,
                        A2_minus_comparator=a2-method,lo=lo,hi=hi,groups=len(set(x[0] for x in triples)),
                        better=z['better'],worse=z['worse'],ties=z['ties']))
    table(OUT/'matched_external.csv',out)
    print('Verified paired direct controls',len(out),'including',sum(x['comparator']!='direct' for x in out),'adaptation comparisons')
if __name__=='__main__':main()
