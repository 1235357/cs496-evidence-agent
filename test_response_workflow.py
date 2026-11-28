import unittest,json
from response_workflow import evaluate_attempts
class Workflow(unittest.TestCase):
    def setUp(self):
        self.good={'draft':json.dumps({'answer':'Unknown.','unknown':'Exact runtime','sources':['https://example.org/guide'],'action':'CLARIFY'}),'finish_reason':'EOS'}
        self.bad={'draft':'answer: unknown','finish_reason':'EOS'}
        self.source={'url':'https://example.org/guide','role':'runtime','statement':'One','conflict_group':'runtime','value':'13'}
        self.payload={'question':'Question','sources':[self.source],'attempts':[self.bad]}
    def test_retry_bound(self):
        self.assertEqual(evaluate_attempts(self.payload)['status'],'ONE_REPAIR_ATTEMPT_AVAILABLE')
        self.payload['attempts']=[self.bad,self.bad]
        self.assertEqual(evaluate_attempts(self.payload)['status'],'ESCALATE')
        self.payload['attempts']=[self.bad]*3
        with self.assertRaises(ValueError): evaluate_attempts(self.payload)
    def test_good_after_bad(self):
        self.payload['attempts']=[self.bad,self.good]
        result=evaluate_attempts(self.payload)
        self.assertEqual(result['status'],'REVIEW_CANDIDATE')
        self.assertFalse(result['answer_approved'])
        self.assertFalse(result['model_executed'])
    def test_conflict_stops(self):
        self.payload['sources']+=[dict(self.source,url='https://example.org/faq',value='14')]
        self.payload['attempts']=[self.bad,self.good]
        result=evaluate_attempts(self.payload)
        self.assertEqual(result['status'],'ESCALATE_SOURCE_CONFLICT')
        self.assertEqual(result['unused_attempts'],1)
    def test_stop_after_good(self):
        self.payload['attempts']=[self.good,self.bad]
        self.assertEqual(evaluate_attempts(self.payload)['unused_attempts'],1)

    def test_missing_citation_requires_retrieval_not_repair(self):
        missing={'draft':json.dumps({'answer':'Claim','unknown':'None','sources':[],'action':'ANSWER'}),'finish_reason':'EOS'}
        self.payload['attempts']=[missing,self.good]
        result=evaluate_attempts(self.payload)
        self.assertEqual(result['status'],'RETRIEVE_MORE')
        self.assertEqual(result['unused_attempts'],1)
