"""Directly tune using new dev QA. Do not inspect fresh check outcomes before locking."""
from fresh import *
D={'H':180,'L':60,'B':60}
def design():
    with (P/'local/signals.jsonl').open() as f:
        rows=[json.loads(r) for r in f]
    idsdev={}
    for ds,n in D.items():
        selected=sorted([r['case'] for r in rows if r['split']=='dev' and r['ds']==ds],key=lambda i:digest('fresh/4624/'+i))[:n]
        idsdev.update({i:ds for i in selected})
    assert len(idsdev)==sum(D.values())
    check_ids=ids()
    assert not {r['cluster'] for r in rows if r['case'] in idsdev}&{r['cluster'] for r in rows if r['case'] in check_ids}
    plans=[['A',.5,1,0]]
    for t in [.3,.5,.7]:
        plans.append(['B',t,1,0])
        for k,d in [(.5,1),(2,1),(4,0)]:
            plans.append(['C',t,k,d])
    doc=dict(development=idsdev,grid=plans,hashes={n:sha(n) for n in ['tune_real.py','abc_gate.py','flash_compare.py','fresh.py','fresh_plan.json']},score='Minimize 2*H+O on 300 dev cases, tie by closer to 0.5 and via less asymmetric k, then d. Prefer candidates losing at most 1 pp accuracy to A, else minimize accuracy loss. Evaluate locked choices on 600 check, paired, resampling source groups within datasets. Choose a more complex policy for deployment only with lower H and non-lower C, paired uncertainty excluding zero improvement on weighted loss. Otherwise use A. No per-case routing. Original 600 comparison with legacy-dev parameters is separate.')
    if (P/'direct_plan.json').exists():assert doc==load('direct_plan.json')
    else:write('direct_plan.json',doc)
    return doc
def act(vals,p):
    s=[[r*v*(100-c)/1e6,r*v*c/1e6,r*(100-v)/1e4,0,'',0] for r,v,c in vals]
    return policy(s,p,0)
def dev_one(cid,x,ds,plans,db):
    q,mm=limited(x)
    api=API(db,cid,'dev')
    scores=estimate(q,mm,api)
    acts=[act(scores,pa) for pa in plans]
    pool={}
    for code in sorted(set(acts),key=lambda h:digest(cid+h)):
        prompt=render(q,mm,code,[False]*len(mm))
        ans=api.ask('answer',prompt,128) if prompt else engine.DROP
        verdict=beam.score(x,ans,api) if ds=='B' else dict(label=grade(api,x,ans))
        check(verdict['label'] in ['C','H','O'],'invalid grade')
        pool[code]=dict(answer=ans,grade=verdict,hash=digest(prompt))
    db.put(dict(case=cid,arm='dev',ds=ds,acts=acts,pool=pool,scores=scores,inputs=digest(jsondump([q,mm])),calls=api.calls))
