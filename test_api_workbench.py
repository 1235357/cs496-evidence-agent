import unittest,tempfile,json
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
from api_agent import Provider,digest as api_digest
from api_workbench import plan,record,verify
import test_retrieval_review as fixtures
class Workbench(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.RetrievalReview();self.f.setUp()
        self.s=self.f.s;self.si=self.f.r
        self.j={'selection':self.f.review,'preconditions':None,'draft_review':None}
        self.p=Provider('http://localhost:8000/v1','model')
    def ready(self):
        self.j['preconditions']={'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}}
    def test_no_calls_on_unreviewed_precondition(self):
        with tempfile.TemporaryDirectory() as d, patch('api_workbench.request_draft') as invoke:
            r=record(self.s,self.si,self.j,None,self.p,Path(d)/'run')
            self.assertFalse(r['provider_request_attempted']);self.assertEqual(r['provider_outcome'],'NOT_RUN');invoke.assert_not_called()
    def test_recomputed_section_map(self):
        self.ready();h,p=plan(self.s,self.si,self.j)
        self.assertEqual(h['status'],'DRAFT_REVIEW_REQUIRED')
        binding=h['selected_passages'][0]['binding']
        self.assertEqual(p['bindings'],{'S1':binding['url']+'#'+binding['anchor']})
        self.assertIn(h['selected_passages'][0]['excerpt'],p['evidence'])
        self.assertEqual(p['question'],self.s['question'])
    def test_stale_selection_refuses(self):
        self.ready();self.j['selection']['trace_sha256']='0'*64
        with tempfile.TemporaryDirectory() as d,patch('api_workbench.request_draft') as invoke:
            with self.assertRaises(ValueError):record(self.s,self.si,self.j,None,self.p,Path(d)/'run')
            invoke.assert_not_called()
    def fake(self,status='URL_BOUND_REVIEW_REQUIRED',outcome='COMPLETED'):
        h,p=plan(self.s,self.si,self.j)
        r={'schema':'api-agent-draft/v1','status':status,'provider_outcome':outcome,'provider_config_sha256':api_digest(json.dumps({'base_url':self.p.base_url,'model':self.p.model,'timeout':self.p.timeout,'max_tokens':self.p.max_tokens,'allow_plain_http':self.p.allow_plain_http},sort_keys=True)),'question_sha256':api_digest(p['question']),'evidence_sha256':api_digest(p['evidence']),'answer_approved':False,'publication_approved':False,'execution_approved':False,'semantic_entailment_verified':False,'automatic_replay':False,'review':None}
        if outcome=='COMPLETED':r['review']={'status':status,'binding_map':p['bindings'],'answer_approved':False,'publication_approved':False,'semantic_entailment_verified':False}
        r['trace_sha256']=api_digest(json.dumps(r,sort_keys=True,ensure_ascii=False))
        return r
    def test_output_bundle_no_replay(self):
        self.ready()
        fake=self.fake()
        with tempfile.TemporaryDirectory() as d,patch('api_workbench.request_draft',return_value=fake) as invoke:
            out=Path(d)/'run';r=record(self.s,self.si,self.j,None,self.p,out)
            self.assertTrue(r['provider_request_attempted']);self.assertFalse(r['answer_approved']);self.assertTrue((out/'COMPLETE.json').is_file())
            self.assertTrue((out/'STARTED.json').is_file());self.assertTrue((out/'api-draft-receipt.json').is_file());self.assertEqual(verify(out),r);self.assertIn('Not approved', (out/'review.html').read_text())
            self.assertEqual(json.loads((out/'alignment.json').read_text())['source_label_bindings'],{'S1':self.f.url+'#edition'})
            with self.assertRaises(FileExistsError):record(self.s,self.si,self.j,None,self.p,out)
            invoke.assert_called_once()
    def test_unknown_receipt_no_approval(self):
        self.ready()
        fake=self.fake('ESCALATE_PROVIDER_FAILURE','UNKNOWN_TRANSPORT_OUTCOME')
        with tempfile.TemporaryDirectory() as d,patch('api_workbench.request_draft',return_value=fake):
            r=record(self.s,self.si,self.j,None,self.p,Path(d)/'run')
            self.assertEqual(r['provider_outcome'],'UNKNOWN_TRANSPORT_OUTCOME');self.assertFalse(r['automatic_replay'])
    def test_bundle_tampering_detected(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'run';record(self.s,self.si,self.j,None,self.p,out)
            self.assertFalse(verify(out)['provider_request_attempted'])
            (out/'review.html').write_text('changed')
            with self.assertRaises(ValueError):verify(out)
    def test_conflict_no_request(self):
        self.s['conflict']=True
        with tempfile.TemporaryDirectory() as d,patch('api_workbench.request_draft') as invoke:
            with self.assertRaises(ValueError):record(self.s,self.si,self.j,None,self.p,Path(d)/'run')
            invoke.assert_not_called()
    def test_bad_provider_before_reservation(self):
        self.ready()
        with tempfile.TemporaryDirectory() as d,patch('api_workbench.request_draft') as invoke:
            out=Path(d)/'run'
            with self.assertRaises(ValueError):record(self.s,self.si,self.j,None,Provider('http://example.com/v1','model'),out)
            self.assertFalse(out.exists());invoke.assert_not_called()
    def test_completed_without_review_rejected(self):
        self.ready();r=self.fake();r['review']=None;r.pop('trace_sha256')
        r['trace_sha256']=api_digest(json.dumps(r,sort_keys=True,ensure_ascii=False))
        with tempfile.TemporaryDirectory() as d,patch('api_workbench.request_draft',return_value=r):
            out=Path(d)/'run'
            with self.assertRaises(ValueError):record(self.s,self.si,self.j,None,self.p,out)
            self.assertTrue((out/'STARTED.json').exists());self.assertFalse((out/'COMPLETE.json').exists())
    def test_existing_draft_rejected(self):
        self.j['draft_review']={}
        with self.assertRaises(ValueError):plan(self.s,self.si,self.j)
if __name__=='__main__':unittest.main()
