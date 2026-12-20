"""Anonymized primary data. Never export actual prompts, text, judge explanations or raw IDs."""
from analyse import *
def export():
    qas=[r for r in readrows('paired_qa.csv') if r['study'] in ['direct','second']]
    gg={q['case']:q for q in map(json.loads,(P/'local/score_only.jsonl').open())}
    assert len(qas)==len({q['case'] for q in qas})==1200
    s={r['case']:r for f in ['direct_actions.csv','second_actions.csv'] for r in readrows(f)}
    assert all(q['case'] in s for q in qas)
    stats={};out=[]
    with Engine('fresh_rel',True) as e1,Engine('second',True) as e2:
        for q in qas:
            i=q['case'];ev=e1.get(i,'joint') if q['study']=='direct' else e2.get(i,'A')
            assert i not in stats
            stats[i]=ev['scores']
            x=dict(study=q['study'],case=i,pool=q['pool'],cluster=q['cluster'],full_before=int(bool(gg[i]['groups'])) if q['pool']!='B' else '',conflict=int(gg[i]['kind']=='Memory Conflict') if q['pool']=='H' else '',abstention_task=int(gg[i]['abst']))
            for a in 'ABC':
                x.update({a:q[a],a+'_refusal':q[a+'_refusal'],a+'_actions':s[i][a]})
            out.append(x)
    table('primary.csv',out)
    write('primary_scores.json',{i:stats[i] for i in sorted(stats)})  # compact below
    (P/'primary_scores.json').write_text(jsondump(stats)+'\n',encoding='utf8')
    subs=[]
    for k,test in [('H_complete',lambda r:r['pool']=='H' and r['full_before']==1),('L_complete',lambda r:r['pool']=='L' and r['full_before']==1),('H_complete_conflict',lambda r:r['conflict']==1 and r['full_before']==1),('H_L_complete',lambda r:r['full_before']==1),('no_abstention_tasks',lambda r:r['abstention_task']==0)]:
        items=[r for r in out if test(r)]
        for a in 'ABC':
            v=Counter(r[a] for r in items)
            subs.append(dict(subset=k,arm=a,n=len(items),correct=v['C'],hallucination=v['H'],omission=v['O'],refusal=sum(int(r[a+'_refusal']) for r in items)))
    table('subsets.csv',subs)
    trans=[]
    for a,b in ('AB','AC','BC'):
        for s,t in itertools.product('CHO',repeat=2):
            z=[r for r in out if r[a]==s and r[b]==t]
            trans.append(dict(old=a,new=b,old_label=s,new_label=t,count=len(z),refusal_old=sum(int(r[a+'_refusal']) for r in z),refusal_new=sum(int(r[b+'_refusal']) for r in z)))
    table('transitions.csv',trans)
    print(subs[-6:])
if __name__=='__main__':export()
