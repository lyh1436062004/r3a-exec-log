"""Local A/B/C comparison. The controller takes only numeric record scores."""
import sys,csv,json,hashlib,itertools
from pathlib import Path
from collections import Counter
import numpy as np
from functools import lru_cache
P=Path(__file__).resolve().parent
KEYS=['H_all','L_all','H_counter','L_no_positive','B_no_positive']
def write(path,d):
    (P/path).write_text(json.dumps(d,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
def table(path,rows):
    with (P/path).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def load(f):
    return json.loads((P/f).read_text(encoding='utf8'))
def sha(f):
    return hashlib.sha256((P/f).read_bytes()).hexdigest()
def rows(which):
    with (P/'local/signals.jsonl').open() as fp:
        xx=[json.loads(r) for r in fp]
    assert len(xx)==len({x['case'] for x in xx})==4333
    assert not {x['cluster'] for x in xx if x['split']=='dev'}&{x['cluster'] for x in xx if x['split']=='check'}
    xx=[x for x in xx if x['split']==which]
    ids={x['case'] for x in xx}
    with (P/'local/score_only.jsonl').open() as fp:
        yy={r['case']:r for line in fp if (r:=json.loads(line))['case'] in ids}
    assert set(yy)==ids
    return xx,[yy[x['case']] for x in xx]

@lru_cache(maxsize=200000)
def decide(p,n,s,arm,t,k,d):
    # X = cannot use, P = positive candidate, R = counterevidence
    r=p+n+s
    if arm=='A':
        if r<.5-1e-10 or (p+n)/r<.5-1e-10:return 'X'
        return 'R' if n>p+1e-10 else 'P'
    if arm=='B':
        if max(p,n)<t-1e-10:return 'X'
        return 'R' if n>p+1e-10 else 'P'
    assert arm=='C'
    l=(1-t)/t
    x=max(0.,1-p-n)
    risks=[(1+k*l+d)*n+x,(1+l)*p+x,l*p+k*l*n]
    if abs(risks[0]-risks[1])<=1e-10 and abs(p-n)>1e-10 and risks[1]<=risks[2]+1e-10:return 'R'
    return 'PRX'[next(i for i,v in enumerate(risks) if v<=min(risks)+1e-10)]
def policy(signals,params,alpha):
    return ''.join(decide(round(p+(alpha*inc if ent=='MATCH' else 0),10),round(n,10),round(s,10),*params) for p,n,s,inc,ent,cond in signals)
def scores(ds,y,code):
    g=y['groups']
    ids={i for h in g for i in h}
    passed=int(all(code[i]!='X' for i in ids))
    no=int('P' not in code)
    return [passed if ids and ds=='H' else -1,passed if ids and ds=='L' else -1,
            int(passed and any(code[i]=='R' for i in ids)) if ids and y['neg'] else -1,
            no if y['abst'] and ds=='L' else -1,no if y['abst'] and ds=='B' else -1]
def run(xx,yy,pa,alpha):
    aa=[policy(i['signals'],pa,alpha) for i in xx]
    zz=np.array([scores(i['ds'],y,c) for i,y,c in zip(xx,yy,aa)],int)
    return aa,zz
def totals(z):
    return (z==1).sum(axis=0)/(z>=0).sum(axis=0)
def grid():
    yield ['A',.5,1,0]
    for j in range(2,19):
        yield ['B',j/20,1,0]
        for k,d in itertools.product([.5,1,2,4],[0,1,2]):
            if k!=1 or d:yield ['C',j/20,k,d]
def tune():
    xx,yy=rows('dev')
    assert Counter(x['ds'] for x in xx)=={'H':474,'L':128,'B':360}
    out=[];lock={}
    for alpha in [0,.5]:
        candidates=[]
        for par in grid():
            aa,z=run(xx,yy,par,alpha)
            vals=totals(z)
            out.append(dict(alpha=alpha,arm=par[0],t=par[1],k=par[2],d=par[3],**dict(zip(KEYS,vals)),objective=vals.mean(),evidence_only=vals[:3].mean()))
            candidates.append((par,vals))
        for tag,n in [('main',5),('evidence',3)]:
            key=f'{alpha}_{tag}';lock[key]={}
            for arm in 'ABC':
                def rank(choice):
                    (a,t,k,d),v=choice
                    return (round(v[:n].mean(),12), -abs(np.log2(k))-d,-abs(t-.5))
                par,v=max([q for q in candidates if q[0][0]==arm],key=rank)
                lock[key][arm]=par
    table('dev_grid.csv',out)
    doc=dict(config=lock,hashes={f:sha(f) for f in ['abc_gate.py','protocol.md','local/signals.jsonl','local/score_only.jsonl','dev_grid.csv']})
    if (P/'locked.json').exists():assert doc==load('locked.json')
    else:write('locked.json',doc)
    print(lock)

def boot(xx,zz):
    rng=np.random.default_rng(4624)
    num=np.zeros((10000,3,5))
    den=np.zeros((10000,1,5))
    for ds in 'HLB':
        groups=sorted(set(i['cluster'] for i in xx if i['ds']==ds))
        bygroup=np.zeros((len(groups),3,5))
        valid=np.zeros((len(groups),1,5))
        for i,x in enumerate(xx):
            if x['ds']!=ds:continue
            ix=groups.index(x['cluster'])
            bygroup[ix]+=zz[i]==1
            valid[ix]+=zz[i,:1]>=0
        assert (valid.sum(axis=0)>0).any()
        for start in range(0,len(num),500):
            weights=rng.multinomial(len(groups),np.full(len(groups),1/len(groups)),size=500)
            num[start:start+500]+=(weights@bygroup.reshape(len(groups),-1)).reshape(500,3,5)
            den[start:start+500]+=(weights@valid[:,0])[:,None,:]
    return np.divide(num,den,out=np.full_like(num,np.nan),where=den>0)
def evaluate():
    lock=load('locked.json')
    for f,h in lock['hashes'].items():assert sha(f)==h
    xx,yy=rows('check')
    assert Counter(x['ds'] for x in xx)=={'H':1559,'L':372,'B':1440}
    results={};pair=[];stat=[];changes=[]
    for tag,plans in lock['config'].items():
        alpha=float(tag.split('_')[0])
        actions=[];zs=[]
        for a in 'ABC':
            aa,z=run(xx,yy,plans[a],alpha)
            actions.append(aa);zs.append(z)
            for ds in 'HLB':
                pick=[i for i,x in enumerate(xx) if x['ds']==ds]
                subset=[aa[i] for i in pick]
                stat.append(dict(plan=tag,pool=ds,arm=a,questions=len(subset),memories=sum(map(len,subset)),positive=sum(c.count('P') for c in subset),counter=sum(c.count('R') for c in subset),empty=sum(set(c)=={'X'} for c in subset),all_blocked_on_answerable=sum(bool(yy[i]['groups']) and set(aa[i])=={'X'} for i in pick)))
                for b in 'ABC'[:'ABC'.index(a)]:
                    base=actions['ABC'.index(b)]
                    changes.append(dict(plan=tag,pool=ds,comparison=a+'-'+b,n=len(pick),diff=sum(aa[i]!=base[i] for i in pick),diff_ids=sum(aa[i].replace('R','P')!=base[i].replace('R','P') for i in pick),both_empty=sum(set(aa[i]+base[i])=={'X'} for i in pick)))
        zz=np.stack(zs,axis=1)
        nmetric=5 if tag.endswith('main') else 3
        sample=boot(xx,zz)[:,:,:nmetric]
        val=np.array([totals(z)[:nmetric] for z in zs])
        info={'den':dict(zip(KEYS,(zs[0]>=0).sum(0).tolist())),'arms':{},'comparison':{}}
        for j,a in enumerate('ABC'):
            info['arms'][a]=dict(hits=dict(zip(KEYS,(zs[j]==1).sum(0).tolist())),objective=float(val[j].mean()))
        for a,b in [(1,0),(2,1),(2,0)]:
            delta=sample[:,a]-sample[:,b]
            results_ab={}
            for j,s in enumerate(KEYS[:nmetric]+['macro']):
                draws=delta.mean(1) if s=='macro' else delta[:,j]
                r=val[a]-val[b]
                stats=dict(delta=float(r.mean() if s=='macro' else r[j]),CI=np.nanpercentile(draws,[2.5,97.5]).tolist())
                if s!='macro':
                    stats.update(gain=int((zz[:,a,j]>zz[:,b,j]).sum()),loss=int((zz[:,a,j]<zz[:,b,j]).sum()))
                results_ab[s]=stats
            info['comparison']['ABC'[a]+'-'+'ABC'[b]]=results_ab
        selected='A'
        for a in 'BC':
            z=info['comparison'][a+'-'+selected]
            if z['macro']['CI'][0]>0 and min(z['H_all']['delta'],z['L_all']['delta'])>=-.01000001:selected=a
        info['selected']=selected
        results[tag]=info
        if tag=='0_main':
            for j,x in enumerate(xx):
                t={k:x[k] for k in ['case','ds','cluster']}
                for m,a in enumerate('ABC'):
                    t[a]=actions[m][j]
                    t.update({a+'_'+k:('' if v<0 else int(v)) for k,v in zip(KEYS,zz[j,m])})
                pair.append(t)
        print(tag,selected,info['den'],[x['hits'] for x in info['arms'].values()])
        print({k:[round(t*100,3) for t in [s['macro']['delta']]+s['macro']['CI']] for k,s in info['comparison'].items()})
    table('actions_check.csv',pair);table('deployment.csv',stat);table('differences.csv',changes)
    write('summary.json',results)
if __name__=='__main__':
    if sys.argv[1]=='dev':tune()
    elif sys.argv[1]=='check':evaluate()
    else:raise ValueError('dev / check')
