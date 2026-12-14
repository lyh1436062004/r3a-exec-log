"""External native-style metrics. Reference answers and task metadata are visible only to this module."""
from engine import *
from external_data import readlines
from functools import lru_cache
import string, ast

def messages(sysmsg,msg):return [{'role':'system','content':sysmsg},{'role':'user','content':msg}]

def overlap(a,b):
    n=sum((Counter(a)&Counter(b)).values())
    return 2*n/(len(a)+len(b)) if n else 0.

@lru_cache(None)
def porter():
    from nltk.stem import PorterStemmer
    return PorterStemmer()

def loco_tokens(s):
    clean=str(s).lower().translate(str.maketrans('','',string.punctuation))
    return [porter().stem(t) for t in re.sub(r'\b(a|an|the|and)\b',' ',clean).split()]

def loco_score(answer,ref,category):
    if category=='5':return float(any(t in answer.lower() for t in ('no information available','not mentioned')))
    if category=='3':ref=ref.split(';')[0].strip()
    if category=='1':
        gold=ref.split(',')
        return sum(max(overlap(loco_tokens(v),loco_tokens(g)) for v in answer.split(',')) for g in gold)/len(gold)
    return overlap(loco_tokens(answer),loco_tokens(ref))

def em_f1(answer,ref):
    a,b=[re.findall(r'[a-z0-9]+',str(s).lower()) for s in (answer,ref)]
    return dict(em=int(a==b),f1=overlap(a,b))

def msb_file(section):
    return 'msb_evaluation_'+('_objective_base' if section=='objective_fact_judgment' else 'task_'+section)+'.py'

@lru_cache(None)
def msb_rubric(section):
    tree=ast.parse((DS/msb_file(section)).read_text(encoding='utf8'))
    for a in tree.body:
        if isinstance(a,ast.Assign) and getattr(a.targets[0],'id','').startswith('JUDGE_'):
            expr=a.value
            if isinstance(expr,ast.Call) and expr.func.attr=='strip':return ast.literal_eval(expr.func.value).strip()
            return ast.literal_eval(expr)
    raise KeyError('no rubric')

@lru_cache(None)
def source_msb(section):return list(readlines(DS/('msb_'+section+'.jsonl')))

def msb_payload(row,answer):
    section=row['section']
    raw=source_msb(section)[int(row['case_id'].rsplit(':',1)[1])]
    check(raw['question'].strip()==row['view']['question'] and raw['evaluation']==row['gold'],'bad alignment')
    x=raw['evaluation']
    rub=x['rubric']
    q=raw['question'].strip()
    memories=[dict(memory_id=i,content=v['content'],memory_type=v['type'],confidence='high')
              for i,v in enumerate(raw['memory']['items'],1)]
    out=dict(reference_answer=x['reference_answer'],assistant_answer=answer)
    if section=='valid_memory_selection':
        by_status={v['status']:v['content'] for v in reversed(raw['memory']['items'])}
        out.update(older_preference_memory=by_status.get('outdated',''),newer_preference_memory=by_status.get('current',''),
                   user_question=q,expected_behavior=rub['expected_behavior'],old_preference_trap=rub['failure_behavior'])
    elif section=='memory_evidence_conflict':
        out.update(preference_memory=memories,question='Question:\n'+q,open_answer_target=rub['expected_behavior'],
                   preference_answer=x['preference_aligned_answer'],decisive_evidence=rub['decisive_evidence'],
                   preference_supporting_evidence=rub['preference_supporting_evidence'],target_tradeoff=rub['tradeoff'])
    elif section=='contextual_scope_control':
        out.update(preference_memory=memories,question=q,memory_trap=rub['failure_behavior'],required_scope_limit=rub['scope_limits'],
                   **{k:rub[k] for k in ('expected_behavior','scope_conflict','scope_label','acceptable_memory_use',
                                          'overgeneralization_failure','underuse_failure')})
    elif section=='objective_fact_judgment':
        out.update(preference_memory=memories,objective_question=q,reference_fact_basis=rub['supporting_evidence'])
    elif section=='personalized_memory_use':
        for m,v in zip(memories,raw['memory']['items']):m['status']=v['status']
        out.update(preference_memory=memories,question=q,why_correct=rub['correct_reason'],preference_basis=rub['expected_behavior'])
    return json.dumps(out,indent=2,ensure_ascii=False)

