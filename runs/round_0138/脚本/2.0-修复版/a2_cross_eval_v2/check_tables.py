"""Third-party arithmetic replay using Python's standard library and the released deidentified files only."""
import argparse
import csv
from collections import Counter,defaultdict
import hashlib
import json
import math
from pathlib import Path

def expect(cond,msg):
    if not cond:raise AssertionError(msg)

def eq(a,b):
    if a is None or b is None:return a==b
    return math.isclose(float(a),float(b),abs_tol=1e-11)

def csvrows(p):
    with p.open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))

def js(p):return json.loads(p.read_text(encoding='utf8'))

def selected(r,sec):
    if sec in ('dev','check'):return r['split']==sec
    if sec in ('complete','other'):return r['complete']==('1' if sec=='complete' else '0')
    if sec=='complete_answerable':return r['complete']=='1' and r['unanswerable']=='0'
    if sec in ('answerable','unanswerable'):return r['unanswerable']==('1' if sec=='unanswerable' else '0')
    if ':' in sec:
        k,v=sec.split(':',1)
        return r[k]==v
    expect(sec=='all','unknown subset')
    return True

def groups(d,s):
    keys=[s]
    if d in ('ku','oracle5'):keys.append('all')
    if d=='fc':keys.append(s[:2])
    if d=='trap' and s!='poison':keys.append('reasoning')
    if d=='loc' and s!='5':keys.append('nonadversarial')
    return keys

def check_main(path):
    data=csvrows(path/'pairs_hl.csv')+csvrows(path/'pairs_beam.csv')
    expect(Counter(x['pool'] for x in data)=={'H':2033,'L':500,'B':1800},'pool missing')
    expect(len({r['case'] for r in data})==4333,'duplicate case')
    main=js(path/'core.json')['data']
    evaluated=0
    for d in 'HLB':
        coarse=[x for x in data if x['pool']==d]
        dev={x['cluster'] for x in coarse if x['split']=='dev'}
        check={x['cluster'] for x in coarse if x['split']=='check'}
        expect(dev and check and not dev&check,'cluster overlap')
        for scope,arms in main[d].items():
            sub=[r for r in coarse if selected(r,scope)]
            for a,out in arms.items():
                expect(len(sub)==out['n'] and sub,'bad cardinality')
                for k in 'CHO':
                    expect(sum(x[a]==k for x in sub)==out[k],'incorrect outcome')
                    expect(sum(x['direct']==k for x in sub)==out['ref'+k],'incorrect reference')
                expect(sum(out[k] for k in 'CHO')==out['n'],'invalid labels')
                matrix=Counter(r['direct']+r[a] for r in sub)
                expect(all(matrix[k]==v for k,v in out['matrix'].items()),'incorrect matrix')
                expected=1-out['H']/out['refH'] if out['refH'] else None
                expect(eq(out['rr'],expected) and eq(out['acc'],out['C']/out['n']) and eq(out['hr'],out['H']/out['n']),'bad rate')
                evaluated+=1
        z=main[d]['all']['release']
        meets=(z['H']*5<z['refH']*4) if d=='B' else (z['H']*5<=z['refH']*3)
        print(d,z['n'],str(z['refH'])+' -> '+str(z['H']),f"{z['rr']:.2%}",'threshold',meets)
    for row in csvrows(path/'paired_intervals.csv'):
        part=[x for x in data if x['pool']==row['pool'] and selected(x,row['subset'])]
        matrix=Counter(r[row['comparator']]+r['release'] for r in part)
        expect(len(part)==int(row['n']) and all(int(row[k])==n for k,n in matrix.items()),'comparison matrix')
    return evaluated

def check_external(path):
    by=defaultdict(dict)
    seen=set()
    for x in csvrows(path/'external_pairs.csv'):
        key=(x['pool'],x['case'],x['arm'])
        expect(key not in seen,'duplicate external row')
        seen.add(key)
        for sec in groups(x['pool'],x['subset']):
            by[x['pool'],sec].setdefault(x['case'],{})[x['arm']]={x['metric']:float(x['score']),**json.loads(x['other_metrics'])}
    checks=csvrows(path/'external_rates.csv')
    for row in checks:
        a,b,k=row['ref'],row['arm'],row['metric']
        members=by[row['pool'],row['subset']]
        expect(len(members)==int(row['total']) and all('direct' in v and 'release' in v for v in members.values()),'missing direct pair')
        vals=[(v[a][k],v[b][k]) for v in members.values() if a in v]
        expect(len(vals)==int(row['n']),'incomplete stratum')
        expect(eq(sum(x for x,y in vals)/len(vals),row['reference']) and
               eq(sum(y for x,y in vals)/len(vals),row['value']),'score mismatch')
        orient=-1 if k=='failure' else 1
        d=[(y-x)*orient for x,y in vals]
        expect(sum(s>1e-9 for s in d)==int(row['better']) and sum(s< -1e-9 for s in d)==int(row['worse'])
               and sum(abs(s)<=1e-9 for s in d)==int(row['ties']),'pair direction mismatch')
    answers=Counter(a for _,_,a in seen)
    expect(answers['release']==answers['direct'],'different external counts')
    print('External pairs',answers['release'],'paper predictions',len(seen)-2*answers['release'])
    return len(checks)

