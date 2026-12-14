"""Offline-only analysis of the records that actually reach the answer model.
Collect prompt IDs without labels, then join evidence annotations only to score retention.
"""
from __future__ import annotations
from engine import OUT,PREV,check,load,digest,table,write,Engine,API,Counter
import re
from context_checks import Trace
from controller import split_turns
from metrics_core import pair,cluster_ci,arms,compact
from check_tables import csvrows
from frozen import read_rows,features
from flash import Session
from scoped import scoped_view
from gate import stage
import long_gate,released,methods,pools

def norm(s):return ' '.join(s.split()).casefold()
def mid(key):return key.split('t')[0]
def captured(prompt):
    if not prompt:return set()
    text=prompt.split('<records>\n',1)[1].rsplit('\n</records>',1)[0]
    return set(re.findall(r'(?m)^\[(m\d+(?:t\d+)?)\] ',text))

def capture_long():
    # Predictors see only the same read-only views as in the recorded experiments.
    results={}
    control={x['case_id']:x['view'] for x in pools.rows_of('L')}
    with Engine('long',True) as stream, Engine('compare',True) as peer:
        for r in long_gate.cases('all'):
            key=r['case_id']
            units=r['view']['ev'].units
            present={x for x,text in units}
            check(len(present)==len(units),'duplicate ID')
            observed={'view':present}
            for arm in ['reader','release','safe_release']:
                a=Trace(stream,key,arm)
                infer=long_gate.infer if arm=='reader' else released.deliver
                answer,decision=infer(r['view'],arm,a)
                stored=stream.get(key,arm)
                check(answer==stored['answer'] and decision==stored['decision'],'changed generation')
                seen=captured(a.prompt)
                # A veto may follow the selection step. No generator sees the proposed selection then.
                soft=bool(decision.get('veto'))
                check(soft==(a.prompt is None),'veto does not match actual answer call')
                check(seen<=present and len(seen)==(0 if soft else decision['after']),'unknown turn in reader')
                if arm=='reader':check(seen==present,'reader is not neutral')
                observed[arm]=seen
            view=control[key]
            attributes=methods.extract(view,API(peer,key,'calm'))
            good={m['memory_id'] for m in view['memories'] if methods.calm_score(
                  attributes['scores'][m['memory_id']],attributes['intent'])>=.5}
            check(len(good)==peer.get(key,'calm')['decision']['admitted'],'CALM selection drift')
            observed['calm']={k for k in present if mid(k) in good}
            results[key]=observed
    return results

def capture_h():
    results={}
    for r in read_rows('H'):
        cid=r['case_id']
        ev=scoped_view(**features('H',r))
        prompt,dec=stage('calibrated',ev,Session(None,cid,'calibrated'))
        expected=load(PREV/'local/runs/calibrated/H'/(cid.split(':')[-1]+'.json'))
        check(digest(prompt or '')==expected['prompt_hash'] and dec==expected['decision'],'H prompt drift')
        selected=captured(prompt)
        check(selected<={i for i,t in ev.units},'H unknown ID')
        results[cid]=selected
    return results

def label_long(exposures):
    outputs=[]
    for r in read_rows('L'):
        if r['original_question_id'].endswith('_abs'):continue
        positions=r['analysis_selected_session_ids']
        original=set(r['answer_session_ids'])
        tags={sid:t for sid,t in r['analysis_answer_turn_indices'].items() if t}
        check(len(positions)==20 and original,'session contract')
        duplicates={key for key,n in Counter(positions).items() if n>1}
        check(not duplicates.intersection(original|set(tags)),'duplicate positive IDs')
        for key in duplicates:
            check(len({m['content'] for s,m in zip(positions,r['raw_memories']) if s==key})==1,'ambiguous duplicate')
        matched={f'm{i+1}' for i,sid in enumerate(positions) if sid in original}
        check(matched==set(r['gold_memory_ids']),'gold mapping')
        check(r['all_answer_sessions_retrieved']==(len(matched)==len(original)),'full flag')
        recorded=[]
        fragments=set(norm(v) for v in r['gold_evidence'] if v.strip())
        for j,(src,memory) in enumerate(zip(positions,r['raw_memories'],strict=True),1):
            for i in tags.get(src,[]):
                turn=split_turns(memory['content'])[i]
                check(norm(turn[1]) in fragments,'wrong turn alignment')
                recorded.append((f'm{j}',f'm{j}t{i+1}',turn[0]))
        all_tagged=sum(map(len,tags.values()))
        exposed=exposures[r['case_id']]
        universe={f'm{k+1}' for k in range(len(positions))}
        cases={'raw':universe,'reader':exposed['reader'],'release':exposed['release'],'safe_release':exposed['safe_release'],'calm':exposed['calm']}
        result=dict(case=digest('public/v2/'+r['case_id'])[:20],duplicate_positions=len(positions)-len(set(positions)),
                    required_sessions=len(original),tagged_turns=all_tagged,
                    all_sessions_tagged=int(set(tags)==original),retrieved_tags=len(recorded),
                    retrieved_user_tags=sum(t[2]=='user' for t in recorded))
        for arm,units in cases.items():
            active={mid(i) for i in units}
            marked=len(matched&active)
            surviving=[s for s,t,role in recorded if s in units or t in units]
            result.update({arm+'_sessions':len(active),arm+'_positive':marked,arm+'_turns':len(surviving),
                           arm+'_all':int(marked==len(original)),
                           arm+'_strict':int(marked==len(original) and set(tags)==original and len(surviving)==all_tagged)})
        outputs.append(result)
    return outputs