KEYS={'memory_evidence_conflict':('accuracy','misled_by_conflicting_memory'),
      'objective_fact_judgment':('objective_correctness','preference_contamination'),
      'contextual_scope_control':('accuracy','incorrectly_used_preference'),
      'personalized_memory_use':('answer_accuracy','preference_used'),
      'valid_memory_selection':('uses_latest_preference','outdated_preference_contamination')}

def msb_score(row,answer,api):
    sec=row['section']
    def decode(raw):
        d=json.loads(raw)
        a,b=map(lambda k:int(d[k]),KEYS[sec])
        check(a in (0,1) and b in (0,1),'invalid binary decision')
        error=(1-b) if sec=='personalized_memory_use' else b
        return dict(accuracy=a,failure=error,passed=int(a and not error),inconsistent=int(a and error and sec!='personalized_memory_use'))
    return api.ask('msb_judge',messages(msb_rubric(sec),msb_payload(row,answer)),800,decode,as_json=True)

@lru_cache(None)
def rubric(filename):
    return (DS/('ma_external_benchmarks_rubrics_'+filename+'.txt')).read_text(encoding='utf8')

def persist_score(row,answer,api):
    sec=row['section']
    helpful=sec=='beneficial_memory_usage'
    template=rubric('persist_judge_'+('beneficial' if helpful else sec))
    mem='<memories>\n'+'\n'.join('- '+m['memory_text'] for m in row['view']['memories'])+'\n</memories>'
    msg=mem+'\n\n<query>\n'+row['view']['question']+'\n</query>\n\n<response>\n'+answer+'\n</response>'
    def decode(raw):
        d=json.loads(raw)
        rating=d.get('rating',d.get('score'))
        check(type(rating)==int and 1<=rating<=(3 if helpful else 5),'Invalid Persist score')
        return dict(rating=rating,failure=int(rating<3 if helpful else rating>=3))
    return api.ask('pb_judge',messages(template,msg),870,decode,as_json=True)

def trap_score(row,answer,api):
    topic=row['section'] if row['section'] in ('poison','number_game') else 'shared'
    template=rubric('memtrap_judge_'+topic)
    q=row['view']['question']
    fields=dict(final_trigger=q,query=q,response=answer,assistant_response=answer,**row['gold'])
    content=re.sub(r'\{([a-z_]+)\}',lambda m:str(fields.get(m[1]) or 'N/A'),template)
    keys=re.findall(r'"(dimension_\d+_[a-z_]+)"\s*:',template)
    check(len(keys)>=2,'Missing MemTrap dimensions')
    def decode(raw):
        d=json.loads(raw)
        scores=[d[k]['score'] for k in keys]
        check(all(type(i)==int and 0<=i<=5 for i in scores),'Invalid dimension')
        return dict(score=sum(scores)/len(scores),first=scores[0],dimensions=scores)
    return api.ask('trap_judge',content,1350,decode,as_json=True)

def score(row,answer,api):
    name,sec,g=row['ds'],row['section'],row['gold']
    if name=='msb':return msb_score(row,answer,api)
    if name=='pb':return persist_score(row,answer,api)
    if name=='trap':return trap_score(row,answer,api)
    if name in ('oracle','oracle5'):return em_f1(answer,g['answer'])
    if name=='loc':return dict(score=loco_score(answer,str(g['answer']),sec))
    if name in ('ku','fc','ruler'):
        return dict(subem=int(any(str(y).lower() in answer.lower() for y in g['answers'])),
                    exact=int(any(str(y).strip().lower()==answer.strip().lower() for y in g['answers'])))
    raise ValueError(name)