def tune():
    plan=design();gr=plan['grid']
    with Engine('direct_dev') as db:
        done={a for a, in db.sql('select cid from evaluations')}
        start=charge(db)['rate_est']
        for ds in 'HLB':
            need={c for c,v in plan['development'].items() if v==ds and c not in done}
            def once(c,x):
                if db.stop.is_set() or start+engine.estimate(db.usage)>3.35:
                    db.stop.set();raise RuntimeError('stop')
                dev_one(c,x,ds,gr,db)
            errors=Counter();n=0
            with ThreadPoolExecutor(max_workers=10) as ex:
                futures={ex.submit(once,c,x):c for c,x in raw(ds,need)}
                for f in as_completed(futures):
                    try:f.result();n+=1
                    except Exception as exc:
                        txt=str(exc)[:80] if type(exc)==RuntimeError and 'sk-' not in str(exc) else type(exc).__name__
                        errors[txt]+=1
                        if sum(errors.values())>=4:db.stop.set()
                    if n and n%40==0 and not errors:print('dev',ds,n,db.state(),flush=True)
            print(ds,n,charge(db),dict(errors),flush=True)
            if errors:raise SystemExit(2)
        records={i:json.loads(y) for i,y in db.sql('select cid,record from evaluations')}
        assert records.keys()==plan['development'].keys()
    # Equal weight per sampled question. No check outcomes read.
    rows=[];alllabels=[]
    for i,r in records.items():
        alllabels.append(dict(case=i,ds=r['ds'],**{f'p{j}':r['pool'][c]['grade']['label'] for j,c in enumerate(r['acts'])}))
    table('dev_blind_outcomes.csv',sorted(alllabels,key=lambda r:r['case']))
    for j,params in enumerate(gr):
        count=Counter(r[f'p{j}'] for r in alllabels)
        rows.append(dict(p=j,arm=params[0],t=params[1],k=params[2],d=params[3],correct=count['C'],hallucination=count['H'],omission=count['O'],loss=2*count['H']+count['O']))
    def rank(r):
        return (max(0,rows[0]['correct']-3-r['correct']),r['loss'],round(abs(r['t']-.5),4),abs(np.log2(r['k'])),r['d'])
    choice={a:gr[min((r for r in rows if r['arm']==a),key=rank)['p']] for a in 'ABC'}
    table('dev_qa.csv',rows)
    lock=dict(choice=choice,sha={f:sha(f) for f in ['dev_blind_outcomes.csv','dev_qa.csv','direct_plan.json']})
    if (P/'direct_locked.json').exists():assert load('direct_locked.json')==lock
    else:write('direct_locked.json',lock)
    print('Locked',choice,flush=True)
def confirm():
    plan=design();doc=load('direct_locked.json')
    for name,h1 in doc['sha'].items():assert sha(name)==h1
    par=doc['choice']
    with Engine('fresh_rel',True) as db:
        rel={c:json.loads(s) for c,s in db.sql('select cid,record from evaluations')}
    assert ids().keys()==rel.keys()
    acts={i:{a:act(x["scores"],p) for a,p in par.items()} for i,x in rel.items()}
    table('direct_actions.csv',[dict(case=i,ds=d,**acts[i]) for i,d in ids().items()])
    with Engine('fresh_answer') as db:
        cost0=charge(db)['rate_est']
        done={i for i, in db.sql("select cid from evaluations where arm in ('tA','tB','tC') group by cid having count(*)=3")}
        for ds in 'HLB':
            pending=[i for i,d in ids().items() if d==ds and i not in done]
            def task(i,x):
                if db.stop.is_set() or engine.estimate(db.usage)>1.65:
                    db.stop.set();raise RuntimeError('stop')
                q,mm=limited(x)
                check(rel[i]['inputs']==digest(jsondump([q,mm])),'view changed')
                for arm in sorted('ABC',key=lambda a:digest(i+a)):
                    name='t'+arm
                    code=acts[i][arm]
                    prompt=render(q,mm,code,[False]*len(mm))
                    if db.get(i,name):
                        check(db.get(i,name)['prompt']==digest(prompt),'changed replay')
                        continue
                    api=API(db,i,name)
                    ans=api.ask('answer',prompt,128) if prompt else engine.DROP
                    verdict=beam.score(x,ans,api) if ds=='B' else dict(label=grade(api,x,ans))
                    check(verdict['label'] in ['C','H','O'],'invalid grade')
                    db.put(dict(case=i,arm=name,ds=ds,prompt=digest(prompt),empty=not prompt,nchar=len(prompt),answer=ans,grade=verdict,calls=api.calls))
            with ThreadPoolExecutor(max_workers=10) as ex:
                fs=[ex.submit(task,c,x) for c,x in raw(ds,pending)]
                for f in as_completed(fs):f.result()
            print('confirm',ds,len(pending),db.state(),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='tune':tune()
    else:confirm()
