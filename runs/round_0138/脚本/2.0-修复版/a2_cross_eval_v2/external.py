"""Paired public transfers with direct controls, without reading any test label in inference."""
from engine import *
from external_data import get,SIZES
from external_score import score,messages
from transfer_policy import plain,transfer
from methods import mechanism
from memadapter import memadapter
from assembly import literal,assembly,parse_candidates
import argparse

EXT='external'
CANDIDATES={'msb':['ps','ma'],'pb':['ps','ma'],'trap':['ma'],'fc':['mg','comma','rpa'],'ku':['rpa'],
            'ruler':['mg'],'loc':['mg','calm'],'oracle5':['comma'],'oracle':['comma']}
def rpa_fc(view,api):
    pool='\n'.join(m['memory_text'] for m in view['memories'])
    prompt=literal('rpa__pipeline.py','CANDIDATE_PROMPT').replace('{hop_query}',view['question']).replace('{pool}',pool)
    z=parse_candidates(api.ask('rpa_fc_candidates',prompt,2800,as_json=True))
    best=max(z,key=lambda x:int(x['serial'])) if z else None
    value=best.get('answer_entity') if best else None
    return str(value or '(no answer)'),{'candidates':len(z),'chosen':int(best['serial']) if best else None}

def paper_control(view,api,cap):
    pool='\n'.join(m['memory_text']+'.' for m in view['memories'])
    query=literal('rpa__pipeline.py','QUERY_TEMPLATE_BM25').format(question=view['question'])
    sysmsg=literal('rpa__pipeline.py','SYSTEM_MESSAGE')
    msg='[Knowledge Pool]\n'+pool+'\n\n'+query
    return api.ask('answer',messages(sysmsg,msg),cap),{'pool':len(view['memories'])}

def infer(view,arm,api):
    # Output length is a property of the common user task. A2 decisions never see a dataset ID.
    cap=320 if view['guide'].startswith('Answer the current user request') else 128
    if arm=='direct':return plain(view,api,cap)
    if arm=='release':return transfer(view,api,cap)
    if arm=='paper_direct':return paper_control(view,api,cap)
    if arm=='ma':return memadapter(view,api,cap)
    if arm=='rpa':
        if 'serial' in view['memories'][0]:return rpa_fc(view,api)
        return assembly(view,api,cap)
    if arm in ('ps','mg','comma','calm'):return mechanism(view,arm,api,cap)
    raise ValueError(arm)

def select(name,sections=None,per=None):
    rows=get(name)
    if sections:rows=[r for r in rows if r['section'] in sections]
    if per:
        by=Counter()
        take=[]
        for r in sorted(rows,key=lambda z:digest('4624/public/'+z['case_id'])):
            if by[r['section']]<per:
                take.append(r)
                by[r['section']]+=1
        rows=take
    check(bool(rows),'No cases')
    return rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--ds',nargs='+',required=True,choices=list(SIZES))
    p.add_argument('--arms',nargs='+',default=['direct','release'])
    p.add_argument('--sections',nargs='+')
    p.add_argument('--workers',type=int,default=14)
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--per',type=int,default=0,help='Deterministic prefix per stratum for paired subsamples')
    p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    for name in a.ds:
        rows=select(name,a.sections,a.per)[:a.limit or None]
        print(name,len(rows),flush=True)
        with Engine(EXT,a.verify) as e:
            evaluate(e,rows,a.arms,infer,score,workers=a.workers,verify=a.verify,every=100)
            print('Complete',name,e.state(),flush=True)

if __name__=='__main__':main()
