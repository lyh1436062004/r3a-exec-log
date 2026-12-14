"""Qualify or correct a mismatched premise before falling back to a blanket refusal."""
from evidence_audit import *
from admission import REVIEW_GUIDE

MISMATCH="""A question may misidentify the underlying event or require a premise the evidence contradicts. Look for a precise alternative, a correction or an explicit negative. If the question cannot be answered as asked, clearly state the mismatch, give only well-supported parts and say exactly what remains unknown. Do not imply that an adjacent event resolves the question. Avoid a guessed quantity. When an indirect but unambiguous answer is supported, give the specific answer first."""
def release(ev,review,arm,api):
    policy='audited' if arm=='safe_release' else 'scoped'
    prompt,info=audit_decision(ev,review,policy,api)
    if not info.get('veto'):return prompt,info
    gap=info['veto'].removeprefix('unresolved_')
    if ev.route=='count' and gap not in ('conflict','entity','attribute'):return prompt,info
    if gap in ('time','operand','scope','none') and not info.get('audit',{}).get('groups'):return prompt,info
    if arm=='safe_release' and gap in ('time','operand'):return prompt,info
    m={i for group in info.get('audit',{}).get('groups',[]) for i in group}
    updated={**review,'ids':list(dict.fromkeys(review['ids']+sorted(m)))}
    v=restricted(ev,updated)
    v=replace(v,rules=v.rules+'\n'+MISMATCH)
    info['qualified']=info.pop('veto')
    info['after']=len(v.units)
    return scoped_prompt(v),info

def deliver(view,arm,api):
    prompt,info=release(view['ev'],view['review'],arm,api)
    return (UNKNOWN if prompt is None else api.ask('answer',prompt,common.GEN_MAX_TOKENS)),info

def run():
    arms=['release','safe_release']
    marker=OUT/'release_plan.json'
    if not marker.exists():freeze(marker,dict(code=filehash(Path(__file__)),arms=arms,
        time=datetime.now(timezone.utc).isoformat(),prior_aggregates_seen=True,primary='release',sensitivity='safe_release'))
    check(filehash(Path(__file__))==load(marker)['code'],'release plan mismatch')
    verify='--verify' in sys.argv
    with Engine('long',verify) as e:
        rows=cases('all')
        evaluate(e,rows,arms,deliver,score,workers=9,verify=verify,every=250)
        for arm in arms:print(arm,Counter(e.get(r['case_id'],arm)['grade']['label'] for r in rows))

if __name__=='__main__':run()
