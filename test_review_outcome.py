import json, unittest, hashlib
import test_evidence_review_workflow as fixtures
from review_outcome import run, digest
from evidence_review_workflow import review_candidate
from claim_review import review_claims
from run_agent import canonical

class ReviewOutcome(unittest.TestCase):
    def setUp(self):
        fixture=fixtures.EvidenceReview();fixture.setUp()
        self.a=fixture.result; self.m=[fixture.mapping]; self.at=[fixture.attempt]; draft=json.loads(self.at[0]['draft']); draft['action']='ANSWER'; self.at[0]['draft']=json.dumps(draft)
        s=self.a['sections'][0]
        self.annotation=dict(url=s['url'],anchor=s['anchor'],text_sha256=s['text_sha256'],claim='Candidate',excerpt='Details',reason='Not enough',verdict='INSUFFICIENT')
    def test_fresh_combined_rejects_unsupported(self):
        r=run(self.a,self.m,self.at,[self.annotation])
        self.assertEqual(r['status'],'RETRIEVE_OR_CLARIFY')
        self.assertFalse(r['answer_approved'])
    def test_coverage_never_approval(self):
        self.annotation['verdict']='SUPPORTED'
        r=run(self.a,self.m,self.at,[self.annotation],True)
        self.assertEqual(r['status'],'CALLER_SUPPORT_ASSERTED_REVIEW_REQUIRED')
        self.assertFalse(r['publication_approved'])
    def test_no_annotations(self):
        self.assertEqual(run(self.a,self.m,self.at,[])['status'],'SEMANTIC_REVIEW_INCOMPLETE')
    def test_different_questions_distinct_receipts(self):
        from copy import deepcopy
        other=deepcopy(self.a); other['question']='Other question'; other.pop('trace_sha256');other['trace_sha256']=digest(other)
        one=run(self.a,self.m,self.at,[self.annotation]); two=run(other,self.m,self.at,[self.annotation])
        self.assertNotEqual(one['archive_trace_sha256'],two['archive_trace_sha256'])
        self.assertNotEqual(one['structural_trace_sha256'],two['structural_trace_sha256'])
        self.assertNotEqual(one['trace_sha256'],two['trace_sha256'])
    def test_non_candidate_is_bound(self):
        x=dict(self.at[0],finish_reason='LIMIT')
        r=run(self.a,self.m,[x],[])
        self.assertEqual(r['status'],'ONE_REPAIR_ATTEMPT_AVAILABLE')
        self.assertTrue(r['input_sha256']); self.assertTrue(r['trace_sha256'])
        self.assertNotEqual(r['trace_sha256'],run(self.a,self.m,[dict(x,draft='other')],[])['trace_sha256'])
        with self.assertRaises(ValueError):run(self.a,self.m,[x],[self.annotation])
    def test_unbound_source(self):
        self.annotation['anchor']='other'
        with self.assertRaises(ValueError):run(self.a,self.m,self.at,[self.annotation])
    def test_archive_tampered(self):
        self.a['question']='Different'
        with self.assertRaises(ValueError):run(self.a,self.m,self.at,[self.annotation])

    def test_clarify_preserved(self):
        x=json.loads(self.at[0]['draft']);x['action']='CLARIFY';self.at[0]['draft']=json.dumps(x)
        self.annotation['verdict']='SUPPORTED'
        out=run(self.a,self.m,self.at,[self.annotation],True)
        self.assertEqual(out['status'],'CLARIFY')
        self.assertFalse(out['answer_approved'])
