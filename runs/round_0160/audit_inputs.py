import json,gzip
from pathlib import Path
from collections import Counter
sets={'HaluMem-Medium':'a2_mvp_v1/pools/memos_pool.jsonl','LongMemEval-S':'longmemeval_full_external_v1/pools/longmemeval_pool.jsonl','BEAM':'a2_cross_eval_flash_v2/local/beam.jsonl.gz'}
def raw(ds):
    path=Path('outputs')/sets[ds]
    with (gzip.open if path.suffix=='.gz' else open)(path,'rt',encoding='utf-8-sig') as h:
        for line in h:
            r=json.loads(line)
            if ds=='HaluMem-Medium' and r['run_id']!='memos_medium':
                continue
            yield r['raw_memories']
def present(s):
    return isinstance(s,str) and s.strip().lower() not in ('','none','n/a','null')
tot={}
for ds in sets:
    fields=Counter(); shapes=Counter()
    for arr in raw(ds):
        fields['n_questions']+=1
        fields['empty_results']+=int(not arr)
        for d in arr:
            fields['records']+=1
            if not isinstance(d,dict):
                fields['non_map']+=1
                continue
            shapes[tuple(sorted(d))]+=1
            main=any(present(d.get(k)) for k in ['memory_value','preference','content','memory','text'])
            fields['main_text']+=int(main)
            fields['only_reasoning_as_text']+=int(not main and present(d.get('reasoning')))
            fields['no_text']+=int(not main and not present(d.get('reasoning')))
            fields['vector_field']+=int(bool(set(d)&{'vector','embedding','embeddings','vectors','values'}))
    tot[ds]=dict(stats=dict(fields),shapes=shapes.most_common())
print(json.dumps(tot,ensure_ascii=False))
