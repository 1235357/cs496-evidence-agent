import unittest
from run_agent import run
from evidence_intake import digest
class WorkflowTests(unittest.TestCase):
    def make(self):
        text='Synthetic scoped minimum platform observation.'
        return {'question':'Does this minimum permit my platform?','product':'fixture','version':'1.0','operation':'test','platform_major':13,'task_type':'minimum_platform',
                'excerpts':[dict(product='fixture',version='1.0',operation='test',url='https://techdocs.zebra.com/fixture/1-0/about/',excerpt=text,excerpt_sha256=digest(text),review='CALLER_REVIEW_ASSERTED')],
                'minimum_observations':[dict(excerpt_index=0,minimum_major=14,mapping_status='CALLER_ASSERTED')]}
    def test_candidate(self):
        p=self.make();r=run(p)
        self.assertEqual(r['status'],'REVIEW_CANDIDATE')
        self.assertEqual(r['prerequisite_decision']['reason'],'CALLER_ASSERTED_MINIMUM_NOT_MET')
        self.assertEqual(r,run(p))
        self.assertFalse(r['answer_approved'])
        self.assertFalse(r['answer_generated'])
    def test_missing(self):
        p=self.make();p['excerpts']=[];p['minimum_observations']=[]
        self.assertEqual(run(p)['status'],'RETRIEVE_MORE')
        p['version']=None
        self.assertEqual(run(p)['status'],'CLARIFY')
    def test_unbound(self):
        p=self.make();p['minimum_observations'][0]['excerpt_index']=-1
        with self.assertRaises(ValueError):run(p)
    def test_wrong_scope(self):
        p=self.make();p['version']='2.0'
        self.assertEqual(run(p)['status'],'RETRIEVE_MORE')
    def test_digest_changes(self):
        p=self.make();a=run(p);p['question']+=' Another phrase.'
        self.assertNotEqual(a['input_sha256'],run(p)['input_sha256'])

    def test_general(self):
        p=self.make();p['task_type']='general';p['minimum_observations']=[]
        self.assertEqual(run(p)['status'],'CANDIDATE_REVIEW_REQUIRED')
    def test_partial_minimum(self):
        p=self.make();p['minimum_observations']=[]
        self.assertEqual(run(p)['status'],'RETRIEVE_MORE')

    def test_release_workflow(self):
        p=self.make();p.update(task_type='release_introduction',minimum_observations=[],installed_build='1.0.2',
                                release_observations=[dict(excerpt_index=0,first_build='1.0.10',mapping_status='CALLER_ASSERTED',platform_major=13)])
        r=run(p)
        self.assertEqual(r['status'],'CANDIDATE_BEFORE_ASSERTED_INTRODUCTION')
        self.assertFalse(r['answer_approved'])
        self.assertEqual(r['prerequisite_decision']['bindings'][0]['first_build'],'1.0.10')
        p['installed_build']='1.0'
        self.assertEqual(run(p)['status'],'CLARIFY_INSTALLED_BUILD')
        p['release_observations'][0]['excerpt_index']=-1
        with self.assertRaises(ValueError):run(p)
