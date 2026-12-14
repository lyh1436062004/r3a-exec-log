"""Trace where cost-matrix action hints enter the frozen read path. Never impute counterfactual grades."""
from collections import Counter
from dataclasses import replace
from engine import PREV,OUT,API,Engine,check,load,table,write,digest
from frozen import read_rows,features
from scoped import scoped_view
from admission import review_prompt,assess
from flash import Session
from gate import stage
from released import release
from beam import beam_data
from beam_extensions import custom
from metrics_core import pair
from check_tables import csvrows

FOCUS=('VOUCH','KEEP','REFUTE')
ALLOWED=('KEEP','VOUCH','REFUTE','BLOCK','QUALIFY','DEMOTE')

class FixedReview:
    def __init__(self,api):
        self.api=api
        self.prompts=[]
        self.decoded=[]
    def ask(self,purpose,prompt,*args,**kwargs):
        self.prompts.append((purpose,prompt))
        try:
            result=self.api.ask(purpose,prompt,*args,**kwargs)
        except RuntimeError as error:
            self.decoded.append(RuntimeError(str(error)))
            raise
        self.decoded.append(result)
        return result

class Replay:
    """Hold the output of an earlier review fixed solely to inspect the downstream prompt."""
    def __init__(self,trace,ev):
        self.ev=ev
        self.trace=trace
        self.i=0
    def ask(self,purpose,prompt,*args,**kwargs):
        saved,original=self.trace.prompts[self.i]
        check(purpose==saved,'unexpected review stage')
        expected=original.replace(self.ev.markers(),'') if self.ev.markers() else original
        check(prompt==expected,'change outside priority fields')
        self.i+=1
        result=self.trace.decoded[self.i-1]
        if isinstance(result,RuntimeError):raise result
        return result

def counts(pool,key,acts,review,answer,content,withheld):
    c=Counter(acts)
    check(set(c)<=set(ALLOWED),'unexpected matrix action '+str(set(c)-set(ALLOWED)))
    active=bool(review or answer)
    n=sum(c[k] for k in FOCUS)
    check(not active or n>0,'priority without matrix action')
    check(not content or answer,'content outside generator')
    return dict(pool=pool,case=digest('public/v2/'+key)[:20],items=len(acts),priority=n,
                **{k:c[k] for k in ALLOWED},review_change=int(review),answer_change=int(answer),
                content_change=int(content),any_change=int(active),withheld=int(withheld))

def ordinary(ds):
    out=[]
    with Engine('long',True) as stream:
        for r in read_rows(ds):
            cid=r['case_id']
            view=features(ds,r)
            ev=scoped_view(**view)
            neutral=replace(ev,focus=())
            acts=[x['action'] for x in view['records']]
            trace=FixedReview(Session(None,cid,'calibrated'))
            replay=Replay(trace,ev)
            if ds=='H':
                prompt,info=stage('calibrated',ev,trace)
                ref=load(PREV/'local/runs/calibrated/H'/(cid.split(':')[-1]+'.json'))
                check(digest(prompt or '')==ref['prompt_hash'] and info==ref['decision'],'profile mismatch')
                stripped,_=stage('calibrated',neutral,replay)
            else:
                obj=assess(ev,trace)
                frozen=assess(neutral,replay)
                check(obj==frozen,'review not fixed')
                api=API(stream,cid,'release')
                prompt,info=release(ev,obj,'release',api)
                ref=stream.get(cid,'release')
                check(info==ref['decision'],'control mismatch')
                if prompt is not None:check(api.ask('answer',prompt,128)==ref['answer'],'session mismatch')
                check(api.calls==ref['calls'][:ref['boundary']],'unmatched reader')
                stripped,_=release(neutral,frozen,'release',API(stream,cid,'release'))
            check(replay.i==len(trace.prompts),'changed review usage')
            check((prompt is None)==(stripped is None),'unexpected veto change')
            review_changed=bool(trace.prompts and review_prompt(ev)!=review_prompt(neutral))
            if prompt:
                expected=prompt
                for line in prompt.splitlines():
                    if line.startswith('A2 review priority (fallible hints only,'):expected=expected.replace(line,'')
                check(expected==stripped,'non-marker change')
            out.append(counts(ds,cid,acts,review_changed,prompt!=stripped,False,prompt is None))
        check(stream.client is None and stream.count==0,'unanticipated network')
    return out

