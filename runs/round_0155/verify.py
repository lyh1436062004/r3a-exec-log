"""Offline independent recheck from only the anonymized export; standard library."""
import json,csv,hashlib,math
from collections import Counter
from pathlib import Path
P=Path(__file__).resolve().parent
def records(fn):
    with (P/fn).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def load(fn):
    return json.loads((P/fn).read_text(encoding='utf8'))
def get(s,arm,t,k,d):
    # derive directly from three conditional percentages, compare via explicit matrix
    r,v,c=s
    if arm=='A':return 'X' if min(r,v)<50 else 'R' if c>50 else 'P'
    p,q=r*v*(100-c)/1e6,r*v*c/1e6
    if arm=='B':return 'X' if max(p,q)+1e-10<t else 'R' if q>p else 'P'
    m=(1-t)/t
    cv=[[0,1+m*k+d,1],[1+m,0,1],[m,m*k,0]]
    loss=[round(sum(x*y for x,y in zip(row,[p,q,1-p-q])),9) for row in cv]
    order=[1,0,2] if abs(p-q)>1e-9 else [0,1,2]
    return 'PRX'[min(order,key=lambda j:loss[j])]
if __name__=='__main__':
    w=load('direct_locked.json')['choice']
    p=records('primary.csv');dev=records('dev_blind_outcomes.csv')
    raw=load('primary_scores.json')
    assert len(p)==len(raw)==len({v['case'] for v in p})==1200
    assert len(dev)==len({v['case'] for v in dev})==300
    assert not set(raw)&{r['case'] for r in dev}
    assert Counter(r['pool'] for r in p)=={'H':720,'L':240,'B':240}
    for q in p:
        scores=raw[q['case']]
        for a in 'ABC':
            assert q[a] in 'CHO' and q[a+'_refusal'] in ('0','1')
            assert ''.join(get(s,*w[a]) for s in scores)==q[a+'_actions']
    for r in records('dev_qa.csv'):
        c=Counter(x['p'+r['p']] for x in dev)
        assert [c[t] for t in 'CHO']==[int(r[t]) for t in ['correct','hallucination','omission']]
        assert int(r['loss'])==2*c['H']+c['O']
    for x in records('qa_counts.csv'):
        if x['study'] not in ('combined','direct','second'):continue
        subset=[r for r in p if r['pool'] in x['pool'] and (x['study']=='combined' or r['study']==x['study'])]
        a=x['arm'];v=Counter(r[a] for r in subset)
        assert len(subset)==int(x['n_scored'])
        assert [v[t] for t in 'CHO']==[int(x[t]) for t in ['correct','hallucination','omission']]
        assert sum(int(r[a+'_refusal']) for r in subset)==int(x['refusal'])
        assert sum(set(r[a+'_actions'])=={'X'} for r in subset)==int(x['empty_scored'])
    for r in records('transitions.csv'):
        assert sum(x[r['old']]==r['old_label'] and x[r['new']]==r['new_label'] for x in p)==int(r['count'])
    print('Verified 300 dev, 1200 paired check cases,',sum(map(len,raw.values())),'records, 3 policies, all rating counts and transitions')
