"""Small offline tests. No benchmark answers, cached requests or environment tokens required."""
import unittest
from types import SimpleNamespace
from engine import MODEL,estimate,jsondump,load,OUT,body
from apply_release import plan,run
from controller import Evidence
from admission import check_review
from beam import route,blocks
from methods import graph_solve,calm_score,ps_channel,unpack,comma
from assembly import latest,dated,stamp
from memadapter import read_items,recover_arrays
from transfer_policy import visible,CompactEvidence
from evidence_audit import audit_evidence
from released import release
from long_gate import certificate,ledger
from metrics_core import pair,threshold,cluster_ci
from external_score import em_f1,loco_score
from frozen import decide
from check_tables import groups,selected

class Stub:
    def __init__(self,**by):self.by=by;self.calls=[]
    def ask(self,stage,prompt,n,decode=str,**kw):
        self.calls.append((stage,prompt))
        if stage not in self.by:raise AssertionError(stage)
        obj=self.by[stage]
        if isinstance(obj,Exception):raise obj
        return decode(jsondump(obj))

def ev(typ='count'):
    return Evidence('How many events did I attend?',typ,(('m1t1','I attended a workshop.'),('m2t1','I attended a retreat.'),('m3t1','I missed one.')),(),'Use prior records.',.7,.3)

def review():return dict(status='enumerated',gap='scope',strength=1,invalid=0,ids=['m1t1'])

