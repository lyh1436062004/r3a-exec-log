"""Supplementary evidence diagnostics and answer-budget sensitivity. No generation or replacements."""
from engine import *
from sensitivity import lexical_hit,csvrows
from metrics_core import pair
from methods import extract,graph_solve,permitted,source_text,mg,span
from pools import rows_of
from contextlib import ExitStack
from collections import defaultdict
from statistics import mean
from pathlib import Path
import released, external, long_gate, gate, frozen, flash

class Trace(API):
    prompt=None
    def ask(self,purpose,prompt,*a,**kw):
        if purpose=='answer':self.prompt=prompt
        return super().ask(purpose,prompt,*a,**kw)

def a2_context(phase,r,e):
    cid=r['case_id']
    api=Trace(e,cid,'release')
    if phase=='L':
        answer,decision=released.deliver(r['view'],'release',api)
        section='records'
    else:
        answer,decision=external.infer(r['view'],'release',api)
        section='memory'
    z=e.get(cid,'release')
    check(z['answer']==answer and z['decision']==decision,'answer drift')
    if not api.prompt:
        check(bool(decision.get('veto')),'unexpected prompt omission')
        return ''
    return api.prompt.split('<'+section+'>\n',1)[1].rsplit('\n</'+section+'>',1)[0]

def select_mg(view,e):
    src=e['claims']
    eligible={i:x for i,x in src.items() if permitted(e,x) and x['fit']>0 and x['utility']>0}
    keep,info=graph_solve(list(eligible),e['edges'],lambda i:(src[i]['utility'],src[i]['support'],e['scores'][src[i]['m']][0],-i))
    text='\n'.join(span(view,src[i]) for i in keep)
    check(mg(view,e,None)[0]==text,'MG selection drift')
    edges=[(a,b) for (a,b),k in e['edges'].items() if k=='conflict' and a in eligible and b in eligible]
    check(info['cannot']==len(edges),'graph drift')
    check(not any(i in keep and j in keep for i,j in edges),'MG includes incompatible sides')
    return text,edges,keep

def run_context():
    out=[]
    results=[]
    with ExitStack() as stack:
        public=stack.enter_context(Engine('external',True))
        compare=stack.enter_context(Engine('compare',True))
        a2long=stack.enter_context(Engine('long',True))
        actual={cid for cid, in public.sql("select cid from evaluations where arm='mg'")}
        for name in ['fc','loc','ruler','L']:
            if name=='L':
                a2={r['case_id']:r for r in long_gate.cases('all')}
                rows=rows_of('L')
                answer_engine,mg_engine=a2long,compare
            else:
                rows=[r for r in external.get(name) if r['case_id'] in actual]
                a2={r['case_id']:r for r in rows}
                answer_engine=mg_engine=public
            for idx,row in enumerate(rows):
                cid=row['case_id']
                v=row['view']
                all_text=source_text(v)
                attrs=extract(v,API(mg_engine,cid,'mg'))
                selected,edges,kept=select_mg(v,attrs)
                old=mg_engine.get(cid,'mg')['decision']
                check((old['admitted'],old['cannot'])==(len(kept),len(edges)),'mg decision drift')
                shown=a2_context(name,a2[cid],answer_engine)
                # Only check whether both sides can be read, NOT whether A2 endorsed them.
                visible={m.split('t')[0] for m in re.findall(r'(?m)^\[(m\d+(?:t\d+)?)\] ',shown)}
                original={t['memory_id'] for t in v['memories']}
                check(visible<=original,'extra id')
                def present(i):
                    x=attrs['claims'][i]
                    return x['m'] in visible and x['quote'] in shown
                both=any(present(i) and present(j) for i,j in edges)
                if name=='L':
                    refs=[row['gold_answer']]
                    valid=not row['original_question_id'].endswith('_abs')
                    sec='answerable' if valid else 'unanswerable'
                else:
                    refs=row['gold'].get('answers',[row['gold'].get('answer','')])
                    sec=row['section'][:2] if name=='fc' else row['section']
                    valid=any(str(x).strip() for x in refs)
                item=dict(pool=name,case=digest(('public/v2/' if name=='L' else 'ext/')+cid)[:20],subset=sec,
                          first50=int(idx<50 and name=='L'),claims=len(attrs['claims']),eligible_conflicts=len(edges),
                          both_raw=int(bool(edges)),both_a2=int(both),both_mg=0,alias_eligible=int(valid),
                          raw_hit=lexical_hit(all_text,refs) if valid else '',a2_hit=lexical_hit(shown,refs) if valid else '',
                          mg_hit=lexical_hit(selected,refs) if valid else '',mg_refused=int(bool(old['refusal'])))
                out.append(item)
            print('Context verified',name,len(rows),flush=True)
    for ds in ['fc','loc','ruler','L']:
        part=[x for x in out if x['pool']==ds]
        for name,data in [('all',part)]+([('first50',[r for r in part if r['first50']])] if ds=='L' else []):
            scored=[x for x in data if x['alias_eligible']]
            sums={k:sum(int(r[k] or 0) for r in data) for k in ('eligible_conflicts','both_raw','both_a2','both_mg','raw_hit','a2_hit','mg_hit','mg_refused')}
            results.append(dict(pool=ds,subset=name,n=len(data),alias_n=len(scored),**sums))
    table(OUT/'context_pairs.csv',out)
    table(OUT/'context_checks.csv',results)
    print(results,flush=True)
    return results

