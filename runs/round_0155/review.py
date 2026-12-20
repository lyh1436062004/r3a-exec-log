"""Audit the switch in counterevidence availability. Keep all text local."""
from abc_gate import *
def work():
    cases=sorted([r for r in csv.DictReader((P/'actions_check.csv').open(encoding='utf-8-sig')) if 'R' in r['C'] and 'R' not in r['A']],key=lambda r:hashlib.sha256(('counter/'+r['case']).encode()).hexdigest())
    assert len(cases)==29 and all(r['ds']=='H' for r in cases)
    ids={r['case']:r for r in cases}
    h=Path('outputs/a2_mvp_v1/pools/memos_pool.jsonl')
    content={}
    for x in map(json.loads,h.open(encoding='utf8')):
        key=hashlib.sha256(('public/v2/'+x['case_id']).encode()).hexdigest()[:20]
        if key not in ids:continue
        r=ids[key];texts=[m.get('memory_value') or m.get('preference') or m.get('memory_key') or '' for m,t in zip(x['raw_memories'],r['C'],strict=True) if t=='R']
        content[key]=(x['question'],texts)
    assert set(ids)==set(content)
    return cases,content
if __name__=='__main__':
    cases,texts=work()
    if sys.argv[1]=='print':
        for i,r in enumerate(cases,1):
            if not int(sys.argv[2])<=i<=int(sys.argv[3]):continue
            q,ev=texts[r['case']]
            print(i,q)
            for m in ev:print(' -',m[:int(sys.argv[4])])
    else:
        scores=load('local/audit_labels.json')
        assert len(scores)==29 and set(scores.values())==set('TNU')
        out=[dict(case=r['case'],idx=i,label=scores[str(i)],new_counter_count=r['C'].count('R'),proxy_gain=int(r['C_H_counter']=='1' and r['A_H_counter']=='0')) for i,r in enumerate(cases,1)]
        table('counter_review.csv',out)
        print(Counter((r['label'],r['proxy_gain']) for r in out))