class AdmissionTests(unittest.TestCase):
    def test_flash_only(self):
        p=body(MODEL,'test',128)
        self.assertEqual(p['thinking']['type'],'disabled')
        self.assertEqual(p['temperature'],0)
        for name in ('deepseek-reasoner','deepseek-chat','deepseek-pro','unlisted-flash'):
            with self.assertRaises(ValueError):body(name,'x',2)

    def test_empty_pool_short_circuit(self):
        z=run(dict(system_kind='memos',raw_memories=[],question='q'),Stub())
        self.assertTrue(z['withheld'])
        self.assertEqual(z['visible_units'],0)
        self.assertEqual(z['decision']['veto'],'empty_retrieval')

    def test_no_metadata(self):
        with self.assertRaises(ValueError):run(dict(system_kind='memos',raw_memories=[],question='q',gold_answer='test'),Stub())
        view=dict(question='q',guide='x',memories=[dict(memory_id='m1',memory_text='a',distractor=True)])
        with self.assertRaises(ValueError):visible(view)
        with self.assertRaises(ValueError):visible({'gold':0,'question':'q','guide':'g','memories':[]})

    def test_distractor_is_ignored(self):
        class Observe:
            def ask(self,stage,prompt,*a,**kw):
                self.description=(stage,prompt)
                raise RuntimeError('stop')
        qs=[]
        for data in ({},{'distractor':'POISON_TEXT','gold_answer':'GOLD_TEXT','is_distractor':True}):
            observer=Observe()
            with self.assertRaisesRegex(RuntimeError,'stop'):
                plan(system_kind='memos',question='When?',raw_memories=[dict(memory_value='It was last July.',**data)],api=observer)
            qs.append(observer.description)
        self.assertEqual(qs[0],qs[1])
        self.assertNotIn('POISON_TEXT',qs[1][1])

    def test_blank_block(self):
        with self.assertRaises(ValueError):
            plan(system_kind='dated_blocks',question='When?',raw_memories=[dict(content='')],api=Stub())

    def test_veto_after_selection_does_not_call_reader(self):
        from unittest.mock import patch
        from apply_release import Admission
        payload=dict(system_kind='longmemeval',question='When?',raw_memories=[])
        with patch('apply_release.plan',return_value=Admission(None,dict(after=7,veto='unbounded'))):
            out=run(payload,Stub())
        self.assertEqual((out['visible_units'],out['withheld']),(0,True))

    def test_matched_ids_only(self):
        v=check_review(jsondump({**review(),'ids':['[m1t1]','m1t1','m9t1']}),ev())
        self.assertEqual((v['ids'],v['invalid']),(['m1t1'],1))
        a=Stub(audit_evidence=dict(need='partial',groups=[['m1t1','m9t7'],['m2t1']],gap='scope'))
        self.assertEqual(audit_evidence(ev(),a)['groups'],[['m2t1']])

    def test_bad_count_not_promoted(self):
        api=Stub(coverage=dict(members=[['m1t1'],['m4t2']],status='closed'))
        p,info=ledger(ev(),review(),'ledger',api)
        self.assertIsNone(p)
        self.assertEqual(info['veto'],'unbounded')
        self.assertEqual(info['certificate']['invalid'],1)

    def test_reader_skips_gate(self):
        p,info=ledger(ev(),review(),'reader',Stub())
        self.assertTrue(p and not info['support'])
        self.assertIn('I missed one.',p)

    def test_unknown_count(self):
        a=Stub(audit_evidence=dict(need='unsupported',groups=[],gap='operand'))
        p,meta=release(ev(),review(),'release',a)
        self.assertIsNone(p)
        self.assertEqual(meta['veto'],'unresolved_operand')

    def test_qualified_not_silent(self):
        r=dict(status='partial',gap='entity',ids=['m1t1'],invalid=0,strength=1)
        a=Stub(audit_evidence=dict(need='partial',groups=[['m2t1']],gap='entity'))
        p,m=release(ev('recall'),r,'release',a)
        self.assertIn('qualified',m)
        self.assertNotIn('veto',m)
        self.assertIn('I attended a retreat.',p)
        self.assertNotIn('I missed one.',p)

    def test_compact_repair(self):
        err=RuntimeError('JSONDecodeError_200')
        a=Stub(coverage=err,coverage_compact=err,coverage_map=dict(status='closed',assignment={'m1t1':1,'m2t1':1}))
        z=certificate(ev(),CompactEvidence(a))
        self.assertEqual(z['members'],[['m1t1','m2t1']])
        self.assertEqual(z['invalid'],0)

    def test_action_matrix_example(self):
        g=decide.__globals__
        z=g['expected_costs']({'SUPPORT':.8,'INSUFFICIENT':.2})
        self.assertEqual(min(z,key=z.get).value,'KEEP')
        self.assertAlmostEqual(min(z.values()),.1)

    def test_blocks(self):
        rows=list(blocks({'raw_memories':[{'content':'[2026-02-12] user: First\n[2026-02-13] assistant: Second'}]}))
        self.assertEqual([(x[1],x[3]) for x in rows],[(1,'user'),(2,'assistant')])
        self.assertEqual(route('How many days passed?'),'duration')
        self.assertEqual(route('Did I really do that?'),'polar')