def answer_limited():
    main=csvrows('pairs_hl.csv')+csvrows('pairs_beam.csv')
    output=[]
    for d in 'HLB':
        rows={r['case']:r for r in main if r['pool']==d}
        fsets=defaultdict(set)
        if d in 'HL':
            comp='compare'
            prefix='memos_medium:' if d=='H' else 'longmemeval:'
            first=('ma','ps','calm','mg','comma','rpa')
            dbs=[(comp,first),('long',['release'])] if d=='L' else [(comp,first)]
        else:
            prefix='beam:'
            first=('direct',)
            dbs=[('beam',('direct','contract'))]
        for db,arms in dbs:
            with Engine(db,True) as eng:
                hit={k for (k,) in eng.sql("SELECT k FROM replies WHERE stage='answer' AND finish='length'")}
                for cid,arm,s in eng.sql('SELECT cid,arm,record FROM evaluations'):
                    if arm not in arms or not cid.startswith(prefix):continue
                    meta=json.loads(s)
                    case=digest('public/v2/'+cid)[:20]
                    check(case in rows,'case mismatch')
                    if any(z['key'] in hit for z in meta['calls'][:meta['boundary']]):
                        fsets['release' if arm=='contract' else arm].add(case)
        if d=='H':
            for file in (PREV/'local/runs/calibrated/H').glob('*.json'):
                z=load(file)
                for c in z['calls']:
                    if c['stage']=='answer':
                        k=c['key']
                        if load(PREV/'local/cache'/k[:2]/(k+'.json'))['finish']=='length':
                            fsets['release'].add(digest('public/v2/'+z['case'])[:20])
        check(sum(map(len,fsets.values()))>0,'missing finish metadata')
        for arm in first:
            common=[r for k,r in rows.items() if k not in fsets[arm] and k not in fsets['release']]
            metric=pair(common,'release',arm)
            output.append(dict(pool=d,reference=arm,n_total=len(rows),reference_at_cap=len(fsets[arm]),
                         a2_at_cap=len(fsets['release']),uncapped_pairs=len(common),uncapped_ref_H=metric['refH'],
                         uncapped_a2_H=metric['H'],uncapped_ref_C=metric['refC'],uncapped_a2_C=metric['C'],
                         uncapped_ref_O=metric['refO'],uncapped_a2_O=metric['O'],conditional_rr=metric['rr']))
    table(OUT/'length_sensitivity.csv',output)
    for r in output:
        if r['reference'] in ('ma','direct'):print(r)
    return output

if __name__=='__main__':
    answer_limited()
    run_context()
