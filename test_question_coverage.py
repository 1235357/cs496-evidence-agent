import json,unittest
from question_coverage import review_question, review_api_result
class Coverage(unittest.TestCase):
    def setUp(self):
        self.q='What sets width? How can I read the status?'
        self.d=json.dumps({'answer':'Width is a documented setting.','unknown':'Installed version is unknown.','action':'ANSWER'})
        self.p=[{'question_excerpt':'What sets width?','status':'ADDRESSED','draft_excerpt':'Width is a documented setting.','reason':'Directly addressed.'},{'question_excerpt':'How can I read the status?','status':'OMITTED','draft_excerpt':'','reason':'Not answered.'}]
    def run_review(self, asserted=False):return review_question(question=self.q,draft=self.d,parts=self.p,coverage_asserted=asserted)
    def test_omission_blocks(self):
        self.assertEqual(self.run_review(True)['status'],'INCOMPLETE_QUESTION_COVERAGE')
    def test_assertion_never_verified(self):
        self.p.pop();r=self.run_review(True);self.assertFalse(r['coverage_verified']);self.assertFalse(r['answer_approved'])
    def test_unasserted(self):
        self.p.pop();self.assertEqual(self.run_review()['status'],'QUESTION_DECOMPOSITION_REVIEW_REQUIRED')
    def test_unbound_question(self):
        self.p[0]['question_excerpt']='invented'
        with self.assertRaises(ValueError):self.run_review()
    def test_unbound_answer(self):
        self.p[0]['draft_excerpt']='invented'
        with self.assertRaises(ValueError):self.run_review()
    def test_duplicate(self):
        self.p.append(self.p[0])
        with self.assertRaises(ValueError):self.run_review()
    def test_action_conflict(self):
        self.p[1].update(status='CLARIFICATION',draft_excerpt='Installed version is unknown.')
        self.assertEqual(self.run_review(True)['status'],'ACTION_REVIEW_REQUIRED')
    def test_wrong_field(self):
        self.p[0]['status']='CLARIFICATION'
        with self.assertRaises(ValueError):self.run_review()
    def test_omitted_with_excerpt(self):
        self.p[1]['draft_excerpt']='Width'
        with self.assertRaises(ValueError):self.run_review()
class Receipt(unittest.TestCase):
    def test_actual_fixture_receipt_binding(self):
        from test_api_agent import API,P,Q,E,B
        from api_agent import run
        from unittest.mock import patch
        with patch('api_agent.http.client.HTTPConnection',return_value=API().fake()):r=run(P,Q,E,B)
        inp=dict(question=Q,evidence=E,bindings=B)
        p=[dict(question_excerpt=Q,status='ADDRESSED',draft_excerpt='Version 15.0 documents request and result examples.',reason='Fixture only.')]
        out=review_api_result(request=inp,result=r,parts=p,coverage_asserted=True)
        self.assertEqual(out['api_trace_sha256'],r['trace_sha256']);self.assertFalse(out['answer_approved'])
        with self.assertRaises(ValueError):review_api_result(request=dict(inp,question='changed'),result=r,parts=p)
        with self.assertRaises(ValueError):review_api_result(request=inp,result=dict(r,answer_approved=True),parts=p)
        with self.assertRaises(ValueError):review_api_result(request=inp,result=dict(r,trace_sha256='0'*64),parts=p)
if __name__=='__main__':unittest.main()
