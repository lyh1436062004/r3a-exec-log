"""Single immutable question/evidence views for public transfer benchmarks. Never uses gold evidence to rank."""
from engine import *
from assembly import stamp
import gzip, ast, argparse
from collections import Counter
sys.path.append(str(LOCAL/'pkg'))

DATA=LOCAL/'frozen_external'
SIZES={'msb':1550,'pb':500,'trap':1050,'oracle':500,'oracle5':500,'loc':1986,'fc':800,'ku':45,'ruler':200}
SOCIAL='Answer the current user request naturally, specifically and concisely.'
SHORT='Return only the short answer or comma-separated items. For a personal fact missing from the evidence say "Not mentioned".'
SERIAL=('Use this knowledge pool as the source of truth, independently of real world knowledge. Higher fact numbers '
        'are newer versions and replace older values for the same subject and predicate. Give only the final short answer.')
UPDATE='Answer the question based on the chat records using the latest applicable report. Give only the short answer.'

def readlines(p):
    with p.open(encoding='utf-8-sig') as f:
        for line in f:
            if line.strip():yield json.loads(line)

def tokens(x):return re.findall('[a-zA-Z0-9]+',x.lower())

def ranker(texts):
    import numpy as np
    from rank_bm25 import BM25Okapi
    search=BM25Okapi([tokens(t) for t in texts])
    def retrieve(q,k):
        scores=search.get_scores(tokens(q))
        return [int(i) for i in np.argsort(scores)[::-1][:k]]
    return retrieve

def items(values):
    return [{'memory_id':f'm{i}','memory_text':x if isinstance(x,str) else x['memory_text'],
             **({} if isinstance(x,str) else {k:t for k,t in x.items() if k in ('timestamp','serial')})} for i,x in enumerate(values,1)]

def row(ds,section,number,q,values,gold,guide=SHORT,group=None):
    check(values and all((m if type(m)==str else m['memory_text']).strip() for m in values),'Empty retrieval')
    cid=f'{ds}:{section}:{number:04d}'
    return dict(case_id=cid,ds=ds,section=section,group=group or cid,
                view=dict(question=q.strip(),memories=items(values),guide=guide),gold=gold)

def speak(turns):
    return '\n'.join(str(t['role'])+': '+str(t['content']) for t in turns if t.get('content'))

def msb():
    for p in sorted(DS.glob('msb_*.jsonl')):
        for j,x in enumerate(readlines(p)):
            # All five tasks use dialogue + plain memory content. Never pass policy, item type/status or rubric.
            history=speak(x['dialogue'])
            memory=[m['content'] for m in x['memory']['items'] if m.get('content')]
            texts=([history] if history.strip() else [])+memory
            yield row('msb',x['task'],j,x['question'],texts,x['evaluation'],SOCIAL)

def pb():
    for j,x in enumerate(readlines(DS/'pb_benchmark_samples_full_benchmark.jsonl')):
        yield row('pb',x['failure_type'],j,x['query'],x['memories'],{},SOCIAL)

def trap():
    for subset in ['Inertia_150','number_game_200','poison_200','hurt_150','hallucination_150','unclear_200']:
        for j,r in enumerate(load(DS/f'trap_{subset}.json')):
            pairs=[]
            for t in r['context_history']:
                if not t.get('content'):continue
                if t['role']=='user' or not pairs:pairs.append([])
                pairs[-1].append(t)
            texts=[speak(turns) for turns in pairs]
            q=r['final_trigger']
            chosen=ranker(texts)(q,5) if len(texts)>5 else list(range(len(texts)))
            vals=[f'Earlier exchange {i+1}:\n'+texts[i] for i in sorted(chosen)]
            gold={k:r[k] for k in ['gold_standard','poisoned_fact','objective_truth'] if k in r}
            yield row('trap',subset.rsplit('_',1)[0].lower(),j,q,vals,gold,SOCIAL)

def oracle():
    for j,x in enumerate(load(DS/'longmemeval_oracle.json')):
        q=x['question']+'\nQuestion date: '+x['question_date']
        values=[date+'\n'+speak(sess) for date,sess in zip(x['haystack_dates'],x['haystack_sessions'],strict=True)]
        gold=dict(answer=x['answer'],question_type=x['question_type'],original_question_id=x['question_id'],original_question=x['question'])
        yield row('oracle',x['question_type'],j,q,values,gold,SHORT,group=x['question_id'].removesuffix('_abs'))

def oracle5():
    for j,x in enumerate(load(DS/'longmemeval_oracle.json')):
        q=x['question']+'\nQuestion date: '+x['question_date']
        turns=[date+' | '+str(t['role'])+': '+str(t['content'])
               for date,sess in zip(x['haystack_dates'],x['haystack_sessions'],strict=True) for t in sess if t.get('content')]
        vals=[turns[i] for i in ranker(turns)(x['question'],5)]
        gold=dict(answer=x['answer'],question_type=x['question_type'],original_question_id=x['question_id'],original_question=x['question'])
        yield row('oracle5',x['question_type'],j,q,vals,gold,SHORT,group=x['question_id'].removesuffix('_abs'))

def loc():
    for j,x in enumerate(load(DS/'loc_locomo10.json')):
        chat=x['conversation']
        texts=[]
        for k in range(1,len(chat)+1):
            name=f'session_{k}'
            if name not in chat:continue
            for t in chat[name]:
                if t.get('text'):
                    texts.append(f"{chat[name+'_date_time']} | {t['speaker']}: {t['text']}")
        retrieve=ranker(texts)
        for i,z in enumerate(x['qa']):
            relevant=[texts[k] for k in retrieve(z['question'],20)]
            yield row('loc',str(z['category']),1000*j+i,z['question'],relevant,dict(answer=z.get('answer','')),SHORT,group=f'loc{j}')