def dated():
    out=[]
    with Engine('beam',True) as stream:
        for r in beam_data():
            cid=r['case_id']
            view=r['view']
            f=view['features']
            before,info=custom(view,'contract',None)
            no_hints={**view,'features':{**f,'actions':{}}}
            after,reduced=custom(no_hints,'contract',None)
            check(info['route']==reduced['route'] and info['weak']==reduced['weak'],'rules drift')
            ref=stream.get(cid,'contract')
            check(info==ref['decision'] and API(stream,cid,'contract').ask('answer',before,128)==ref['answer'],'dated mismatch')
            body=before.rsplit('\n</conversation>',1)[0]!=after.rsplit('\n</conversation>',1)[0]
            check(body==(info['units']!=reduced['units']),'visibility change')
            out.append(counts('B',cid,list(f['actions'].values()),False,before!=after,body,False))
        check(stream.client is None and stream.count==0,'unexpected network')
    return out

def development():
    """Recheck actual historical pairs where the only intervention was the priority line."""
    import run_gate
    from pools import base
    records=base()
    output=[]
    for d in 'HL':
        for row in read_rows(d):
            cid=row['case_id']
            if records[cid]['split']!='dev':continue
            plain,focus=[run_gate.work(row,a,None,PREV/'local/runs'/a/d,True) for a in ('no_matrix','base')]
            same=plain['prompt_hash']==focus['prompt_hash']
            check(not same or (plain['answer']==focus['answer'] and plain['label']==focus['label']),'equivalent prompt disagreement')
            output.append(dict(pool=d,case=digest('public/v2/'+cid)[:20],prompt_changes=int(not same),
                      answer_changes=int(plain['answer']!=focus['answer']),without=plain['label'],with_priority=focus['label']))
    check(len(output)==len({r['case'] for r in output})==602,'incomplete historical experiment')
    table(OUT/'matrix_development.csv',output)
    for d in 'HL':
        part=[r for r in output if r['pool']==d]
        print(d,'prior dev',len(part),sum(x['prompt_changes'] for x in part),sum(x['answer_changes'] for x in part),
              Counter(x['without']+x['with_priority'] for x in part),flush=True)

def run():
    development()
    rows=[]
    for d in 'HLB':
        part=dated() if d=='B' else ordinary(d)
        print(d,len(part),Counter((v['review_change'],v['answer_change'],v['content_change']) for v in part),flush=True)
        rows+=part
    # Join scores only after determining which prompts contain matrix-dependent priority cues.
    source={r['case']:r for f in ('pairs_hl.csv','pairs_beam.csv') for r in csvrows(OUT/f)}
    check(len(source)==len(rows)==len({r['case'] for r in rows})==4333,'missing rows')
    stats={}
    for d in 'HLB':
        data=[r for r in rows if r['pool']==d]
        sums={k:sum(x[k] for x in data) for k in data[0] if k not in ('pool','case')}
        parts={}
        for k in (1,0):
            selected=[source[r['case']] for r in data if r['any_change']==k]
            if selected:parts[str(k)]=pair(selected,'release')
        stats[d]=dict(n=len(data),sums=sums,by_active=parts)
        print(d,'actions',sums,'direct v release',[(k,v['refH'],v['H']) for k,v in parts.items()])
    table(OUT/'priority_trace.csv',rows)
    write(OUT/'priority_audit.json',dict(data=stats,model_calls=0,
        scope='Input dependence only. Existing reviews are held fixed for the answer-prompt check. No counterfactual responses or scores.'))
if __name__=='__main__':run()