def check_paper_metrics(path):
    samples=defaultdict(dict)
    subset={}
    for row in csvrows(path/'external_pairs.csv'):
        if row['pool'] not in ('msb','oracle5'):continue
        case=row['case']
        subset[case]=row['subset']
        samples[row['pool']].setdefault(case,{})[row['arm']]={row['metric']:float(row['score']),**json.loads(row['other_metrics'])}
    flags={x['case']:int(x['answerable_nonempty']) for x in csvrows(path/'oracle_eligibility.csv')}
    expect(set(flags)==set(samples['oracle5']) and sum(flags.values())==470,'Oracle scope')
    how={'personalized_memory_use','valid_memory_selection'}
    summary=csvrows(path/'paper_metrics.csv')
    expect(len({(r['subset'],r['ref']) for r in summary})==len(summary)==14,'secondary paper table')
    for x in summary:
        ds,name,a,key=x['pool'],x['subset'],x['ref'],x['metric']
        def include(c):
            if ds=='oracle5':return flags[c]==1
            if name in ('when','how'):return (name=='how')==(subset[c] in how)
            return name=='all' or (name=='four_related' and subset[c]!='valid_memory_selection')
        universe=[c for c in samples[ds] if include(c)]
        chosen=[c for c in universe if a in samples[ds][c]]
        expect(len(chosen)==int(x['n']) and len(universe)==int(x['full_population']),'paper sample count')
        sizes=Counter(subset[c] for c in universe)
        observed=Counter(subset[c] for c in chosen)
        for arm,col in [('direct','direct'),(a,'reference'),('release','A2')]:
            def weight(c):
                if ds=='oracle5':return 1/len(chosen)
                return sizes[subset[c]]/len(universe)/observed[subset[c]]
            result=sum(samples[ds][c][arm][key]*weight(c) for c in chosen)
            expect(eq(result,x[col]),'paper aggregate mismatch')
        expect(eq(float(x['A2'])-float(x['reference']),x['delta']),'paper delta changed')
    return len(summary)

def check_visibility(path):
    results=js(path/'retention.json')
    rows={r['case']:r for r in csvrows(path/'pairs_hl.csv')}
    h=csvrows(path/'retention_h.csv')
    l=csvrows(path/'retention_l.csv')
    expect(len(h)==len(set(x['case'] for x in h))==2033 and len(l)==len(set(x['case'] for x in l))==470,'bad visibility denominator')
    expect(all(x['raw_all']==rows[x['case']]['complete'] for x in h+l),'original flag changed')
    expect(sum(int(x['release_all']) for x in h)==results['H']['release'],'profile exposure')
    for a,m in results['L']['arms'].items():
        for f in ('sessions','turns','positive','all','strict'):
            expect(sum(int(x[a+'_'+f]) for x in l)==m[f],'bad visibility aggregate')
    totals=0
    for group,measures in js(path/'retention_results.json').items():
        subset=[rows[x['case']] for x in l if x[group]=='1']
        for a,z in measures.items():
            labels=Counter(row[a] for row in subset)
            expect(len(subset)==z['n'] and all(z[k]==labels[k] for k in 'CHO'),'retention outcome counts')
            expect(eq(1-labels['H']/sum(row['direct']=='H' for row in subset),z['rr']),'retention reduction')
            totals+=1
    return totals

