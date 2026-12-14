"""Compute paired C/H/O results and cluster-resampled intervals, using every original question."""
from engine import *
import numpy as np
import gzip
from collections import defaultdict
from pools import base
from compare import PAPERS

NAMES={'direct':'直答','old':'旧 A2','prior':'上轮 A2','no_admission':'上轮关闭准入','reader':'本轮关闭准入',
       'ledger':'首次锁定','scoped':'分组复核','audited':'严格复核','safe_release':'保守版','release':'A2',
       'ps':'PS + CH','ma':'MemAdapter','calm':'CALM-ZS','mg':'MemGov','comma':'CoMMA','rpa':'RPA',
       'historical':'百炼旧直答','oldmatrix':'百炼固定矩阵'}
DATASET={'H':'HaluMem-Medium','L':'LongMemEval-S','B':'BEAM'}
TGT={'H':.40,'L':.40,'B':.20}
def frac(a,b):return None if not b else float(a/b)
def mitigation(b,c):return None if b==0 else (b-c)/b
def threshold(ds,h):return 3*h//5 if ds!='B' else (4*h-1)//5

def pair(rows,arm,ref='direct'):
    n=len(rows)
    tab=Counter(r[ref]+r[arm] for r in rows)
    check(n and all(len(k)==2 and set(k)<=set('CHO') for k in tab),'unscored pair')
    c,h,o=(sum(tab[s+z] for s in 'CHO') for z in 'CHO')
    bc,bh,bo=(sum(tab[s+z] for z in 'CHO') for s in 'CHO')
    return dict(n=n,C=c,H=h,O=o,acc=c/n,hr=h/n,orate=o/n,ref=ref,refC=bc,refH=bh,refO=bo,
                change_acc=(c-bc)/n,drop_pp=(bh-h)/n,rr=mitigation(bh,h),
                conditional_hr=frac(h,c+h),corrected=tab['HC'],to_omission=tab['HO'],
                new_h=tab['CH']+tab['OH'],net_h=bh-h,retained_correct=frac(tab['CC'],bc),
                matrix={i+j:tab[i+j] for i in 'CHO' for j in 'CHO'})

def cluster_ci(rows,arms,ref='direct',reps=20000,seed=4624):
    # The same cluster multiplicities are applied to both answers and to all methods.
    strata=defaultdict(lambda:defaultdict(list))
    for row in rows:strata[row['stratum']][row['cluster']].append(row)
    keys=[ref]+arms
    arrays=[]
    for level in sorted(strata):
        groups=strata[level]
        data=[[len(groups[group])]+[sum(x[name]==lab for x in groups[group]) for name in keys for lab in 'CH']
              for group in sorted(groups)]
        arrays.append(np.array(data,dtype=np.float64))
    rng=np.random.default_rng(seed)
    cluster_n=sum(len(x) for x in arrays)
    chunks=[]
    for start in range(0,reps,500):
        batch=min(500,reps-start)
        sims=0
        for array in arrays:
            k=len(array)
            draws=rng.multinomial(k,np.full(k,1/k),size=batch)
            sims=sims+draws@array
        chunks.append(sims)
    sim=np.vstack(chunks)
    size,bc,bh=sim[:,0],sim[:,1],sim[:,2]
    def ci(z):
        z=z[np.isfinite(z)]
        return list(map(float,np.quantile(z,[.025,.975]))) if z.size else [None,None]
    result={}
    for i,a in enumerate(arms,1):
        c,h=sim[:,1+2*i],sim[:,2+2*i]
        rr=np.divide(bh-h,bh,out=np.full(bh.shape,np.nan),where=bh!=0)
        result[a]=dict(relative=ci(rr),drop=ci((bh-h)/size),delta_correct=ci((c-bc)/size),
                       groups=cluster_n,usable=int(np.isfinite(rr).sum()))
    return result

def read_beam():
    from beam import beam_data
    data=beam_data()
    r=get_records('beam')
    rows=[]
    for x in data:
        cid=x['case_id']
        probe=x['probe']
        p=dict(pool='B',case=digest('public/v2/'+cid)[:20],cluster=digest('group/'+probe['group'])[:16],
               stratum=probe['stratum'],split=x['split'],kind=probe['ability'],complete='',unanswerable='',
               historical=x['old'],oldmatrix=x['matrix'])
        for arm,tag in [('direct','direct'),('contract','release')]:
            item=r[cid,arm]
            z=item['grade']
            p[tag]=z['label']
            for k in ('required_event_coverage','kendall_tau_b','nugget_mean'):p[tag+'_'+k]=z.get(k,'')
            if tag=='release':
                p['route']=item['decision']['route']
                p['weak']=int(item['decision']['weak'])
        rows.append(p)
    return rows

