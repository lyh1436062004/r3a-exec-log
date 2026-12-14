"""Run a paired comparison on identical Flash, question, authorized view and grader."""
from engine import *
from pools import rows_of
import argparse

PAPERS=['ma','ps','calm','mg','comma','rpa']

def score(row,answer,api):return {'label':grade(api,row,answer)}

def infer(view,arm,api):
    if arm=='ma':
        from memadapter import memadapter
        return memadapter(view,api,common.GEN_MAX_TOKENS)
    if arm=='rpa':
        from assembly import assembly
        return assembly(view,api,common.GEN_MAX_TOKENS)
    if arm in ['ps','calm','mg','comma','plain']:
        from methods import mechanism
        return mechanism(view,arm,api,common.GEN_MAX_TOKENS)
    raise ValueError('Unknown variant')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--arms',nargs='+',default=PAPERS)
    p.add_argument('--ds',nargs='+',default=['H','L'])
    p.add_argument('--workers',type=int,default=16)
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    rows=[]
    for ds in a.ds:
        data=rows_of(ds)
        rows.extend(data[:a.limit or None])
    with Engine('compare',a.verify) as engine:
        evaluate(engine,rows,a.arms,infer,score,workers=a.workers,verify=a.verify,every=30)
        for arm in a.arms:
            for ds in a.ds:
                print(arm,ds,Counter(engine.get(r['case_id'],arm)['grade']['label'] for r in rows if (r['system_kind']=='longmemeval')==(ds=='L')))

if __name__=='__main__':main()
