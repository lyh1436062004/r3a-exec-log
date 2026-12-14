"""Summarize MemTrapBench coverage without network calls. Never replace the balanced primary table."""
import argparse
from collections import Counter
from engine import OUT, Engine, write, check, get_records, table, evaluate, load, digest, jsondump
from external import select,infer,score
from external_summary import comparison, groupings

def counts(rows,done):
    direct={c for (c,a) in done if a=='direct'}
    release={c for (c,a) in done if a=='release'}
    ids={r['case_id'] for r in rows}
    return dict(total=len(ids),direct=len(ids&direct),release=len(ids&release),paired=len(ids&direct&release),
                pending_direct=len(ids-direct),pending_release=len(ids-release),missing_pairs=len(ids-(direct&release)))

def run(export=False):
    rows=select('trap')
    with Engine('external',True) as e:
        done=set(e.sql("SELECT cid,arm FROM evaluations WHERE cid like 'trap:%'"))
        info=counts(rows,done)
        print('All',info)
        sections={s:counts([r for r in rows if r['section']==s],done) for s in sorted({x['section'] for x in rows})}
        for k,v in sections.items():print(k,v['paired'],'of',v['total'])
        if not export:return
        check(info['paired']==info['total']==1050,'Full extension not yet available')
        evaluate(e,rows,['direct','release'],infer,score,workers=5,verify=True,every=1050)
        check(not e.count and e.client is None,'Offline replay failed')
    rec=get_records('external')
    extra=OUT/'extension'
    results=[]
    items=[]
    for k,part in groupings('trap',rows).items():
        for arm in ['direct','ma']:
            results.append(comparison(part,arm,'release','score','trap',k,rec))
    for row in rows:
        cid=row['case_id']
        for arm in ('direct','release','ma'):
            if (cid,arm) not in rec:continue
            items.append(dict(case=digest('ext/'+cid)[:20],subset=row['section'],arm=arm,score=rec[cid,arm]['grade']['score']))
    table(extra/'memtrap_full_pairs.csv',items)
    table(extra/'memtrap_full_rates.csv',results)
    write(extra/'memtrap_full.json',dict(coverage=info,by_section=sections,comparisons=results,
                                        primary_scope_unchanged=load(OUT/'external/evaluation_scope.json')))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--export-full',action='store_true')
    run(ap.parse_args().export_full)