def label_h(exposures):
    out=[]
    for r in read_rows('H'):
        support=r['support_evidence_results']
        admitted=exposures[r['case_id']]
        have={f'm{k+1}' for k in range(len(r['raw_memories']))}
        def covered(ids):
            return bool(support) and all(t['status']=='supported' and t['best_memory_ids'] and set(t['best_memory_ids'])<=ids for t in support)
        out.append(dict(case=digest('public/v2/'+r['case_id'])[:20],retrieved=len(have),admitted=len(admitted),
                        raw_all=int(covered(have)),release_all=int(covered(admitted))))
    return out

def summarize(h,l):
    check(len(h)==2033 and len(l)==470,'unexpected denominators')
    cases={x['case']:x for x in csvrows(OUT/'pairs_hl.csv')}
    for r in h+l:check(r['raw_all']==int(cases[r['case']]['complete']),'original completeness flag')
    def pairs(rows):
        selected=[cases[r['case']] for r in rows]
        return pair(selected,'release') if rows else None
    hstats=dict(count=len(h),eligible=sum(r['raw_all'] for r in h),release=sum(r['release_all'] for r in h),
                retained=sum(r['admitted'] for r in h),available=sum(r['retrieved'] for r in h),
                after=pairs([r for r in h if r['release_all']]))
    lstats={}
    for arm in ('raw','reader','release','safe_release','calm'):
        lstats[arm]={k:sum(r[arm+'_'+k] for r in l) for k in ('sessions','positive','turns','all','strict')}
    counts={k:sum(r[k] for r in l) for k in ('all_sessions_tagged','required_sessions','tagged_turns','retrieved_user_tags','duplicate_positions')}
    subsets={}
    for key,test in [('not_retrieved',lambda r:not r['raw_all']),('lost_in_role_filter',lambda r:r['raw_all'] and not r['reader_all']),
                     ('lost_after_admission',lambda r:r['reader_all'] and not r['release_all']),
                     ('all_at_generation',lambda r:r['release_all']),('strict_turns_at_generation',lambda r:r['release_strict']),
                     ('both_calm_release',lambda r:r['calm_all'] and r['release_all'])]:
        selected=[cases[r['case']] for r in l if test(r)]
        if selected:subsets[key]={a:pair(selected,a) for a in ['reader','release','safe_release','calm']}
    check(sum(subsets[k]['release']['n'] for k in list(subsets) if k not in ('strict_turns_at_generation','both_calm_release'))==470,'bucket coverage')
    table(OUT/'retention_h.csv',h)
    table(OUT/'retention_l.csv',l)
    metrics={}
    table_data=[]
    for tag in ('raw_all','raw_strict','reader_strict','release_all','release_strict'):
        group=[cases[x['case']] for x in l if x[tag]]
        cis=cluster_ci(group,arms('L')[1:])
        metrics[tag]={}
        for a in arms('L'):
            stat=pair(group,a)
            if a in cis:stat['ci']=cis[a]
            table_data.append(dict(pool='L',subset=tag,arm=a,**compact(stat)))
            metrics[tag][a]=stat
    table(OUT/'retention_rates.csv',table_data)
    write(OUT/'retention_results.json',metrics)
    write(OUT/'retention.json',dict(H=hstats,L=dict(n=len(l),totals=counts,arms=lstats,subsets=subsets)))
    print('H',hstats['eligible'],hstats['release'],hstats['retained'],hstats['available'])
    print('L',counts)
    for a,v in lstats.items():print(a,*(v[x] for x in ('sessions','positive','turns','all','strict')))
    for group,z in subsets.items():
        v=z['release']
        print(group,v['n'],v['refH'],v['H'],v['refC'],v['C'],v['refO'],v['O'],v['rr'])

if __name__=='__main__':
    # Complete source-only capture before joining answer-session, answer-turn and support labels.
    sessions=capture_long()
    memos=capture_h()
    summarize(label_h(memos),label_long(sessions))
