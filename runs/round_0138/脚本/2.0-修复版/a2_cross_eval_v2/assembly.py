"""Use the released RPA LongMemEval candidate prompt and deterministic freshness pick."""
from engine import *
import ast
from functools import lru_cache

@lru_cache(None)
def literal(file,key):
    tree=ast.parse((DS/file).read_text(encoding='utf8'))
    for item in tree.body:
        if isinstance(item,ast.Assign) and any(isinstance(k,ast.Name) and k.id==key for k in item.targets):
            return ast.literal_eval(item.value)
    raise ValueError('Missing prompt: '+key)

DLINE=re.compile(r'(?m)^(\d{4}-\d\d-\d\d)(?: [A-Za-z]{3} (\d\d:\d\d))?(?:\n| )(?=user:|assistant:)')
DATE=re.compile(r'(?i)\[(?:Since|On|As of|Date|Time)[: ]+\s*(\d{4}-\d\d-\d\d)')
def stamp(d,t=None):
    return int(datetime.strptime(d+' '+(t or '00:00'),'%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc).timestamp())

def dated(view):
    for m in view['memories']:
        v=m['memory_text']
        if 'timestamp' in m:
            yield int(m['timestamp']),v
            continue
        dates=list(DLINE.finditer(v))
        if dates:
            for i,mm in enumerate(dates):
                text=v[mm.end():dates[i+1].start() if i+1<len(dates) else None]
                for z in re.finditer(r'(?ms)^user:\s*(.+?)(?=^(?:user|assistant):|\Z)',text):
                    if z[1].strip():yield stamp(*mm.groups()),z[1].strip()
        else:
            d=DATE.search(v)
            yield stamp(d[1]) if d else 0,v

def candidate_prompt(question,units):
    templ=literal('rpa_15_longmemeval_cross_benchmark.py','LME_CANDIDATE_PROMPT')
    return templ.replace('{question}',question).replace('{pool}','\n'.join(f'{t}. {x}' for t,x in units))

def parse_candidates(raw):
    try:
        z=json.loads(raw)['candidates']
        return [x for x in z if isinstance(x,dict) and str(x.get('serial','')).isdigit()]
    except (ValueError,KeyError,TypeError):return []

def latest(candidates):
    if not candidates:return '(no answer)',None
    pick=max(candidates,key=lambda x:int(x['serial']))
    entity=pick.get('answer_entity','')
    fact=pick.get('fact_text','')
    return str(f'{entity} ({fact})' if entity and fact else (entity or fact or '(no answer)')),int(pick['serial'])

def assembly(view,api,cap=128):
    units=list(dated(view))
    prompt=candidate_prompt(view['question'],units)
    raw=api.ask('rpa_candidates',prompt,4096,as_json=True)
    candidates=parse_candidates(raw)
    ans,ts=latest(candidates)
    return ans,dict(units=len(units),dated=sum(t>0 for t,_ in units),candidates=len(candidates),
                    no_answer=ts is None,unknown_selected_date=ts==0,
                    invented_marker=bool(ts is not None and ts not in {t for t,_ in units}))