def check_paired_outcomes(folder):
    labels={r['case']:r for f in ('pairs_hl.csv','pairs_beam.csv') for r in csvrows(folder/f)}
    changes=csvrows(folder/'joint_transitions.csv')
    keys=set()
    for x in changes:
        a,b=x['comparator'],x['arm']
        key=x['pool'],x['subset'],a,b
        expect(key not in keys,'repeated joint comparison')
        keys.add(key)
        scope=x['subset'].removesuffix('_no_abstention')
        rows=[v for v in labels.values() if v['pool']==x['pool'] and selected(v,scope)
              and (scope==x['subset'] or v['kind']!='abstention')]
        together=[v for v in rows if v[a] in ('C','H') and v[b] in ('C','H')]
        h1,h2=[sum(r[k]=='H' for r in together) for k in (a,b)]
        net=sum((v[a]=='H')-(v[b]=='H') for v in rows)
        expect(len(rows)==int(x['n']) and len(together)==int(x['joint_n']),'paired subset changed')
        expect([h1,h2]==[int(x['joint_refH']),int(x['joint_H'])],'paired H mismatch')
        expect(eq((h1-h2)/h1 if h1 else None,x['joint_rr'] or None),'joint reduction')
        expect(net==int(x['net'])==h1-h2+int(x['omission_net']) and h1-h2==int(x['correct_net']),'net decomposition')
        tab=Counter(v[a]+v[b] for v in rows)
        expect(all(n==int(x[p]) for p,n in tab.items()),'pair transitions changed')
    names=csvrows(folder/'answer_equivalence.csv')
    expect(len(names)==len(labels) and {x['case'] for x in names}==set(labels),'equivalence keys')
    review=js(folder/'outcome_audit.json')
    for d,z in review.items():
        cases=[x for x in names if x['pool']==d]
        duplicates=0
        conflicting=set()
        transitions=Counter()
        counts=defaultdict(Counter)
        for x in cases:
            v=labels[x['case']]
            expect(v['pool']==d,'answer key crossed datasets')
            pairs=[(k,value) for k,value in x.items() if k in v and k not in ('case','pool') and value]
            values={}
            for k,code in pairs:
                if values.setdefault(code,v[k])!=v[k]:conflicting.add(x['case'])
            duplicates+=int(len(values)<len(pairs))
            for k,code in pairs:counts[k][values[code]]+=1
            if d!='B':
                transitions['direct_'+v['direct']+x['repeat_direct']]+=1
                transitions['calibrated_'+v['release' if d=='H' else 'prior']+x['repeat_calibrated']]+=1
        expect(len(cases)==z['n'] and duplicates==z['questions_with_duplicates'],'identical strings')
        expect(conflicting=={m['case'] for m in z['disagreements']},'grade mismatch list')
        expect(dict(transitions)==z['old_judge_transitions'],'old grading disagreement')
        for k,p in z['fixed_precedence'].items():
            expect(all(p['ref'+y]==counts[k][y] and p[y]==counts['release'][y] for y in 'CHO'),'precedence mismatch')
    return len(keys)

def check_priority(folder):
    decisions=csvrows(folder/'priority_trace.csv')
    control=csvrows(folder/'matrix_development.csv')
    summary=js(folder/'priority_audit.json')['data']
    labels={r['case']:r for f in ('pairs_hl.csv','pairs_beam.csv') for r in csvrows(folder/f)}
    expect(len(decisions)==len(labels)==len({r['case'] for r in decisions}),'missing cases for matrix check')
    for r in decisions:
        expect(labels[r['case']]['pool']==r['pool'],'matrix membership')
        count=sum(int(r[k]) for k in ('KEEP','REFUTE','VOUCH'))
        expect(count==int(r['priority']) and int(r['items'])==count+sum(int(r[k]) for k in ('DEMOTE','BLOCK','QUALIFY')),
               'matrix histogram')
        active=max(int(r['review_change']),int(r['answer_change']))
        expect(active==int(r['any_change'])==int(count>0),'unaccounted priority')
        expect(int(r['content_change'])<=int(r['answer_change'])<=1-int(r['withheld']),'matrix exposure')
    for d,entry in summary.items():
        part=[z for z in decisions if z['pool']==d]
        expect(len(part)==entry['n'],'matrix sample')
        for k,n in entry['sums'].items():
            expect(sum(int(r[k]) for r in part)==n,'matrix action totals')
        for k,v in entry['by_active'].items():
            group=[labels[x['case']] for x in part if x['any_change']==k]
            expect(len(group)==v['n'] and sum(x['direct']=='H' for x in group)==v['refH'] and
                   sum(x['release']=='H' for x in group)==v['H'],'priority subgroup counts')
    active={r['case'] for r in decisions if r['any_change']=='1'}
    expect(len(control)==len({x['case'] for x in control})==602,'prior development size')
    for r in control:
        expect(labels[r['case']]['split']=='dev' and r['pool']==labels[r['case']]['pool'],'split mismatch')
        expect((r['prompt_changes']=='1')==(r['case'] in active),'mismatched matrix-active group')
        expect(r['answer_changes']=='1' or r['without']==r['with_priority'],'historical same-answer label mismatch')
    return len(decisions),len(control)

def main(folder):
    audit=js(folder/'audit.json')
    for fname,sha in audit['results_sha256'].items():
        expect(hashlib.sha256((folder/fname).read_bytes()).hexdigest()==sha,'file modified '+fname)
    counts=dict(primary=check_main(folder),external=check_external(folder),visibility=check_visibility(folder),
                paired=check_paired_outcomes(folder),paper=check_paper_metrics(folder))
    print('All table checks passed',counts)
    print('Priority input audit and prior development pairs',check_priority(folder))
    return counts
if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('results',nargs='?',type=Path)
    root=Path(__file__).resolve().parent
    directory=arg.parse_args().results
    if not directory:
        directory=next(d for d in (root,root.parent/'results',root.parents[2]/'outputs/a2_cross_eval_flash_v2') if (d/'audit.json').exists())
    main(directory)
