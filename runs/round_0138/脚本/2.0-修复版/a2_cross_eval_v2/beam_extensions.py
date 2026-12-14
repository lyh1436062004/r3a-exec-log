"""Route-specific evidence requirements for the long-context A2 answer head."""
from beam import render, check

CONTRACTS={
 'polar':"Treat both a positive and a negative answer as factual claims. Locate every statement about that exact relation including denials, even in a later block. Say 'the records conflict' and specify the competing versions when both are present, without taking sides. Distinguish updates from unresolved inconsistency. If only indirect context exists, specify why the yes/no fact is unconfirmed.",
 'duration':"Treat arithmetic as a separate operation. First verify each endpoint matches the exact actor, activity, milestone, modality and period asked. Use event dates expressed within messages, resolving relative expressions against each turn. Only then subtract calendar dates (exclusive difference) and give the elapsed time, with both dated events. If the two matching anchors cannot both be pinpointed, give the supported anchor and say exactly which other date is unspecified. Do not silently use turn dates as event dates.",
 'order':"Identify requested milestones independently of retrieval order. Construct a dated sequence using their FIRST actual mentions aligned to the question (or occurrence dates if it asks when events happened). Limit it to supported milestones of the right thread, in ascending date order. Cite enough identifying detail in each short step. If order is unresolved give verifiable dated anchors and identify the gap rather than forcing an ordering.",
 'summary':"Compress a broad set of relevant facts into a compact semicolon-separated list. Make the summary specific to the exact entity and aspect requested. Differentiate plans, suggestions, unresolved alternatives and completed events. Omit unsupported context.",
 'recall':"Before giving a specific fact, seek the strongest counterexample. Check later changes, denials, same-name people, related projects, time window and exact role. Explicit revisions replace superseded statements. If inconsistent statements remain, explicitly note the conflict and give both versions. For a count, enumerate distinct matching items internally, checking completeness before committing to a total. If the exact request is unsupported, name the missing fact and supply only directly supported parts.",
}
def custom(view,arm,api):
    check(arm=='contract','Unknown variant')
    prompt,info=render(view,'transfer')
    typ=info['route']
    if typ=='advice':
        return prompt,info
    prefix,question=prompt.rsplit('\nLive question: ',1)
    rule=prefix.index('. ',prefix.index('in particular blocks '))+2
    short=prefix[:rule]
    if info['weak']:short+="Only commit when direct evidence covers all requested qualifiers. "
    return short+CONTRACTS[typ]+'\nLive question: '+question,info
