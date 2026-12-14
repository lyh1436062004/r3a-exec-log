"""Construct the two frozen common pools without sending A2 scores or labels to competitors."""
from engine import *
from frozen import read_rows,features
from scoped import scoped_view
from collections import defaultdict
import gzip

def base():
    with (PREV/'paired.csv').open(encoding='utf-8-sig',newline='') as f:
        b={a['case']:a for a in csv.DictReader(f)}
    check(len(b)==2533,'snapshot mismatch')
    return b

def presentation(ev):
    grouped=defaultdict(list)
    for mid,txt in ev.units:
        grouped[mid.split('t')[0]].append(txt)
    return {'question':ev.question,'memories':[{'memory_id':mid,'memory_text':'\n'.join(txts)}
            for mid,txts in grouped.items()]}

def inputs(ds):return LOCAL/f'pool_{ds}.jsonl.gz'

def rows_of(ds):
    with gzip.open(inputs(ds),'rt',encoding='utf8') as src:
        rows=[json.loads(l) for l in src]
    manifest=load(OUT/'pools.json')[ds]
    check(len(rows)==manifest['n'] and
          digest(jsondump([(r['case_id'],r['view']) for r in rows]))==manifest['view_signature'],'Pool drift')
    return rows

def prepare():
    b=base()
    diag={}
    for ds in 'HL':
        dest=inputs(ds)
        rows=[]
        signatures=[]
        with gzip.open(dest.with_suffix('.tmp'),'wt',encoding='utf8') as out:
            for r in read_rows(ds):
                cid=r['case_id']
                check(b[cid]['pool']==ds,'Unexpected pool')
                ev=scoped_view(**features(ds,r))
                view=presentation(ev)
                check(set(m['memory_id'] for m in view['memories'])<=
                      {f'm{i+1}' for i in range(len(r['raw_memories']))},'unexpected memory')
                z={k:r[k] for k in ('question','case_id','gold_answer','system_kind','original_question',
                                  'original_question_id','question_type') if k in r}
                z.update(view=view,split=b[cid]['split'])
                out.write(jsondump(z)+'\n')
                rows.append(z)
                signatures.append((cid,view))
        check(len(rows)==(2033 if ds=='H' else 500),'Missing rows')
        lengths=[len(jsondump(view)) for _,view in signatures]
        diag[ds]=dict(view_signature=digest(jsondump(signatures)),n=len(rows),chars=sum(lengths),max_chars=max(lengths),
                      memory_counts=dict(Counter(str(len(view['memories'])) for _,view in signatures)),
                      split=dict(Counter(r['split'] for r in rows)))
        print(ds,diag[ds],flush=True)
        dest.with_suffix('.tmp').replace(dest)
    freeze(OUT/'pools.json',diag)

if __name__=='__main__':prepare()
