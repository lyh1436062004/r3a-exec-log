"""Reconstruct model scores from verified Flash caches. Call from the project root, Python -B."""
import csv, gzip, sys, json, sqlite3, re
from pathlib import Path
from urllib.parse import quote
from types import SimpleNamespace
from collections import Counter
from contextlib import closing
root=Path.cwd()
here=Path(__file__).resolve().parent
local=here/'local'
sys.path.insert(0,str(root/'脚本/2.0-修复版/a2_cross_eval_v2'))
from engine import OUT, PREV, MODEL
from frozen import read_rows, digest, adapt, check, build_estimator_prompt, estimate_cache_key, _load_cached, load, HOLD, LOLD, EstimateResult,filehash
from prepare_beam import BASE, FILE, SNAPSHOT, dump, MAX_TOKENS, validation, validate_estimate
from a2_schema import RELATIONS

def estimates_hl(ds,x):
    cid=x['case_id']
    rec=adapt(x['raw_memories'], 'memos' if ds=='H' else 'longmemeval')
    q=x['question']
    if ds=='H':
        a=load(HOLD/'estimates'/f"{x['line_no']:04d}.json")
        check(cid==a['case_id'] and digest(build_estimator_prompt(q,rec))==a['prompt_sha256'],'H identity')
        check(any(t.get('model')==MODEL and t.get('ok') for t in a['events']),'H model')
        e=EstimateResult.from_dict(a['estimate'])
    else:
        path=LOLD/'estimates/longmemeval'/(quote(cid,safe='')+'.json')
        a=load(path)
        check(cid==a['case_id'] and a['model']==MODEL,'L identity')
        e=_load_cached(path,estimate_cache_key(q,rec,MODEL),rec)
    return e

def beam_rows():
    check(filehash(FILE)==load(OUT/'beam_source.json')['compressed'],'BEAM input hash')
    model=load(BASE/'bailian_model.json')
    check(model['requested_model']==SNAPSHOT,'B model')
    with closing(sqlite3.connect((BASE/'requests.sqlite3').as_uri()+'?mode=ro&immutable=1',uri=True)) as db,gzip.open(FILE,'rt',encoding='utf8') as f:
        for line in f:
            x=json.loads(line)
            rec,prompt=validation.estimator_prompt(SimpleNamespace(system_kind='longmemeval',question=x['question'],raw_memories=x['raw_memories']))
            req=dict(model=SNAPSHOT,messages=[dict(role='user',content=prompt)],temperature=0,enable_thinking=False,max_tokens=MAX_TOKENS,stream=False,response_format=dict(type='json_object'))
            k=digest(dump((model['base_url'],req)))
            hit=db.execute('SELECT text FROM responses WHERE request_key=?',(k,)).fetchone()
            check(hit is not None,'missing B input hash')
            e=validate_estimate(json.loads(hit[0]),rec)
            yield x,e

def pack(e,count):
    check(e and not e.failed and len(e.memories)==count,'wrong length')
    a=[]
    for i in range(1,count+1):
        m=e.memories['m'+str(i)]
        p=m.relation_posterior
        check(set(p)==set(RELATIONS) and min(p.values())>=0 and abs(sum(p.values())-1)<1e-5,'bad vector')
        a.append([p['SUPPORT']+p['CURRENT'],p['REFUTE'],p['SUPERSEDED'],p['INSUFFICIENT'],m.entity_match, int(m.condition_present and m.condition_satisfied!='TRUE')])
    return a

def gold(ds,x,meta):
    # Isolated evaluation-only annotations. Not passed to the controller.
    target=[]
    if ds=='H':
        groups=x['support_evidence_results']
        if groups and all(t['status']=='supported' and t['best_memory_ids'] for t in groups):
            target=[sorted(int(j[1:])-1 for j in t['best_memory_ids']) for t in groups]
        check(bool(target)==(meta['complete']=='1'),'H support')
    elif ds=='L':
        if not x['original_question_id'].endswith('_abs') and x['all_answer_sessions_retrieved']:
            target=[[int(j[1:])-1] for j in x['gold_memory_ids']]
            check(len(target)==len(set(x['answer_session_ids'])),'L positive')
    neg=ds=='H' and meta['kind']=='Memory Conflict' and bool(re.match(r'^no\b',str(x['gold_answer']),re.I))
    abst=(ds=='L' and meta['unanswerable']=='1') or (ds=='B' and meta['kind']=='abstention')
    return dict(groups=target,neg=neg,abst=abst,kind=meta['kind'])
def main():
    local.mkdir(parents=True,exist_ok=True)
    index={}
    for f in ['pairs_hl.csv','pairs_beam.csv']:
        with (OUT/f).open(encoding='utf-8-sig') as fr:
            for t in csv.DictReader(fr):
                check(t['case'] not in index,'duplicate')
                index[t['case']]=t
    with (local/'signals.tmp').open('w',encoding='utf8') as g,(local/'score_only.tmp').open('w',encoding='utf8') as h:
        for ds in 'HLB':
            n=cnt=0
            rows=beam_rows() if ds=='B' else ((x,estimates_hl(ds,x)) for x in read_rows(ds))
            for x,e in rows:
                i=digest('public/v2/'+x['case_id'])[:20]
                t=index.pop(i)
                check(t['pool']==ds,'wrong pool')
                mem=pack(e,len(x['raw_memories']))
                g.write(json.dumps(dict(case=i,ds=ds,cluster=t['cluster'],split=t['split'],suff=e.sufficiency,signals=mem))+'\n')
                h.write(json.dumps(dict(case=i,**gold(ds,x,t)))+'\n')
                cnt+=len(mem)
                n+=1
            print(ds,n,cnt,flush=True)
    check(not index,'missing cases')
    for f in ['signals','score_only']:
        (local/(f+'.tmp')).replace(local/(f+'.jsonl'))
if __name__=='__main__':main()
