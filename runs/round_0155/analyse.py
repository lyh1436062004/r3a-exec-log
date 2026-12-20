"""Read-only verification of all three runs and paired cluster intervals, no model calls."""
from tune_real import *
from collections import Counter,defaultdict
def records(name):
    with Engine(name,True) as db:
        d={(cid,arm):json.loads(rec) for cid,arm,rec in db.sql('select cid,arm,record from evaluations')}
        seen={k:(cid,model,txt,finish,stage) for k,cid,model,txt,finish,stage in db.sql('select k,cid,model,txt,finish,stage from replies')}
        assert all(t[1]==MODEL for t in seen.values())
        for (i,a),r in d.items():
            assert r['case']==i and r['arm']==a
            for call in r['calls']:
                if call['key'] in seen:assert seen[call['key']][0]==i
            if 'answer' in r:
                gen=[u for u in r['calls'] if u['stage']=='answer']
                assert (r['empty'] and not gen and r['answer']==engine.DROP) or (not r['empty'] and len(gen)==1 and seen[gen[0]['key']][2]==r['answer'])
        return d,dict(**charge(db),by_stage=dict(Counter(t[4] for t in seen.values())),lengths=dict(Counter(t[4] for t in seen.values() if t[3]!='stop')),models=sorted({t[1] for t in seen.values()}),failures=db.sql('select count(*) from events where ok=0')[0][0])
def readrows(f):
    with (P/f).open(encoding='utf-8-sig') as g:return list(csv.DictReader(g))
def fullstat():
    cc,stat=records('change_flash')
    fr,stat1=records('fresh_answer')
    rel,stat2=records('fresh_rel')
    dev,stat3=records('direct_dev')
    assert len(cc)==229*3 and len(fr)==600*6 and len(rel)==600 and len(dev)==300
    verify=load('direct_locked.json')
    assert all(sha(f)==s for f,s in verify['sha'].items())
    assert all(sha(f)==s for f,s in load('direct_plan.json')['hashes'].items())
    plans=verify['choice']
    idx={r['case']:r for r in readrows('actions_check.csv')}
    refusal=load('local/refusal.json') if (P/'local/refusal.json').exists() else {}
    paired=[]
    for tag,f,data,prefix in [('legacy','actions_check.csv',cc,''),('transfer','fresh_actions.csv',fr,''),('direct','direct_actions.csv',fr,'t')]:
        for item in readrows(f):
            i=item['case'];result=dict(study=tag,case=i,pool=item['ds'],cluster=idx[i]['cluster'])
            if tag!='legacy':
                for a in 'ABC':
                    pa=(plans if tag=='direct' else config())[a]
                    assert act(rel[i,'joint']['scores'],pa)==item[a]
            if tag=='legacy' and len({item[a] for a in 'ABC'})==1:
                for a in 'ABC':result.update({a:'=',a+'_empty':int(set(item[a])=={'X'}),a+'_refusal':'',a+'_prompt':'',a+'_answer':''})
            else:
                for a in 'ABC':
                    r=data[i,prefix+a]
                    assert r['ds']==item['ds'] and r['empty']==(set(item[a])=={'X'})
                    key=digest(i+'|'+r['answer'])
                    result.update({a:r['grade']['label'],a+'_empty':int(r['empty']),a+'_refusal':int(refusal[key]) if refusal else '',a+'_prompt':r['prompt'][:16],a+'_answer':digest(r['answer'])[:16]})
                for a,b in ['AB','AC','BC']:
                    assert (result[a+'_prompt']==result[b+'_prompt'])==(item[a]==item[b])
                    if result[a+'_prompt']==result[b+'_prompt']:assert result[a+'_answer']==result[b+'_answer']
                    if result[a+'_answer']==result[b+'_answer']:assert result[a]==result[b]
            paired.append(result)
    second,stat4=records('second')
    assert len(second)==1800
    second_ids=load('second_plan.json')['cases']
    assert not set(second_ids)&{i for i,_ in fr}
    actions=[]
    for i,ds in second_ids.items():
        result=dict(study='second',case=i,pool=ds,cluster=idx[i]['cluster'])
        row=second[i,'A']
        actrow=dict(case=i,ds=ds)
        for a in 'ABC':
            r=second[i,a]
            assert r['ds']==ds and r['inputs']==row['inputs'] and r['scores']==row['scores']
            assert r['code']==act(r['scores'],plans[a])
            actrow[a]=r['code']
            key=digest(i+'|'+r['answer'])
            result.update({a:r['grade']['label'],a+'_empty':int(r['empty']),a+'_refusal':int(refusal[key]),a+'_prompt':r['prompt'][:16],a+'_answer':digest(r['answer'])[:16]})
        for a,b in ['AB','AC','BC']:
            assert (result[a+'_prompt']==result[b+'_prompt'])==(actrow[a]==actrow[b])
            if result[a+'_prompt']==result[b+'_prompt']:assert result[a+'_answer']==result[b+'_answer']
            if result[a+'_answer']==result[b+'_answer']:assert result[a]==result[b]
        actions.append(actrow)
        paired.append(result)
    table('second_actions.csv',actions)
    table('paired_qa.csv',paired)
    write('usage.json',dict(changed=stat,fresh=stat1,rel=stat2,dev=stat3,second=stat4,abstention=load('abstention_usage.json')))
    return paired
