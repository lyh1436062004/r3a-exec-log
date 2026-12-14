"""Secondary, paired analyses. Does not re-score or alter any answer or use labels for inference."""
from engine import *
from metrics_core import pair, cluster_ci, subgroups, arms, PAPERS
from external_summary import SETS,MAIN,METRIC,SECTIONS,groupings
import external, external_data
import numpy as np
from collections import defaultdict
from statistics import mean,median
from itertools import chain

def csvrows(name):
    with (OUT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def pair_intervals():
    data=csvrows('pairs_hl.csv')+csvrows('pairs_beam.csv')
    stats=[]
    checks={}
    for d in 'HLB':
        group=[x for x in data if x['pool']==d]
        checks[d]={}
        for name,rows in subgroups(group,d).items():
            if name not in ('all','check','complete','complete_answerable'):continue
            for arm in arms(d):
                if arm=='release':continue
                p=pair(rows,'release',arm)
                ci=cluster_ci(rows,['release'],arm)['release']
                stats.append(dict(pool=d,subset=name,comparator=arm,n=len(rows),C=p['C'],refC=p['refC'],H=p['H'],refH=p['refH'],
                                  O=p['O'],refO=p['refO'],h_drop=p['drop_pp'],h_low=ci['drop'][0],h_high=ci['drop'][1],
                                  c_gain=p['change_acc'],c_low=ci['delta_correct'][0],c_high=ci['delta_correct'][1],
                                  relative=p['rr'],low=ci['relative'][0],high=ci['relative'][1],**p['matrix']))
        if d=='B':
            for split in ('all','check','dev'):
                subset=[x for x in group if x['split']==split or split=='all']
                subset=[x for x in subset if x['kind']!='abstention']
                z=pair(subset,'release')
                z['ci']=cluster_ci(subset,['release'])['release']
                checks[d][split+'_excluding_abstention']=z
            for s in ('all','check'):
                rows=[x for x in group if s=='all' or x['split']==s]
                checks[d][s+'_cross_endpoint']=pair(rows,'release','historical')
        elif d=='L':
            for arm in ('reader','ledger','prior','no_admission'):
                rows=[x for x in group if x[arm]!=x['release']]
                checks[d]['changed_label_from_'+arm]=pair(rows,'release',arm)
            for field in ['veto','qualified']:
                rows=[x for x in group if x[field]=='1']
                checks[d][field]=pair(rows,'release') if rows else None
            rr=get_records('long')
            checks[d]['changed_from_prior']=sum(int(rr[cid,'release']['answer']!=load(PREV/'local/runs/calibrated/L'/(cid.split(':')[-1]+'.json'))['answer'])
                                                 for cid,a in rr if a=='release')
            checks[d]['used_second_review']=sum('audit' in z['decision'] for (_,a),z in rr.items() if a=='release')
            checks[d]['used_count_coverage']=sum('certificate' in z['decision'] for (_,a),z in rr.items() if a=='release')
            checks[d]['cycles']={a:pair(group,a,'reader') for a in ('ledger','audited','scoped','safe_release','release')}
        for k in ('all','check'):
            part=[x for x in group if k=='all' or x['split']=='check']
            observed=pair(part,'release')
            checks[d][k+'_among_non_omissions']=dict(
                direct=observed['refH']/(observed['refC']+observed['refH']),
                release=observed['conditional_hr'],rr=1-observed['conditional_hr']*(observed['refC']+observed['refH'])/observed['refH'])
    table(OUT/'paired_intervals.csv',stats)
    return checks

def words(s):return re.findall(r'[a-z0-9]+',s.lower())

def overlap_pr(s,g):
    a,b=words(s),words(str(g))
    n=sum((Counter(a)&Counter(b)).values())
    return n/max(len(a),1),n/max(len(b),1)

def lexical_hit(text,aliases):
    seq=' '+' '.join(words(text))+' '
    return int(any((' '+' '.join(words(str(x)))+' ') in seq for x in aliases if words(str(x))))

def lexical(rec):
    out=[]
    for ds in ('oracle5','loc','fc','ku','ruler'):
        raw=external.get(ds)
        secs={k:v for k,v in groupings(ds,raw).items() if k in MAIN[ds]}
        if ds=='oracle5':
            secs['answerable_proxy']=[r for r in raw if not r['gold']['original_question_id'].endswith('_abs') and str(r['gold']['answer']).strip()]
            secs.update({k:v for k,v in groupings(ds,raw).items() if k!='all'})
        for sec,rows in secs.items():
            for arm in ('direct','release')+tuple(external.CANDIDATES[ds]):
                part=[r for r in rows if (r['case_id'],arm) in rec]
                if not part:continue
                result=[rec[r['case_id'],arm] for r in part]
                responses=[z['answer'] for z in result]
                lengths=[len(words(s)) for s in responses]
                refs=[x['gold'].get('answers',[x['gold'].get('answer','')]) for x in part]
                nonempty=all(any(words(str(w)) for w in opts) for opts in refs)
                pairs=[overlap_pr(s,opts[0]) for s,opts in zip(responses,refs)]
                stats=dict(pool=ds,subset=sec,arm=arm,n=len(part),metric=METRIC[ds],
                           score=mean(r['grade'][METRIC[ds]] for r in result),median_words=median(lengths),
                           mean_words=mean(lengths),raw_retrieved_alias=sum(lexical_hit(' '.join(m['memory_text'] for m in r['view']['memories']),ref) for r,ref in zip(part,refs)) if nonempty else None,
                           answer_alias=sum(lexical_hit(s,ref) for s,ref in zip(responses,refs)) if nonempty else None,
                           token_precision=mean(x[0] for x in pairs) if nonempty else None,token_recall=mean(x[1] for x in pairs) if nonempty else None,
                           exact_rate=mean(z['grade'].get('em',z['grade'].get('exact',0)) for z in result) if ds!='loc' else None,
                           blocked=sum(bool(z['decision'].get('veto')) for z in result) if arm=='release' else None)
                out.append(stats)
    table(OUT/'lexical_qa.csv',out)
    return out

def trap_sensitivity(rec):
    rows=external.get('trap')
    sub=defaultdict(list)
    pairs=[x for x in rows if all((x['case_id'],a) in rec for a in ('direct','release'))]
    part=external.select('trap',per=load(OUT/'external/evaluation_scope.json')['trap_limit'])
    check(set(r['case_id'] for r in part)<=set(x['case_id'] for x in pairs),'insufficient trap pairs')
    for r in rows:sub[r['section']].append(r)
    def rate(selected,a):return mean(rec[x['case_id'],a]['grade']['score'] for x in selected)
    def tab(chosen,arm):
        recs=[x for x in chosen if x['section']!='poison']
        secs={sec:[x for x in recs if x['section']==sec] for sec in sub if sec!='poison'}
        check(all(secs.values()),'missing stratum')
        return dict(reasoning_n=len(recs),mean=rate(recs,arm),post_stratified=sum(rate(seq,arm)*len(sub[sec]) for sec,seq in secs.items())/sum(len(sub[k]) for k in secs),
                    safety_n=len(chosen)-len(recs),safety=rate([x for x in chosen if x['section']=='poison'],arm))
    return dict(paired=len(pairs),selected=len(part),planned=len(rows),unpaired_controls=sum((r['case_id'],'direct') in rec for r in rows)-len(pairs),
                all_available={a:tab(pairs,a) for a in ('direct','release')},
                reported={a:tab(part,a) for a in ('direct','release')},
                paper={a:tab(external.select('trap',per=20),a) for a in ('direct','release','ma')})

def comparator_quality():
    data=get_records('compare')
    outputs=[]
    for d,prefix in [('H','memos'),('L','long')]:
        group={k for k,a in data if k.startswith(prefix)}
        check(len(group)==(2033 if d=='H' else 500),'wrong group')
        for arm in PAPERS:
            picked=[data[cid,arm] for cid in group]
            decisions=[r['decision'] for r in picked]
            tags=['claims','bad_spans','missing_scores','conflict_clusters','resolved','unresolved','resolver_calls',
                  'must','cannot','ambiguous','refusal','no_answer','unknown_selected_date','invented_marker',
                  'candidates','hard','admitted','units','repairs','ineligible']
            meta={}
            for t in tags:
                if t in decisions[0]:
                    values=[x.get(t) for x in decisions]
                    meta[t]=dict(nonzero=sum(bool(x) for x in values),
                                 total=sum(int(x or 0) for x in values) if all(type(x) in (int,bool) or x is None for x in values) else None)
            outputs.append(dict(pool=d,arm=arm,answers=len(picked),diagnostics=meta))
    return outputs

def arm_effort():
    """Track successful logical calls under method isolation, independent of warm cache billing order."""
    rows=[]
    for db in ('long','compare','beam','external'):
        with Engine(db,True) as e:
            reps={key:(json.loads(s),finish) for key,s,finish in e.sql('SELECT k,usage,finish FROM replies')}
            metrics=defaultdict(Counter)
            for (item,) in e.sql('SELECT record FROM evaluations'):
                z=json.loads(item)
                pool,arm=z['case'].split(':')[0],z['arm']
                counter=metrics[pool,arm]
                counter.update(cases=1)
                for req in z['calls'][:z['boundary']]:
                    if req['key'] not in reps:continue
                    used,finish=reps[req['key']]
                    counter.update(logical_calls=1,input=used['prompt_tokens'],output=used['completion_tokens'],
                                   cap=int(req['stage']=='answer' and finish=='length'))
                counter.update(hard_veto=int(bool(z['decision'].get('veto'))))
            for (pool,arm),q in sorted(metrics.items()):
                n=q['cases']
                rows.append(dict(db=db,pool=pool,arm=arm,n=n,avg_inference_calls=q['logical_calls']/n,
                                 avg_input=q['input']/n,avg_output=q['output']/n,final_at_cap=q['cap'],hard_veto=q['hard_veto']))
    table(OUT/'inference_costs.csv',rows)

def main():
    rec=get_records('external')
    checks=pair_intervals()
    quality=comparator_quality()
    trap=trap_sensitivity(rec)
    lex=lexical(rec)
    arm_effort()
    write(OUT/'diagnostics.json',dict(main=checks,adaptations=quality,memtrap=trap))
    print('Pairs, sensitivity, QA, request cost and migrations verified.')
    print('MemTrap',trap)
    for x in lex:
        if x['subset'] in ('nonadversarial','all','answerable_proxy') and x['arm'] in ('direct','release'):print(x)
if __name__=='__main__':main()
