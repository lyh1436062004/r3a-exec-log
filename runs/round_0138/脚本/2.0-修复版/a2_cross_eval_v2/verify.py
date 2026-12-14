"""Replay the full analysis from read-only caches. No network or new model calls."""
from engine import *
from collections import defaultdict
from contextlib import redirect_stdout
from importlib.metadata import version
import platform
import io
import compare, beam, beam_finish, beam_time, long_gate, evidence_audit, released
import external, external_summary, external_data, pools, frozen, run_gate
from fetch_public import verify_sources

GRADERS={'official','taxonomy','tiebreak','msb_judge','trap_judge','pb_judge'}

def old_pair(ds):
    frozen_rows=frozen.read_rows(ds)
    idx=frozen.index(ds,frozen_rows)
    base=pools.base()
    aligned={r['case_id']:r['view'] for r in pools.rows_of(ds)}
    def replay(r):
        cid=r['case_id']
        old=base[cid]
        meta=idx[cid]
        for k in ('direct','old','split','kind'):
            check(meta[k]==old[k],'incompatible historical records')
        check(old['cluster']==meta['group'] and int(old['complete'])==meta['complete'],'support split drift')
        ev=long_gate.scoped_view(**frozen.features(ds,r))
        check(pools.presentation(ev)==aligned[cid],'competitor and A2 views differ')
        for name in ('calibrated','no_admission'):
            dest=PREV/'local/runs'/name/ds
            file=dest/(cid.split(':')[-1]+'.json')
            check(file.is_file(),'missing prereq '+name)
            rr=run_gate.work(r,name,None,dest,True)
            check(rr['label']==old[name] and rr['model']==MODEL,'v1 result changed')
        return len(ev.units)
    with ThreadPoolExecutor(5) as pool: counts=list(pool.map(replay,frozen_rows))
    return dict(n=len(idx),text_units=sum(counts),replays=2*len(counts))

def raw_counts(name):
    with Engine(name,True) as e:
        check(e.sql('PRAGMA quick_check')==[('ok',)],'sqlite failure')
        check(e.sql('SELECT DISTINCT model FROM events')==[(MODEL,)],'non Flash request')
        check(e.sql('SELECT DISTINCT model FROM replies')==[(MODEL,)],'non Flash reply')
        data=e.sql("SELECT min(ts),max(ts),count(*),sum(ok),count(distinct k) FROM events")[0]
        bad=dict(e.sql("SELECT error,count(*) FROM events WHERE ok=0 GROUP BY error"))
        used=Counter()
        for (s,) in e.sql("SELECT usage FROM events"):used.update(json.loads(s))
        finish=dict(e.sql("SELECT k,finish FROM replies"))
        counts=Counter()
        cut=Counter()
        gen=Counter()
        checked_keys=set()
        for (s,) in e.sql("SELECT record FROM evaluations"):
            z=json.loads(s)
            key=z['case'].split(':')[0]+'/'+z['arm']
            counts[key]+=1
            check(0<=z['boundary']<=len(z['calls']),'invalid boundary')
            for j,req in enumerate(z['calls']):
                k,stage=req['key'],req['stage']
                grading=stage.startswith('beam_judge') or stage in GRADERS
                check(grading==(j>=z['boundary']),'grading call before generation')
                if stage=='answer':
                    gen[key]+=1
                    check(k in finish,'missing answer text')
                    if finish[k]=='length':cut[key]+=1
                if k in finish:checked_keys.add(k)
        return dict(start_utc=data[0],end_utc=data[1],attempts=data[2],ok=data[3],unique_requested=data[4],
                    error_events=bad,tokens=dict(used),est_cny=estimate(used),evaluations=dict(counts),
                    total=sum(counts.values()),answer_calls_by_arm=dict(gen),answers_at_cap=dict(cut),
                    request_keys_used=len(checked_keys),cached_keys=len(finish))

def play(name,rows,arms,predict,judge):
    with Engine(name,True) as eng:
        with redirect_stdout(io.StringIO()) as silence:
            try:evaluate(eng,rows,arms,predict,judge,workers=5,verify=True,every=100000)
            except Exception:
                print(silence.getvalue(),file=sys.stderr)
                raise
        check(eng.count==0 and not eng.client and not eng.usage,'network during replay')
    print('Verified',name,len(rows),arms,flush=True)
    return len(rows)*len(arms)

def verify_beam():
    rows=beam.beam_data()
    lock=load(OUT/'beam_locked.json')
    check(filehash(beam.SOURCE)==lock['source'] and filehash(Path(beam.__file__))==lock['code'] and
          filehash(Path(beam.__file__).with_name('beam_extensions.py'))==lock['extension'],'BEAM plan')
    for x in rows:
        v=x['view']
        check(set(v)=={'question','raw_memories','features','context_str_full'} and len(v['raw_memories'])==20 and
              set(v['features'])=={'actions','risk','sufficiency','conflict'} and len(v['features']['actions'])==20,'beam fields')
    dev=[r for r in rows if r['split']=='dev']
    a=play('beam',rows,['direct','contract'],beam.infer,beam_finish.adjudicate)
    a+=play('beam',dev,['transfer','cautious'],beam.infer,beam_finish.adjudicate)
    a+=play('beam',dev,['timeline'],beam_time.variant,beam_finish.adjudicate)
    return a