def ci(data):
    # Preserve clusters, resample independently within source pools.
    rng=np.random.default_rng(4624)
    draws=10000
    total=np.zeros((draws,3,5));den=np.zeros(draws)
    def vv(r,a):
        return [int(r[a]==c) for c in 'CHO']+[2*int(r[a]=='H')+int(r[a]=='O'),int(r[a+'_refusal'] or 0)]
    for ds in sorted(set(x['pool'] for x in data)):
        groups=defaultdict(list)
        for x in data:
            if x['pool']==ds:groups[x['cluster']].append([vv(x,a) for a in 'ABC'])
        arr=np.array([np.sum(y,axis=0) for y in groups.values()],float)
        ns=np.array([len(y) for y in groups.values()],float)
        n=len(ns)
        for j in range(0,draws,400):
            weights=rng.multinomial(n,np.full(n,1/n),size=400).astype(float)
            total[j:j+400]+=(weights@arr.reshape(n,-1)).reshape(400,3,5)
            den[j:j+400]+=weights@ns
    return total/den[:,None,None]*100
def summarize(paired):
    counts=[];contrast=[]
    for study in ['legacy','transfer','direct','second','combined']:
        for grp in ('H','L','B','HLB'):
            items=[r for r in paired if (r['study'] in ['direct','second'] if study=='combined' else r['study']==study) and r['pool'] in grp]
            n=len(items)
            active=[r for r in items if r['A']!='=']
            for a in 'ABC':
                c=Counter(r[a] for r in active)
                counts.append(dict(study=study,pool=grp,arm=a,n_all=n,n_scored=len(active),correct=c['C'],hallucination=c['H'],omission=c['O'],refusal=sum(int(r[a+'_refusal']) for r in active) if active[0][a+'_refusal']!='' else '',empty_scored=sum(r[a+'_empty'] for r in active),weighted=2*c['H']+c['O']))
            draw=ci(items)
            for j,k in [(1,0),(2,0),(2,1)]:
                a,b='ABC'[j],'ABC'[k]
                stats=dict(study=study,pool=grp,delta=a+'-'+b,N=n,prompts_changed=sum(r[a+'_prompt']!=r[b+'_prompt'] for r in active),answers_changed=sum(r[a+'_answer']!=r[b+'_answer'] for r in active),old_H_fixed=sum(r[b]=='H' and r[a]!='H' for r in active),new_H=sum(r[b]!='H' and r[a]=='H' for r in active))
                for m,metric in enumerate(['correct','hallucination','omission','weighted','refusal']):
                    if counts[-3+j][metric]=='':continue
                    diff=counts[-3+j][metric]-counts[-3+k][metric]
                    low,high=np.percentile(draw[:,j,m]-draw[:,k,m],[2.5,97.5])
                    stats.update({metric:diff,metric+'_pp':round(100*diff/n,4),metric+'_lo':round(float(low),4),metric+'_hi':round(float(high),4)})
                contrast.append(stats)
    table('qa_counts.csv',counts);table('qa_contrasts.csv',contrast)
    for r in counts:
        if r['pool']=='HLB' or r['study']=='combined':print(' '.join(map(str,r.values())))
    for r in contrast:
        if r['pool']=='HLB':print(r['study'],r['delta'],r['hallucination'],r['hallucination_lo'],r['hallucination_hi'],r['weighted'],r['weighted_lo'],r['weighted_hi'])
if __name__=='__main__':summarize(fullstat())
