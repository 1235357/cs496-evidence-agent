import unittest
from copy import deepcopy
from retrieval_cli import candidates
from typed_judgment import compose
import test_typed_integration

class TypedComposerTest(unittest.TestCase):
    def setUp(self):
        f=test_typed_integration.TypedIntegration()
        self.fixture,self.manual=f.setup_case('15.0.90')
        self.addCleanup(f.doCleanups)
        self.spec={'rules':[{'source':'original:1','state_key':'framework','kind':'VERSION_AT_LEAST','expected':'15.0.90'}],
                   'state':{'framework':'15.0.90'}}
        c=candidates(self.fixture.s,self.fixture.r)['selection_template']
        self.options={'trace':c['trace_sha256'],'scope_trace':c['scope_review_sha256'],
            'selectors':['original:1'],'rule_spec':self.spec,
            'assert_relevance':True,'assert_prerequisites':True}
    def call(self,**kw):
        return compose(self.fixture.s,self.fixture.r,**(self.options|kw))
    def test_exact_manual(self):
        judgment,h=self.call()
        self.assertEqual(judgment,self.manual)
        self.assertEqual(h['status'],'DRAFT_REVIEW_REQUIRED')
        self.assertFalse(h['answer_approved'])
    def test_blocked(self):
        self.spec['state']['framework']='15.0.9'
        self.assertEqual(self.call()[1]['status'],'DOCUMENTED_PRECONDITION_NOT_MET')
    def test_unknown(self):
        self.spec['state']={}
        self.assertEqual(self.call()[1]['status'],'CLARIFY_PRECONDITION_STATE')
    def test_missing_assertions(self):
        for key in ('assert_relevance','assert_prerequisites'):
            with self.subTest(key=key),self.assertRaises(ValueError):self.call(**{key:False})
    def test_stale_traces(self):
        for key in ('trace','scope_trace'):
            with self.subTest(key=key),self.assertRaises(ValueError):self.call(**{key:'f'*64})
    def test_unselected_source(self):
        self.spec['rules'][0]['source']='original:2'
        with self.assertRaises(ValueError):self.call()
    def test_duplicate(self):
        self.spec['rules'].append(deepcopy(self.spec['rules'][0]))
        with self.assertRaises(ValueError):self.call()
    def test_unknown_state(self):
        self.spec['state']['unrelated']=True
        with self.assertRaises(ValueError):self.call()
    def test_reserved_state_mismatch(self):
        self.spec['rules'][0]['state_key']='installed_release'
        self.spec['state']={'installed_release':'15.0.90'}
        with self.assertRaises(ValueError):self.call()
    def test_injected_identity(self):
        self.spec['rules'][0]['url']='https://example.com'
        with self.assertRaises(ValueError):self.call()
    def test_invalid_type(self):
        self.spec['rules'][0]['expected']=True
        with self.assertRaises(ValueError):self.call()
if __name__=='__main__':unittest.main()