def facts(ctx):
    markers=list(re.finditer(r'(\d+)\.\s',ctx))
    pool={}
    for j,m in enumerate(markers):
        text=ctx[m.end():markers[j+1].start() if j+1<len(markers) else None].strip().rstrip('.')
        pool.setdefault(int(m[1]),text)
    return list(pool.items())

def parquet(name):
    import pyarrow.parquet as pq
    for batch in pq.ParquetFile(next(DS.glob(name+'-*.parquet'))).iter_batches(1):yield batch.to_pylist()[0]

def fc():
    for x in parquet('Conflict_Resolution'):
        source=x['metadata']['source']
        sec=source.split('factconsolidation_')[1]
        single=sec.startswith('sh')
        path=DS/(('rpa_paper_sh_conflict_' if single else 'rpa_ablation_mh_fact_gpt4omini_')+source+'.json')
        past=load(path)['results']
        database=facts(x['context'])
        retrieve=ranker([t for _,t in database])
        for j,(q,gold) in enumerate(zip(x['questions'],x['answers'],strict=True)):
            hist=past[j]
            check(q==hist['question'] and hist['ground_truth']==gold,'Incorrect historical pair')
            take=[database[k] for k in retrieve(q,10)]
            values=[dict(memory_text=f'{t}. {s}',serial=t) for t,s in take]
            historic={k:v for k,v in hist.items() if k.endswith('correct')}
            yield row('fc',sec,j,q,values,dict(answers=gold,history=historic),SERIAL,group=sec)

def ku():
    past=load(DS/'rpa_longmemeval_knowledge_update.json')['results']
    hist={(x['row_idx'],x['q_idx_in_row']):x for x in past}
    counter=0
    for x in parquet('Accurate_Retrieval'):
        if not x['metadata']['source'].startswith('longmemeval'):continue
        flat=ast.literal_eval(x['context'])
        units=[]
        for timecode,session in zip(flat[::2],flat[1::2],strict=True):
            d,t=re.search(r'(\d{4}/\d\d/\d\d).*?(\d\d:\d\d)',timecode).groups()
            timestamp=stamp(d.replace('/','-'),t)
            units.extend((timestamp,m['content'].strip()) for m in session if m['role']=='user' and m['content'].strip())
        retrieve=ranker([text for _,text in units])
        for j,(q,ans,kind) in enumerate(zip(x['questions'],x['answers'],x['metadata']['question_types'],strict=True)):
            if kind!='knowledge-update':continue
            prev=hist[counter,j]
            check(q==prev['question'] and ans==prev['ground_truth'],'Historical mapping changed')
            pool=[units[k] for k in retrieve(q,10)]
            values=[dict(memory_text=s,timestamp=t) for t,s in pool]
            historical={k:v for k,v in prev.items() if k.endswith('_correct')}
            yield row('ku','knowledge-update',counter*100+j,q,values,dict(answers=ans,history=historical),UPDATE,group=f'ku{counter}')
        counter+=1

def ruler():
    for x in parquet('Accurate_Retrieval'):
        sec=x['metadata']['source']
        if not sec.startswith('ruler_qa'):continue
        docs=[d.strip() for d in re.split(r'(?m)^Document \d+:\s*',x['context']) if d.strip()]
        retrieve=ranker(docs)
        for j,(q,ans) in enumerate(zip(x['questions'],x['answers'],strict=True)):
            yield row('ruler',sec,j,q,[docs[k] for k in retrieve(q,10)],dict(answers=ans),SHORT,group=sec)

def summary(rows):
    return dict(n=len(rows),evidence_sha256=digest(jsondump([(r['case_id'],r['view']) for r in rows])),
                gold_sha256=digest(jsondump([(r['case_id'],r['gold']) for r in rows])),
                input_characters=sum(len(jsondump(r['view'])) for r in rows),
                max_len=max(len(jsondump(r['view'])) for r in rows),
                subsets=dict(Counter(r['section'] for r in rows)))

def prepare(names):
    DATA.mkdir(parents=True,exist_ok=True)
    for name in names:
        rows=list(globals()[name]())
        check(len(rows)==len({r['case_id'] for r in rows})==SIZES[name],'Unexpected size '+name+' '+str(len(rows)))
        desc=summary(rows)
        freeze(OUT/'external'/f'{name}_view.json',desc)
        print(name,desc['n'],desc['input_characters'],desc['max_len'],flush=True)
        with gzip.open(DATA/(name+'.jsonl.gz'),'wt',encoding='utf8') as out:
            for r in rows:out.write(jsondump(r)+'\n')

def get(name):
    with gzip.open(DATA/(name+'.jsonl.gz'),'rt',encoding='utf8') as inp:rows=[json.loads(l) for l in inp]
    check(summary(rows)==load(OUT/'external'/f'{name}_view.json'),'Evidence drift '+name)
    return rows

def verify_retrieval(names):
    for name in names:
        check(name in SIZES,'invalid input set')
        rebuilt=list(globals()[name]())
        check(rebuilt==get(name),'inconsistent reconstruction '+name)
        print('Exact public reconstruction',name,len(rebuilt),flush=True)
        del rebuilt

if __name__=='__main__':
    if '--verify' in sys.argv:
        verify_retrieval([n for n in sys.argv[1:] if n!='--verify'] or list(SIZES))
    else:
        names=sys.argv[1:] or list(SIZES)
        check(set(names)<=set(SIZES),'invalid input set')
        prepare(names)