def verify_long():
    pools_base=pools.base()
    rows=long_gate.cases('all')
    dev=[r for r in rows if pools_base[r['case_id']]['split']=='dev']
    a=play('long',dev,['read2','certified','strict','closed'],long_gate.infer,long_gate.score)
    for package,file,fn in [(long_gate,'long_locked.json','infer'),(evidence_audit,'audit_locked.json','trial'),
                            (released,'release_plan.json','deliver')]:
        spec=load(OUT/file)
        check(filehash(Path(package.__file__))==spec['code'],'long plan drift')
        a+=play('long',rows,spec['arms'],getattr(package,fn),long_gate.score)
    return a

def verify_controls():
    rows=pools.rows_of('H')+pools.rows_of('L')
    for r in rows:
        v=r['view']
        check(set(v)=={'question','memories'} and all(set(m)=={'memory_id','memory_text'} for m in v['memories']),'feature bridge drift')
    return play('compare',rows,compare.PAPERS,compare.infer,compare.score)

def verify_external():
    plan=load(OUT/'external/evaluation_scope.json')
    rec=get_records('external')
    a=0
    chosen=set()
    for n in external_summary.ORDER:
        rows=external.select(n,per=plan['trap_limit'] if n=='trap' else None)
        external_summary.check_subsets(n,rows,rec,plan['per'])
        for r in rows:
            v=r['view']
            check(set(v)=={'question','guide','memories'} and all(set(m)<={'memory_id','memory_text','timestamp','serial'}
                    for m in v['memories']),'unexpected public field')
        a+=play('external',rows,['direct','release'],external.infer,external.score)
        chosen.update((x['case_id'],arm) for x in rows for arm in ('direct','release'))
        for arm in external.CANDIDATES[n]:
            sample=[x for x in rows if (x['case_id'],arm) in rec]
            a+=play('external',sample,[arm],external.infer,external.score)
            chosen.update((x['case_id'],arm) for x in sample)
    check(a==len(chosen),'Duplicate public rows')
    additional=0
    for arm in ('direct','release'):
        more=[x for x in external.get('trap') if (x['case_id'],arm) in rec and (x['case_id'],arm) not in chosen]
        if more:additional+=play('external',more,[arm],external.infer,external.score)
    return dict(included=a,surplus=additional,excluded_pilots=sum(k[1]=='a2' for k in rec))

def run():
    verify_sources()
    report={'old':{},'replay':{},'events':{},'network_calls_in_replay':0,'model':MODEL,
            'sources':len(load(OUT/'public_sources.json')),'python':platform.python_version(),
            'packages':{x:version(x) for x in ('numpy','httpx','rank-bm25','nltk','openai','pyarrow','python-pptx')}}
    for ds in 'HL':
        report['old'][ds]=old_pair(ds)
        print(ds,report['old'][ds],flush=True)
    for name,fn in [('long',verify_long),('beam',verify_beam),('compare',verify_controls),('external',verify_external)]:
        replays=fn()
        report['replay'][name]=replays
        meta=raw_counts(name)
        n=sum(replays.values()) if type(replays)==dict else replays
        check(n==meta['total'],'missing evaluations '+name)
        report['events'][name]=meta
    report['usage_total']={k:sum(r['tokens'][k] for r in report['events'].values()) for k in TOK}
    report['est_cny']=estimate(report['usage_total'])
    report['attempts']=sum(r['attempts'] for r in report['events'].values())
    report['results_sha256']={n:filehash(OUT/n) for n in ['pairs_hl.csv','pairs_beam.csv','external_pairs.csv','rates.csv',
                                      'a2_against_others.csv','external_rates.csv','rpa_archived.csv','external_summary.json','core.json',
                                      'joint_transitions.csv','answer_equivalence.csv','outcome_audit.json','paired_intervals.csv',
                                      'matched_external.csv','retention.json','retention_h.csv','retention_l.csv',
                                      'retention_rates.csv','retention_results.json','diagnostics.json','lexical_qa.csv',
                                      'length_sensitivity.csv','inference_costs.csv','context_checks.csv','context_pairs.csv',
                                      'paper_metrics.csv','oracle_eligibility.csv','priority_trace.csv',
                                      'priority_audit.json','matrix_development.csv']}
    write(OUT/'audit.json',report)
    print('Replayed',report['replay'],'estimated CNY',round(report['est_cny'],3),flush=True)
if __name__=='__main__':run()
