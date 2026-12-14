"""Temporal and multiplicity safeguards, assessed separately from the first locked BEAM result."""
from beam_finish import adjudicate
from beam import *
from beam_extensions import custom

HOWMANY=re.compile(r'^(how (many|much)|what (is|was) the (total|number))\b',re.I)
PER=re.compile(r'\b(?:days?|weeks?|times?|months?|hours?) (?:a|per|each|every) (?:week|month|day|year)\b',re.I)
ORDERED=re.compile(r'\b(?:in which|order|chronolog\w*|first|then|steps|timeline)\b',re.I)
P={
'frequency':"""The request concerns a recurring schedule or a rate. Compare all versions including new schedules and revisions. Give only the latest applicable explicit value for that very arrangement. No averaging or extrapolation from a different calendar.""",
'count':"""Derive the answer by grouping distinct eligible items internally, merging repeated mentions of the same thing. If the user asks about mentions count the distinct reported examples across the entire conversation. Use explicit subtotals when present. Return the count first with a very short identifying list, one label per item. Respect the exact topic, actor, actions vs plans, and exclusions. If an essential quantity is not supported, name the gap. Avoid examples outside the requested set.""",
'one':"""Identify the exact entity and slot before reading for a value. Search for corrections, later revisions, and hard negatives even in short unrelated exchanges. Resolve an update using the latest applicable explicit user report. Distinguish what a prior assistant merely suggested. Give ONLY the most specifically supported requested value, with its essential qualifiers. For a mistaken premise, state precisely the discrepancy. If several answers are equally possible, identify what is ambiguous. No extra tangential details, extrapolation, citations or examples.""",
'date':"""Match the requested pair of milestones to reports including short incidental remarks. For each, distinguish the date stated WITHIN the message from the timestamp on the message. Resolve relative times locally. Check for rescheduling and whether the question concerns a plan, deadline or completed action. If both dates are identified, compute the elapsed difference in the requested unit (exclude the starting day), state it first and give the two dates. If either is not identifiable, state that limitation alone. Do not substitute similar milestones, dates of messages or other durations.""",
'polar':"""Check the entire record for both an assertion and an explicit denial of this same fact. If these exist, flag contradictory information, quote both positions briefly and ask which is correct, unless the user explicitly reconciled them. A later date alone need not resolve a contradiction. For a single unambiguous version give a short answer. If insufficient, state that the records do not establish this fact. Avoid commitments based on examples, hypothetical dialogue or suggested wording."""
}

def variant(view,arm,api):
    q=view['question'].strip()
    prompt,info=custom(view,'contract',api)
    typ=info['route']
    if PER.search(q):what='frequency'
    elif typ=='duration':what='date'
    elif typ=='polar':what='polar'
    elif typ=='recall' and HOWMANY.search(q):what='count'
    elif typ=='recall' or (typ=='order' and not ORDERED.search(q)):what='one'
    else:what=''
    info['check']=what
    if what:
        before,after=prompt.rsplit('\nLive question: ',1)
        end=before.index('. ',before.index('in particular blocks '))+2
        before=before[:end]
        if info['weak']:before+='Check whether each essential condition has support. '
        prompt=before+P[what]+'\nLive question: '+after
    return api.ask('answer',prompt,128),info

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--split',choices=['dev','check','all'],default='dev')
    p.add_argument('--verify',action='store_true')
    cfg=p.parse_args()
    if cfg.split!='dev':
        locked=load(OUT/'beam_time_locked.json')
        check(locked['code']==filehash(Path(__file__)),'changed time variant')
    rows=[x for x in beam_data() if x['split']==cfg.split or cfg.split=='all']
    with Engine('beam',cfg.verify) as e:
        evaluate(e,rows,['timeline'],variant,adjudicate,workers=10,verify=cfg.verify,every=300)
        for a in ('contract','timeline'):
            print(a,Counter((e.get(r['case_id'],'timeline')['decision']['check'],e.get(r['case_id'],a)['grade']['label']) for r in rows))
            print(Counter(e.get(r['case_id'],a)['grade']['label'] for r in rows))
