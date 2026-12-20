"""Fixed second batch, no retuning or optional stopping. Same grouped check pools."""
from tune_real import *
def second():
    with (P/'local/signals.jsonl').open() as f:
        rows=[json.loads(r) for r in f]
    cases={}
    for ds,n in N.items():
        ranked=sorted([r['case'] for r in rows if r['ds']==ds and r['split']=='check'],key=lambda i:digest('fresh/4624/'+i))
        cases.update({i:ds for i in ranked[n:2*n]})
    assert len(cases)==600 and not set(cases)&ids().keys()
    return cases
def manifest():
    plan=load('direct_locked.json')
    assert all(sha(k)==h for k,h in plan['sha'].items())
    doc=dict(cases=second(),params=plan['choice'],model=MODEL,code={f:sha(f) for f in ['replicate.py','tune_real.py','fresh.py','abc_gate.py','flash_compare.py','direct_locked.json']},note='After first 600, evaluate exact next 600 in same deterministic order. Share clusters but no repeated question IDs. Same policies, reader and paired tests. Stop after second batch. No re-selection. Show first and second separately and combined.')
    if (P/'second_plan.json').exists():assert load('second_plan.json')==doc
    else:write('second_plan.json',doc)
    return doc
def main():
    plan=manifest()
    with Engine('second') as db:
        cost0=charge(db)['rate_est']
        for ds in 'HLB':
            done={i for i, in db.sql('select cid from evaluations group by cid having count(*)=3')}
            pending=[i for i,d in plan['cases'].items() if i not in done and ds==d]
            def task(i,x):
                if db.stop.is_set() or cost0+engine.estimate(db.usage)>2.98:
                    db.stop.set();raise RuntimeError('stop')
                q,mm=limited(x)
                stage=API(db,i,'joint')
                estimates=estimate(q,mm,stage);actions=controls(estimates,plan['params'])
                for arm in sorted('ABC',key=lambda a:digest(i+a)):
                    code=actions[arm];prompt=render(q,mm,code,[False]*len(mm))
                    if db.get(i,arm):
                        check(db.get(i,arm)['prompt']==digest(prompt),'changed replay');continue
                    api=API(db,i,arm)
                    ans=api.ask('answer',prompt,128) if prompt else engine.DROP
                    verdict=beam.score(x,ans,api) if ds=='B' else dict(label=grade(api,x,ans))
                    check(verdict['label'] in ['C','H','O'],'invalid grade')
                    db.put(dict(case=i,arm=arm,ds=ds,prompt=digest(prompt),empty=not prompt,nchar=len(prompt),answer=ans,grade=verdict,calls=stage.calls+api.calls,scores=estimates,code=code,inputs=digest(jsondump([q,mm]))))
            errors=Counter();n=0
            with ThreadPoolExecutor(max_workers=14) as ex:
                fs=[ex.submit(task,c,x) for c,x in raw(ds,pending)]
                for f in as_completed(fs):
                    try:f.result();n+=1
                    except Exception as exc:
                        txt=str(exc)[:75] if type(exc)==RuntimeError and 'sk-' not in str(exc) else type(exc).__name__
                        errors[txt]+=1
                        if sum(errors.values())>=4:db.stop.set()
                    if n and n%80==0 and not errors:print('second',ds,n,db.state(),flush=True)
            print('second',ds,n,charge(db),dict(errors),flush=True)
            if errors:raise SystemExit(2)
if __name__=='__main__':main()