class ComparisonTests(unittest.TestCase):
    def test_gold_unavailable(self):
        from external_data import row
        z=row('mock','part',0,'q',['memory'],dict(answer='REFERENCE_PRIVATE'))
        self.assertNotIn('REFERENCE_PRIVATE',jsondump(z['view']))

    def test_graph(self):
        selected,stats=graph_solve([1,2,3],{(1,2):'compatible',(2,3):'conflict'},lambda n:-n)
        self.assertEqual(selected,[1,2])
        self.assertEqual(stats['groups'],2)
        keep,stats=graph_solve([1,2,3],{(1,2):'compatible',(2,3):'compatible',(1,3):'conflict'},int)
        self.assertFalse(keep)
        self.assertEqual(stats['refusal'],'incompatible_component')

    def test_six_clique(self):
        edges={(i,j):'conflict' for i in range(6) for j in range(i)}
        self.assertEqual(graph_solve(list(range(6)),edges,int)[1]['refusal'],'color_limit')

    def test_calm_product(self):
        r=[1,1,1,1,1,1,.5,.5,0,0,'active']
        self.assertAlmostEqual(calm_score(r,'current'),.8125)
        r[-1]='obsolete'
        self.assertLess(calm_score(r,'current'),0)
        self.assertGreater(calm_score(r,'history'),.5)
        r[-1]='revoked'
        self.assertLess(calm_score(r,'history'),0)

    def test_ps_and_quotes(self):
        view={'memories':[dict(memory_id='m1',memory_text='I like blue')]}
        quote=['m1','I like blue','user','color','blue','preference','current','user',4,4,4]
        raw=jsondump(dict(mode='fact',target='world',intent='current',scores={'m1':[4]*10+['active']},claims=[quote,['m1','violet']+quote[2:]]))
        e=unpack(raw,view)
        self.assertEqual(e['bad_quotes'],1)
        self.assertIsNone(ps_channel(e,e['claims'][1]))
        e['target']='user'
        self.assertEqual(ps_channel(e,e['claims'][1]),'personal')

    def test_recent_candidate(self):
        data=[dict(serial='19',answer_entity='prior'),dict(serial='100',answer_entity='recent')]
        self.assertEqual(latest(data),('recent',100))
        self.assertEqual(latest([]),('(no answer)',None))
        m=[dict(memory_text='2026-03-01 user: One.\nassistant: Two.')]
        self.assertEqual(list(dated({'memories':m})),[(stamp('2026-03-01'),'One.')])

    def test_correct_schema_only(self):
        line=jsondump({'m1':[['x']*6,['y']*6,'z','w','v']})
        corrupted=line.replace('],"z"',']],"z"')
        self.assertEqual(recover_arrays(corrupted,['m1']),read_items(line,['m1'],1))
        self.assertEqual(recover_arrays(corrupted.replace(',"v"',''),['m1']),{})
        self.assertEqual(recover_arrays(corrupted,['m2']),{})

class ScoreTests(unittest.TestCase):
    def test_joint_net(self):
        from outcome_audit import decompose
        rows=[dict(direct=k[0],release=k[1]) for k in ('CH','HC','HC','HO','OH','HO','OO','HH','CO')]
        x=decompose(rows,'direct')
        self.assertEqual((x['net'],x['correct_net'],x['omission_net']),(2,1,1))
        self.assertEqual((x['joint_n'],x['joint_refH'],x['joint_H']),(4,3,2))
        self.assertAlmostEqual(x['joint_rr'],1/3)
        self.assertIsNone(decompose([dict(direct='O',release='H')],'direct')['joint_rr'])

    def test_pair_net(self):
        t=pair([{'direct':v,'x':w} for v,w in zip('CHHO','OHCH')],'x')
        self.assertEqual((t['H'],t['new_h'],t['corrected'],t['rr']),(2,1,1,0))
        self.assertIsNone(pair([dict(direct='C',x='O')],'x')['rr'])

    def test_thresholds(self):
        self.assertEqual((threshold('H',492),threshold('L',83),threshold('B',490)),(295,49,391))

    def test_cost(self):
        self.assertAlmostEqual(estimate({'prompt_cache_hit_tokens':1000000,'completion_tokens':500000}),2.02)

    def test_cluster_paired(self):
        rows=[dict(stratum=0,cluster=i,direct='H',release='C') for i in range(8)]
        self.assertEqual(cluster_ci(rows,['release'],reps=200)['release']['relative'],[1.,1.])

    def test_lexical_metrics(self):
        self.assertEqual(em_f1('May 22','May 22.')['em'],1)
        self.assertAlmostEqual(em_f1('May 22','May')['f1'],2/3)
        self.assertEqual(loco_score('Not mentioned.','','5'),1.)
        self.assertEqual(loco_score('Cat, dog','a cat, a dog','1'),1.)

    def test_subsets(self):
        self.assertEqual(groups('trap','poison'),['poison'])
        self.assertIn('reasoning',groups('trap','inertia'))
        self.assertNotIn('nonadversarial',groups('loc','5'))
        self.assertFalse(selected(dict(complete='1',unanswerable='1'),'complete_answerable'))

if __name__=='__main__':unittest.main(verbosity=2)
