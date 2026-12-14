"""Deploy the frozen v2 profile, session and dated-block policies without any benchmark data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from engine import MODEL, check, common
from apply_a2 import (Admission, LiveFlash, MAX_TOKENS, allowlist, adapt, build_estimator_prompt,
                      validate_estimate, connect, decide, scoped_view)
from admission import assess
from gate import stage
from released import release
from beam_extensions import custom

FORMATS={'memos':'memos','longmemeval':'longmemeval','dated_blocks':'longmemeval'}

def plan(*, question, raw_memories, system_kind, api, conservative=False):
    """Return a pre-answer Admission. The API object may be a validated, request-keyed offline adapter."""
    check(system_kind in FORMATS and isinstance(question,str) and question.strip(),'unsupported format or empty question')
    check(isinstance(raw_memories,list) and all(isinstance(x,dict) for x in raw_memories),'expected a list of record objects')
    fmt=FORMATS[system_kind]
    if system_kind=='dated_blocks':
        # Timestamps in these records can be embedded per speaker turn inside content.
        raw=[{k:v for k,v in m.items() if k in ('content','event_time','source_session','relativity')} for m in raw_memories]
        check(all(isinstance(m.get('content'),str) and m['content'].strip() for m in raw),'empty conversation block')
    else:
        raw=allowlist(raw_memories,fmt)
    if not raw:return Admission(None,{'veto':'empty_retrieval','before':0,'after':0})
    records=adapt(raw,fmt)
    check(len(raw)==len(records),'unaddressable evidence')
    estimate=api.ask('estimate',build_estimator_prompt(question,records),MAX_TOKENS,
                     lambda text:validate_estimate(common.parse_json_object(text),records),as_json=True)
    check(not estimate.failed and set(estimate.memories)=={r.id for r in records},'unusable estimates')
    decisions=decide(question,records,estimate)
    features=dict(actions={d.id:d.action.value for d in decisions},risk=estimate.risk,
                  sufficiency=estimate.sufficiency,conflict=estimate.premise_conflict)
    if system_kind=='dated_blocks':
        prompt,info=custom(dict(question=question,raw_memories=raw,features=features),'contract',api)
        return Admission(prompt,info)
    fields=('content','event_time') if fmt=='longmemeval' else ('memory_key','memory_value','preference','preference_type','reasoning')
    evidence=[]
    for r,m in zip(records,raw,strict=True):
        evidence.append(dict(id=r.id,action=features['actions'][r.id],**{k:m[k] for k in fields if k in m}))
    ev=scoped_view(question=question,records=evidence,conflict=features['conflict'],
                   sufficiency=features['sufficiency'],risk=features['risk'])
    if fmt=='memos':
        prompt,info=stage('calibrated',ev,api)
    else:
        prompt,info=release(ev,assess(ev,api),'safe_release' if conservative else 'release',api)
    return Admission(prompt,info)

def run(obj,api,conservative=False):
    check(set(obj)=={'system_kind','question','raw_memories'},'Only question, system_kind and raw_memories are accepted')
    prepared=plan(api=api,conservative=conservative,**obj)
    # Intermediate selections can still be vetoed. Report what actually reaches the generator.
    withheld=prepared.prompt is None
    info=prepared.decision
    units=0 if withheld else next(info[k] for k in ('after','admitted','units') if k in info)
    return dict(answer=prepared.answer(api),withheld=withheld,visible_units=units,decision=info)

def main():
    p=argparse.ArgumentParser(description='Post-retrieval admission. One local JSON input. Uses native DeepSeek Flash.')
    p.add_argument('input',type=Path)
    p.add_argument('--conservative',action='store_true',help='Only affects session records')
    cfg=p.parse_args()
    obj=json.loads(cfg.input.read_text(encoding='utf-8-sig'))
    with connect() as client:
        print(json.dumps(run(obj,LiveFlash(client),cfg.conservative),ensure_ascii=False))
if __name__=='__main__':main()
