"""Recount a fixed historical text pilot. Reads only local labels. No model requests."""
from pathlib import Path
import json, csv, hashlib, argparse
from collections import Counter

def counts(rows):
    keys=('direct','no_admission','calibrated')
    assert len(set(r['case'] for r in rows))==len(rows)
    assert all(r[k] in ('C','H','O') for k in keys for r in rows)
    assert all(r['unanswerable']=='0' for r in rows)
    stats={}
    for k in keys:
        c=Counter(r[k] for r in rows)
        stats[k]={"counts":dict(c),"pct":{j:round(100*c[j]/len(rows),2) for j in 'CHO'}}
    comp={}
    for k in ('direct','no_admission'):
        t=Counter(r[k]+'-'+r['calibrated'] for r in rows)
        assert sum(t.values())==len(rows)
        change={j:stats['calibrated']['counts'][j]-stats[k]['counts'][j] for j in 'CHO'}
        assert sum(change.values())==0
        assert change['H']==t['C-H']+t['O-H']-t['H-C']-t['H-O']
        comp[k+'_to_calibrated']={"transitions":dict(sorted(t.items())),"net_change":change}
    return {"n":len(rows),"methods":stats,"pairs":comp}

def run(src,dst):
    with src.open(encoding='utf-8-sig',newline='') as f:
        rows=[r for r in csv.DictReader(f) if r['pool']=='H' and r['complete']=='1']
    assert {r['split'] for r in rows}=={'check','dev'}
    out={"source":"outputs/a2_evidence_gate_flash_v1/paired.csv","date":"2026-12-15",
         "sha256":hashlib.sha256(src.read_bytes()).hexdigest(), "selection":"pool H and complete 1 (historical supported annotations, post hoc only)",
         "labels":{"C":"correct","H":"hallucination","O":"omission"},
         "limits":"Text pilot, automated support selection, all includes dev. Check set held apart only within that iteration. Descriptive, not an independent replication. No multimodal results.",
         "all":counts(rows)}
    for split in ('dev','check'):
        out[split]=counts([r for r in rows if r['split']==split])
    results=out['all']
    assert results['n']==1368 and out['check']['n']==1066 and out['dev']['n']==302
    assert [tuple(z['counts'][i] for i in 'CHO') for z in results['methods'].values()]==[(1039,265,64),(1200,112,56),(1181,104,83)]
    assert results['pairs']['no_admission_to_calibrated']['net_change']=={'C':-19,'H':-8,'O':27}
    dst.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Checked',results['n'],'questions across 3 conditions. All label totals and transitions reconcile.')
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('paired_csv',type=Path)
    cli.add_argument('aggregate_json',type=Path)
    opt=cli.parse_args()
    run(opt.paired_csv,opt.aggregate_json)
