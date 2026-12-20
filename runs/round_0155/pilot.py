"""Local-only diagnostic. No method names shown during response or reference review."""
import hashlib,json,csv,gzip,re,sys
from collections import Counter,defaultdict
from pathlib import Path
from abc_gate import P,write,load,table
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def ordered(x):return h('4624/'+x)
def changed():
    rows=list(csv.DictReader((P/'actions_check.csv').open(encoding='utf-8-sig')))
    subset=[r for r in rows if len({r[a] for a in 'ABC'})>1]
    out=[]
    for ds,n in zip('HLB',(28,2,10)):
        dsrows=[i for i in subset if i['ds']==ds]
        out+=sorted(dsrows,key=lambda i:ordered(i['case']))[:n]
    assert len(out)==40
    return out
def samples():
    ids={r['case'] for r in changed()}
    for ds,file in zip('HLB',['a2_mvp_v1/pools/memos_pool.jsonl','longmemeval_full_external_v1/pools/longmemeval_pool.jsonl','a2_cross_eval_flash_v2/local/beam.jsonl.gz']):
        p=Path('outputs')/file
        with (gzip.open(p,'rt',encoding='utf8') if ds=='B' else p.open(encoding='utf8')) as f:
            for x in map(json.loads,f):
                key=h('public/v2/'+x['case_id'])[:20]
                if key in ids:
                    yield key,x,ds
                    ids.remove(key)
                if ds=='H' and len(ids)<=12 or ds=='L' and len(ids)<=10 or not ids:break
    assert not ids
sw=set('do did does not they he she her his him it the and for was were is are how what have has can should from after before who with that this these when where which why those where been about there what are any all most could would into their also user had but your you him whom than been want has during across over out when been'.split())
def tok(s):
    return {t[:5] for t in re.findall(r'[a-z0-9]{3,}',s.lower()) if t not in sw}
def excerpts(q,mem,ds):
    terms=tok(q)
    chunks=[]
    for i,v in enumerate(mem):
        if ds=='H':s=v.get('memory_value') or v.get('preference') or v.get('memory_key','')
        else:s=v['content']
        s=re.sub(r'->->\s*[\d, ]+\s*','',s)
        pieces=re.split(r'(?<=[.!?])\s+|\n+',s)
        for n,part in enumerate(pieces):
            if len(part)<9:continue
            if ds!='H' and n>0 and len(part)<95:part=pieces[n-1][-90:]+' '+part
            if len(part)>310:
                parts=[part[k:k+260] for k in range(0,len(part),210)]
                part=max(parts,key=lambda t:len(tok(t)&terms))
            chunks.append((i,part.strip(),tok(part)))
    freq=Counter(t for _,_,tokens in chunks for t in tokens)
    import math
    scored=[(sum(1+math.log(len(chunks)/freq[t]) for t in sorted(xs&terms)),i,s) for i,s,xs in chunks]
    return sorted(scored,key=lambda r:-r[0])
def compact(candidates,code,ds):
    visible=[];seen=set();nums=Counter()
    for score,i,s in candidates:
        if code[i]=='X' or s in seen or nums[i]>=(1 if ds=='H' else 3):continue
        if score<=0 and len(visible)>2:break
        seen.add(s);nums[i]+=1
        visible.append(code[i]+':'+s)
        if len(visible)>=(6 if ds=='H' else 7):break
    return '\n'.join(visible)
def prepare():
    labels={r['case']:r for r in changed()}
    prompts={};mapping=[];refs={}
    for case,x,ds in samples():
        q=x['question'];ref=x['probe']['reference'] if ds=='B' else x['gold_answer']
        refs[case]=dict(q=q,ref=ref)
        r=labels[case];caps=excerpts(q,x['raw_memories'],ds)
        for arm in 'ABC':
            text=compact(caps,r[arm],ds)
            pid=h('blindQ|'+case+'|'+text)[:12]
            prompts[pid]=dict(q=q,text=text)
            mapping.append(dict(case=case,arm=arm,ds=ds,pid=pid))
    order=sorted(prompts,key=ordered)
    for r in mapping:r['i']=order.index(r['pid'])+1
    write('local/book.json',dict(mapping=mapping,refs=refs,prompts=[prompts[j] for j in order]))
    print(len(prompts),sum(len(info['text']) for info in prompts.values()))
def show(grade,lo,hi):
    doc=load('local/book.json')
    if not grade:
        for i,o in enumerate(doc['prompts'],1):
            if lo<=i<=hi: print(str(i)+'. '+o['q']+'\n'+(o['text'] or '[EMPTY]'))
        return
    ans=load('local/answers.json')
    assert len(ans)==len(doc['prompts'])
    tasks={}
    for e in doc['mapping']:
        a=ans[str(e['i'])]
        if a=='?':continue
        key=h('blindG|'+e['case']+'|'+a)[:8]
        tasks[key]=(e['case'],a)
    for i,k in enumerate(sorted(tasks),1):
        if lo<=i<=hi:
            case,a=tasks[k];r=doc['refs'][case]
            print(k,r['q'],'|',str(r['ref'])[:780],'|',a)
    print('unique nonempty outputs',len(tasks))
def report():
    doc=load('local/book.json');ans=load('local/answers.json');sc=load('local/grades.json')
    rows={};used=set()
    assert len(ans)==len(doc['prompts'])
    for e in doc['mapping']:
        c=e['case'];a=ans[str(e['i'])]
        if a=='?':grade='U'
        else:
            gid=h('blindG|'+c+'|'+a)[:8];used.add(gid);grade=sc[gid];assert grade in 'CHO'
        r=rows.setdefault(c,dict(case=c,ds=e['ds']))
        r[e['arm']]=grade;r[e['arm']+'_prompt']=e['i'];r[e['arm']+'_answer']=h(a)[:12]
    assert used==set(sc)
    table('pilot_anonymous.csv',list(rows.values()))
    for ds in ['H','L','B','HLB']:
        sub=[r for r in rows.values() if r['ds'] in ds]
        print(ds,len(sub),[(a,dict(Counter(r[a] for r in sub))) for a in 'ABC'])
        for a,b in ['AC','AB','BC']:
            print(a+b,'diff prompts',sum(r[a+'_prompt']!=r[b+'_prompt'] for r in sub),'diff answers',sum(r[a+'_answer']!=r[b+'_answer'] for r in sub),dict(Counter(r[a]+r[b] for r in sub if r[a]!=r[b])))
if __name__=='__main__':
    op=sys.argv[1]
    if op=='prepare':prepare()
    elif op=='report':report()
    else:show(op=='grade',int(sys.argv[2]),int(sys.argv[3]))
