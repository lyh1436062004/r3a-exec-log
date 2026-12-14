"""Final BEAM schema repair, without touching the locked answer head or rubric scoring."""
from beam import *
from beam import score as regular

def adjudicate(row,answer,api):
    try:return regular(row,answer,api)
    except RuntimeError as err:
        if 'beam_judge_schema' not in str(err) or 'ValueError' not in str(err):raise
        p=SimpleNamespace(**row['probe'])
        check(p.ability=='event_ordering','Additional repair only for event ranks')
        prompt=validation.judge_prompt(p,answer)
        prompt+=f"""
The candidate's answer may combine several events in one sentence. Rank each matched event by the order of its first separate mention, including within the same sentence. For any missing event use null. No duplicate integers, ties or zero ranks. Do NOT change the number of entries.
Return only JSON with a boolean false_core and a ranks array of exactly {len(p.rubric)} items, one per rubric event in rubric order. An integer position refers to the order in the proposed answer, not the reference order."""
        try:
            return api.ask('beam_judge_positions',prompt,768,lambda t:validation.parse_grade(t,p),as_json=True)
        except RuntimeError as err:
            if 'ValueError' not in str(err):raise
        # One named field per rubric item avoids dropped nulls. Keys are mapped to the original array in order.
        keys=['event_'+str(k+1) for k in range(len(p.rubric))]
        layout='\n'.join(k+' = '+str(x) for k,x in zip(keys,p.rubric))
        prompt=validation.judge_prompt(p,answer)+f"""
Instead of the ranks array use a JSON key for EACH event, including unmatched ones.
{layout}
Return a JSON object with false_core (boolean) and ALL of {', '.join(keys)}. Each event value must be null if absent or a distinct one-based position in order of first separate mention in the candidate. Do not repeat positions or reuse a mention. Do not omit any keys."""
        def unroll(raw):
            obj=json.loads(raw)
            return validation.parse_grade(jsondump(dict(false_core=obj['false_core'],ranks=[obj[k] for k in keys])),p)
        try:return api.ask('beam_judge_keys',prompt,950,unroll,as_json=True)
        except RuntimeError as err:
            if not any(t in str(err) for t in ('ValueError','KeyError','TypeError')):raise
        prompt=validation.judge_prompt(p,answer)+f"""
For this event alignment, replace ranks by an ordered list of event IDs. Identify the matched rubric events in the order they first appear in the candidate. Include each matched rubric ID exactly once, and omit missing events. Do not use the order in the reference. Return only JSON containing the boolean false_core and the list matched, with string IDs from this list:
{layout}"""
        def ordered(raw):
            o=json.loads(raw)
            listed=o['matched']
            check(isinstance(listed,list) and all(x in keys for x in listed) and len(listed)==len(set(listed)),'invalid ordering')
            ranks=[listed.index(k)+1 if k in listed else None for k in keys]
            return validation.parse_grade(jsondump(dict(false_core=o['false_core'],ranks=ranks)),p)
        return api.ask('beam_judge_matched',prompt,1000,ordered,as_json=True)

def checked(rows,arms,verify):
    lock=load(OUT/'beam_locked.json')
    check(filehash(SOURCE)==lock['source'] and filehash(Path(__file__).with_name('beam.py'))==lock['code']
          and filehash(Path(__file__).with_name('beam_extensions.py'))==lock['extension'],'BEAM lock mismatch')
    with Engine(NAME,verify) as engine:
        evaluate(engine,rows,arms,infer,adjudicate,workers=5,verify=verify,every=500)
        for arm in arms:print(arm,Counter(engine.get(x['case_id'],arm)['grade']['label'] for x in rows))

if __name__=='__main__':
    verify='--verify' in sys.argv
    rows=beam_data()
    checked(rows,['direct','contract'],verify)
    if verify:checked([r for r in rows if r['split']=='dev'],['transfer','cautious'],True)