def read_hl():
    b=base()
    other=get_records('compare')
    latest=get_records('long')
    data={'H':[],'L':[]}
    for cid,x in b.items():
        d=x['pool']
        record=dict(pool=d,case=digest('public/v2/'+cid)[:20],cluster=x['cluster'],stratum='all',
                    split=x['split'],kind=x['kind'],complete=x['complete'],unanswerable=x['unanswerable'],
                    route=x['route'],direct=x['direct'],old=x['old'],prior=x['calibrated'],no_admission=x['no_admission'])
        for tag in ('reader','ledger','scoped','audited','safe_release','release'):
            record[tag]=latest[cid,tag]['grade']['label'] if d=='L' else (x['calibrated'] if tag=='release' else '')
        for arm in PAPERS:record[arm]=other[cid,arm]['grade']['label']
        record.update(veto=int(bool(latest[cid,'release']['decision'].get('veto'))) if d=='L' else int(x['veto']),
                      qualified=int(bool(latest[cid,'release']['decision'].get('qualified'))) if d=='L' else '')
        data[d].append(record)
    return data

def arms(ds):
    if ds=='B':return ['direct','release']
    return ['direct','old','no_admission']+(['prior','reader','ledger','scoped','audited','safe_release'] if ds=='L' else [])+PAPERS+['release']

def subgroups(rows,d):
    out={'all':rows,'dev':[x for x in rows if x['split']=='dev'],'check':[x for x in rows if x['split']=='check']}
    if d!='B':
        out['complete']=[x for x in rows if x['complete']=='1']
        out['other']=[x for x in rows if x['complete']=='0']
    if d=='L':
        out['answerable']=[x for x in rows if x['unanswerable']=='0']
        out['complete_answerable']=[x for x in rows if x['unanswerable']=='0' and x['complete']=='1']
        out['unanswerable']=[x for x in rows if x['unanswerable']=='1']
    for k in ['kind','route']+(['stratum'] if d=='B' else []):
        for v in sorted({x[k] for x in rows}):out[k+':'+v]=[x for x in rows if x[k]==v]
    return out

def compact(p):
    return {**{k:v for k,v in p.items() if k not in ('matrix','ci')},
            'rr_low':p.get('ci',{}).get('relative',['',''])[0],'rr_high':p.get('ci',{}).get('relative',['',''])[1],
            **p['matrix']}

def summarize(d,rows,reps=20000):
    groups=subgroups(rows,d)
    cols=arms(d)
    out={}
    export=[]
    contrasts=[]
    for name,part in groups.items():
        intervals=cluster_ci(part,cols[1:],reps=reps) if name in ('all','check','complete','complete_answerable') else {}
        results={}
        for a in cols:
            p=pair(part,a)
            if a in intervals:p['ci']=intervals[a]
            results[a]=p
            export.append(dict(pool=d,subset=name,arm=a,**compact(p)))
        out[name]=results
        if name in ('all','check','complete','complete_answerable'):
            for ref in ([] if d=='B' else ['no_admission','old']+PAPERS+(['reader','prior'] if d=='L' else [])):
                compare=pair(part,'release',ref)
                contrasts.append(dict(pool=d,subset=name,arm='release',**compact(compare)))
    return out,export,contrasts

def main():
    data=read_hl()
    data['B']=read_beam()
    check(len({x['case'] for items in data.values() for x in items})==4333,'pair collision')
    table(OUT/'pairs_hl.csv',data['H']+data['L'])
    table(OUT/'pairs_beam.csv',data['B'])
    full={}
    lines=[]
    secondary=[]
    comparisons={}
    for d,rows in data.items():
        check(not ({x['cluster'] for x in rows if x['split']=='dev'}&{x['cluster'] for x in rows if x['split']=='check'}),'group overlap')
        results,exports,extras=summarize(d,rows)
        full[d]=results
        lines+=exports
        secondary+=extras
        vals=results['all']['release']
        checks=results['check']['release']
        print(d,len(rows),vals['C'],vals['H'],vals['O'],vals['rr'],vals['ci']['relative'],checks['rr'])
        comparisons[d]=dict(limit=threshold(d,vals['refH']),observed=vals['H'],hit=vals['H']<=threshold(d,vals['refH']))
        if d in 'HL':
            for subset,part in subgroups(rows,d).items():
                if subset not in ('all','check','complete'):continue
                for ref in (['reader','no_admission'] if d=='L' else ['no_admission']):
                    extra=pair(part,'release',ref)
                    extra['ci']=cluster_ci(part,['release'],ref)['release']
                    comparisons[d][subset+'_'+ref]=extra
    br=data['B']
    reference=pair(br,'oldmatrix','historical')
    bmetrics={}
    for a in ('direct','release'):
        bmetrics[a]={}
        for key in ('required_event_coverage','kendall_tau_b','nugget_mean'):
            vec=[r[a+'_'+key] for r in br if r[a+'_'+key]!='']
            bmetrics[a][key]=dict(n=len(vec),mean=sum(vec)/len(vec))
    result=dict(data=full,diagnostic=comparisons,historical_beam=reference,beam_rubrics=bmetrics,
                inference='no labels',bootstrap={'seed':4624,'replicates':20000,'unit':'user, question family or stratified conversation'})
    table(OUT/'rates.csv',lines)
    table(OUT/'a2_against_others.csv',secondary)
    write(OUT/'core.json',result)
    check(all(p['hit'] for p in comparisons.values()),'A target failed')
if __name__=='__main__':main()
