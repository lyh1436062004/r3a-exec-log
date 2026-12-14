"""MemAdapter, official method-aligned system prompts, with compact counterfactual card serialization."""
from engine import *
from functools import lru_cache

@lru_cache(None)
def template(i):
    text=next(DS.glob(f'ma_0{i}_*.txt')).read_text(encoding='utf8').strip()
    a,b=text.removeprefix('SYSTEM PROMPT').strip().split('USER PROMPT TEMPLATE')
    check('RETRIEVED_MEMORIES' in b and ('CURRENT_QUERY' in b)==(i!=1),'Prompt input mismatch')
    return a.strip(),b.strip()

def messages(i,mem,q=None,bundle=None,retry=False):
    sysmsg,user=template(i)
    data={'CURRENT_QUERY':q,'RETRIEVED_MEMORIES':mem,('MEMORY_BOUNDARY_CARDS' if i==2 else 'MEMORY_USE_INSTRUCTIONS'):bundle}
    user=re.sub(r'\{\{([A-Z_]+)\}\}',lambda m:data[m.group(1)] if m.group(1)=='CURRENT_QUERY' else jsondump(data[m.group(1)]),user)
    if i==1:
        sysmsg=sysmsg.split('OUTPUT SCHEMA')[0].rstrip()+"""
OUTPUT SCHEMA (compact serialization takes precedence over field names above)
Return a single JSON object. Map every original memory_id to one array of this form:
[[task_type, hypothetical_request, evidence_configuration, support, scope, limitation],
 [task_type, hypothetical_request, evidence_configuration, support, scope, limitation],
 comparison_finding, conditional_use_rule, boundary_summary]
Each field is a brief specific phrase of about 3-7 words. The first two tuples are two contrasting settings with the corresponding assessments. Index alignment replaces setting IDs. Example of the shape: {"m1":[["...","...","...","...","...","..."],["...","...","...","...","...","..."],"...","...","..."]}. Use all memory IDs exactly once, in order, with meaningful content. No other keys."""
    if i==2:
        sysmsg+="\nEach card is indexed by its memory ID. Compact card format is [[task_type, hypothetical_request, evidence_configuration, support, scope, limitation], [same fields for contrasting setting], comparison_finding, conditional_use_rule, boundary_summary]. Use all memory IDs. Be concise."
    if retry and i in (1,2):
        user+="\nReturn complete valid JSON for these memory IDs in order: "+', '.join(m['memory_id'] for m in mem)+'. Follow the output schema.'
    return [{'role':'system','content':sysmsg},{'role':'user','content':user}]

def read_items(raw,seq,i):
    try:
        z=json.loads(raw)
        if not isinstance(z,dict):return {}
        if i==1:
            z=z.get('memory_boundary_cards',z)
            if not isinstance(z,dict):return {}
            return {key:v for key,v in z.items() if key in seq and isinstance(v,list) and len(v)==5 and
                    all(isinstance(x,list) and len(x)==6 and all(isinstance(t,str) and t.strip() for t in x)
                        for x in v[0:2]) and all(isinstance(t,str) and t.strip() for t in v[2:])}
        z=z['memory_use_instructions']
        return {x['memory_id']:x for x in z if isinstance(x,dict) and x.get('memory_id') in seq and x.get('use_instruction') and x.get('rationale')}
    except (ValueError,KeyError,TypeError):return {}

def recover_arrays(raw,seq):
    """Recover a misplaced closing bracket only when exactly 15 intact quoted values remain."""
    out={}
    marks=list(re.finditer(r'"(m\d+)"\s*:\s*(?=\[)',raw))
    for j,m in enumerate(marks):
        if m[1] not in seq:continue
        part=raw[m.end():marks[j+1].start() if j+1<len(marks) else None]
        pattern=r'"(?:\\.|[^"\\])*"'
        if re.sub(pattern,'',part).strip(' \r\n\t,[]{}'):continue
        try:v=[json.loads(s) for s in re.findall(pattern,part)]
        except ValueError:continue
        if len(v)==15 and all(isinstance(s,str) and s.strip() for s in v):
            out[m[1]]=[v[:6],v[6:12],*v[12:]]
    return out

def memadapter(view,api,cap=128):
    q=view['question']
    mem=view['memories']
    seq=[m['memory_id'] for m in mem]
    check(len(seq)==len(set(seq)) and len(seq)>0,'Duplicate or empty memory')
    cards=None
    issues=[]
    for i,name in [(1,'induce'),(2,'reflect')]:
        found={}
        parts=[]
        for rep in range(3):
            missing=[m for m in mem if m['memory_id'] not in found]
            if not missing:break
            ms=missing if i==1 and rep else mem
            prompt=messages(i,ms,q if i==2 else None,cards,rep>0)
            # Store raw replies as well, so schema repairs can be reproduced without API access.
            raw=api.ask('ma_'+name,prompt,min(32768,800+len(ms)*(370 if i==1 else 210)+rep*311),as_json=True)
            items=read_items(raw,seq,i)
            parts.append(raw)
            for key,x in items.items():found.setdefault(key,x)
            if len(found)!=len(seq):issues.append([i,len(seq)-len(found)])
        # If the service repeatedly emits a surplus bracket after the two settings, ask for
        # the same fields as named JSON members. Only missing IDs are retried, never answers.
        if i==1 and len(found)!=len(seq):
            for part in parts:
                for key,value in recover_arrays(part,seq).items():found.setdefault(key,value)
        if i==1 and len(found)!=len(seq):
            for start in range(0,len(mem),4):
                block=[m for m in mem[start:start+4] if m['memory_id'] not in found]
                if not block:continue
                for repeat in range(3):
                    msg=messages(1,block)
                    fmt=msg[0]['content'].split('OUTPUT SCHEMA')[0]
                    schema=('Output one JSON object mapping every memory ID to a JSON object with fields A, B, comparison, rule, summary. '
                            'A and B must each be arrays of six short strings [task type, hypothetical request, evidence configuration, support, scope, limitation] for two contrasting settings. '
                            'comparison, rule, summary must each be a nonempty string. No additional wrappers or commentary.')
                    msg[0]['content']=fmt+schema
                    out=api.ask('ma_induce_schema',msg,2400+repeat*400,as_json=True)
                    try:
                        z=json.loads(out)
                        z=z.get('memory_boundary_cards',z)
                        mapped={mid:[v[k] for k in ('A','B','comparison','rule','summary')] for mid,v in z.items() if mid in seq}
                        for key,val in read_items(jsondump(mapped),seq,1).items():found.setdefault(key,val)
                    except (AttributeError,ValueError,TypeError,KeyError):pass
                    if all(m['memory_id'] in found for m in block):break
        check(len(found)==len(seq),'Incomplete MemAdapter '+name)
        if i==1:cards={k:found[k] for k in seq}
        else:inst=[found[k] for k in seq]
    final=messages(3,mem,q,{'memory_use_instructions':inst})
    return api.ask('answer',final,cap),{'units':len(seq),'repairs':issues}
