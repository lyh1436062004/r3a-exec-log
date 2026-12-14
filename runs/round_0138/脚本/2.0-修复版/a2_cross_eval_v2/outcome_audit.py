"""Paired outcome decomposition and agreement of exact same-question answer strings.

Evaluation only. This module does not choose a policy or produce any model responses.
"""
from collections import Counter, defaultdict
from engine import OUT, PREV, MODEL, check, digest, get_records, load, table, write
from check_tables import csvrows
from pools import base
from metrics_core import PAPERS, pair, arms

def decompose(rows, ref, policy='release'):
    full=pair(rows,policy,ref)
    m=full['matrix']
    joint=[x for x in rows if x[ref]!='O' and x[policy]!='O']
    good=m['HC']-m['CH']
    omit=m['HO']-m['OH']
    check(full['net_h']==good+omit,'net H not conserved')
    prev=m['HC']+m['HH']
    new=m['CH']+m['HH']
    check(len(joint)==m['CC']+m['CH']+m['HC']+m['HH'] and prev-new==good,'invalid shared subset')
    return dict(n=len(rows),refH=full['refH'],H=full['H'],net=full['net_h'],correct_net=good,
                omission_net=omit,joint_n=len(joint),joint_refH=prev,joint_H=new,
                joint_rr=(prev-new)/prev if prev else None,**m)

def joint_table(data):
    out=[]
    for d in 'HLB':
        group=[r for r in data if r['pool']==d]
        scopes={'all':group,'check':[r for r in group if r['split']=='check']}
        if d=='B':
            scopes.update({k+'_no_abstention':[r for r in v if r['kind']!='abstention'] for k,v in list(scopes.items())})
        else:
            scopes['complete']=[r for r in group if r['complete']=='1']
        for name,rows in scopes.items():
            for ref in arms(d):
                if ref=='release':continue
                for policy in (('release','safe_release') if d=='L' and ref in ('direct','reader') else ('release',)):
                    out.append(dict(pool=d,subset=name,comparator=ref,arm=policy,**decompose(rows,ref,policy)))
    table(OUT/'joint_transitions.csv',out)
    return out

def equalities(data):
    """Assign a local equivalence class. A class number has meaning only within one case."""
    bycase={r['case']:r for r in data}
    old=base()
    records=get_records('compare')
    long=get_records('long')
    beam=get_records('beam')
    types=['direct','no_admission','prior','reader','release','safe_release']+list(PAPERS)
    rows=[]
    for cid,prior in old.items():
        ds=prior['pool']
        case=digest('public/v2/'+cid)[:20]
        row=bycase[case]
        leaf=cid.split(':')[-1]+'.json'
        earlier=load(PREV/'local/blind_repeat'/ds/leaf)
        control=load(PREV/'local/runs/no_admission'/ds/leaf)
        check(earlier['case']==control['case']==cid and control['model']==MODEL and
              control['label']==row['no_admission'],'bad prior control')
        check(prior['repeat_direct']==earlier['direct'] and prior['repeat_calibrated']==earlier['calibrated'],
              'bad prior repeated grades')
        ids={a:digest(records[cid,a]['answer']) for a in PAPERS}
        ids['direct']=earlier['hashes']['direct']
        ids['no_admission']=digest(control['answer'])
        if ds=='H':
            ids['release']=earlier['hashes']['calibrated']
        else:
            ids['prior']=earlier['hashes']['calibrated']
            ids.update({a:digest(long[cid,a]['answer']) for a in ('reader','release','safe_release')})
        names={}
        vals={a:str(names.setdefault(ids[a],1+len(names))) if a in ids else '' for a in types}
        rows.append(dict(pool=ds,case=case,repeat_direct=earlier['direct'],repeat_calibrated=earlier['calibrated'],**vals))
    for (cid,arm),row in beam.items():
        if arm!='direct':continue
        case=digest('public/v2/'+cid)[:20]
        check(bycase[case]['pool']=='B','bad long conversation key')
        vals=dict.fromkeys(types,'')
        vals['direct']='1'
        vals['release']='1' if row['answer']==beam[cid,'contract']['answer'] else '2'
        rows.append(dict(pool='B',case=case,repeat_direct='',repeat_calibrated='',**vals))
    check(len(rows)==len(bycase)==len({x['case'] for x in rows}),'incomplete answer agreement table')
    table(OUT/'answer_equivalence.csv',rows)
    return rows

def audit(data,equality):
    bycase={r['case']:r for r in data}
    results={}
    for ds in 'HLB':
        mismatches=[]
        repeats=0
        fresh=Counter()
        original=[]
        synced=[]
        for r in equality:
            if r['pool']!=ds:continue
            row=bycase[r['case']]
            groups=defaultdict(list)
            for k,cls in r.items():
                if k in row and k not in ('case','pool') and cls:groups[cls].append(k)
            repeats+=int(any(len(names)>1 for names in groups.values()))
            normalized=row.copy()
            for names in groups.values():
                outcomes={a:row[a] for a in names}
                if len(set(outcomes.values()))>1:
                    mismatches.append(dict(case=r['case'],outcomes=outcomes))
                # The first recorded label by the fixed arm order takes precedence in a sensitivity analysis.
                for a in names:normalized[a]=row[names[0]]
            original.append(row)
            synced.append(normalized)
            if ds!='B':
                for key,tag in [('direct','direct'),('release' if ds=='H' else 'prior','calibrated')]:
                    fresh[tag+'_'+row[key]+r['repeat_'+tag]]+=1
        refs=['direct']+(['reader','no_admission','prior'] if ds=='L' else ['no_admission'] if ds=='H' else [])
        results[ds]=dict(n=len(original),questions_with_duplicates=repeats,disagreements=mismatches,
            old_judge_transitions=dict(fresh),fixed_precedence={a:pair(synced,'release',a) for a in refs},
            original={a:pair(original,'release',a) for a in refs})
        print(ds,'repeated',repeats,'disagreements',len(mismatches),
              {a:(t['refH'],t['H']) for a,t in results[ds]['fixed_precedence'].items()})
    write(OUT/'outcome_audit.json',results)
    return results

def run():
    data=csvrows(OUT/'pairs_hl.csv')+csvrows(OUT/'pairs_beam.csv')
    rows=joint_table(data)
    print('paired outcome rows',len(rows))
    audit(data,equalities(data))
if __name__=='__main__':run()
