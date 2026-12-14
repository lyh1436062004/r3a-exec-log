"""Compare deployment prompts, policies and answers against every primary cached case."""
from __future__ import annotations
from engine import *
from apply_release import run
from frozen import (adapt,estimate_cache_key,EstimateResult,build_estimator_prompt,read_rows)
from flash import Session
from urllib.parse import quote
from contextlib import closing
from beam import beam_data
from prepare_beam import BASE,MAX_TOKENS,SNAPSHOT,dump

class Historical:
    def __init__(self,d,cid,view,live=None,estimator=None,endpoint=None):
        self.d,self.cid,self.view=d,cid,view
        self.prior=Session(None,cid,'calibrated')
        self.live=live
        self.estimator,self.endpoint=estimator,endpoint
        self.prompt_hash=None
        self.est_count=0

    def estimate(self,prompt,maximum,decode):
        self.est_count+=1
        check(maximum==MAX_TOKENS and self.est_count==1,'changed estimation request')
        if self.d=='H':
            rec=load(HOLD/'estimates'/f"{self.view['line_no']:04d}.json")
            check(rec['case_id']==self.cid and digest(prompt)==rec['prompt_sha256'] and
                  any(e.get('model')==MODEL and e.get('ok') for e in rec['events']),'H estimate mismatch')
            return EstimateResult.from_dict(rec['estimate'])
        if self.d=='L':
            rec=load(LOLD/'estimates/longmemeval'/(quote(self.cid,safe='')+'.json'))
            orig=adapt(self.view['raw_memories'],'longmemeval')
            check(rec['case_id']==self.cid and rec['model']==MODEL and build_estimator_prompt(self.view['question'],orig)==prompt
                  and rec['input_hash']==estimate_cache_key(self.view['question'],orig,MODEL),'L estimate mismatch')
            return EstimateResult.from_dict({k:rec[k] for k in EstimateResult.__dataclass_fields__})
        req={'model':SNAPSHOT,'messages':[{'role':'user','content':prompt}],'temperature':0,'enable_thinking':False,
             'max_tokens':maximum,'stream':False,'response_format':{'type':'json_object'}}
        key=digest(dump((self.endpoint,req)))
        with LOCK:row=self.estimator.execute('SELECT text FROM responses WHERE request_key=?',(key,)).fetchone()
        check(row is not None,'unmatched BEAM posterior')
        return decode(row[0])

    def ask(self,purpose,prompt,maximum,decode=str,*,as_json=False):
        if purpose=='estimate':
            check(as_json,'expected JSON')
            return self.estimate(prompt,maximum,decode)
        if purpose=='answer':self.prompt_hash=digest(prompt)
        target=self.prior if self.d=='H' or purpose in ('admission','schema_retry') else self.live
        return target.ask(purpose,prompt,maximum,decode,as_json=as_json)

def one(d,r,e,db,url,conservative=False):
    cid=r['case_id']
    view=r if d!='B' else r['view']
    if d=='H':
        expected=load(PREV/'local/runs/calibrated/H'/(cid.split(':')[-1]+'.json'))
        arm,live='calibrated',None
    else:
        arm=('safe_release' if conservative else 'release') if d=='L' else 'contract'
        expected=e.get(cid,arm)
        live=API(e,cid,arm)
    kind={'H':'memos','L':'longmemeval','B':'dated_blocks'}[d]
    interface=Historical(d,cid,view,live,db,url)
    result=run(dict(system_kind=kind,question=view['question'],raw_memories=view['raw_memories']),interface,conservative)
    check(result['decision']==expected['decision'] and result['answer']==expected['answer'],'changed output '+cid)
    if d=='H':
        check(interface.prompt_hash==expected['prompt_hash'] and interface.prior.calls==expected['calls'][:expected['grade_start']],'H trace')
    else:
        check(live.calls==expected['calls'][:expected['boundary']],'inference trace mismatch')
    check(interface.est_count==1,'estimate not consumed')
    check(result['visible_units']==0 if result['withheld'] else result['visible_units']>0,'visibility counter')
    return int(result['withheld']),result['visible_units']

def main():
    url=load(BASE/'bailian_model.json')['base_url']
    audit={}
    with closing(sqlite3.connect((BASE/'requests.sqlite3').as_uri()+'?mode=ro&immutable=1',uri=True,
                                 check_same_thread=False)) as source:
        for d in 'HLB':
            rows=beam_data() if d=='B' else read_rows(d)
            with Engine('beam' if d=='B' else 'long',True) as e,ThreadPoolExecutor(5) as pool:
                count=list(pool.map(lambda r:one(d,r,e,source,url),rows))
                if d=='L':
                    safe=list(pool.map(lambda r:one(d,r,e,source,url,True),rows))
                    check(len(safe)==500,'incomplete sensitivity replay')
                check(not e.count and e.client is None,'unexpected traffic')
            audit[d]=dict(matched=len(count),withheld=sum(x[0] for x in count),visible_units=sum(x[1] for x in count))
            print(d,audit[d],flush=True)
            del rows
    check(sum(v['matched'] for v in audit.values())==4333,'incomplete deployment replay')
    write(OUT/'deployment_replay.json',dict(profiles=audit,network_calls=0,conservative_long={'matched':len(safe),'withheld':sum(x[0] for x in safe),'visible_units':sum(x[1] for x in safe)},
          code=filehash(Path(__file__).with_name('apply_release.py')),mismatches=0,
          interpretation='Replay of cached posteriors, admission decisions, pre-judge requests and exact answers. Not a fresh model run.'))
if __name__=='__main__':main()
