import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from api_agent import Provider
from api_workbench import plan,record,verify,payload_from_handoff,linked_consistency,CONSISTENCY_STOP
from reviewer_handoff import build
from return_consistency import run as lint
from batch_review import prepare,write,verify as verify_batch
from case_workbench import json_bytes
from retrieval_review import digest
import test_return_consistency as fixtures

class ConsistencyRoute(unittest.TestCase):
    def setUp(self):
        f=fixtures.ReturnLint();f.setUp();self.addCleanup(f.doCleanups)
        self.fixture=f;self.root=f.root
    def ready(self,raw=fixtures.capture(),**kw):
        return self.fixture.case(raw,**kw)
    def legacy_plan(self,s,i,j,v=None):
        h=build(s,i,judgment=j,role_judgment=v)
        return h,payload_from_handoff(h) if h['status']=='DRAFT_REVIEW_REQUIRED' and not h['scope_mismatch'] else None
    def test_real_route_no_provider(self):
        s,i,j=self.ready()
        old,_=self.legacy_plan(s,i,j);h,p=plan(s,i,j)
        self.assertIsNone(p);self.assertEqual(h['status'],CONSISTENCY_STOP)
        self.assertEqual(h['original_handoff_trace_sha256'],old['trace_sha256'])
        self.assertEqual(h['return_consistency'],lint(s,i,j))
        self.assertTrue(linked_consistency(h));self.assertRaises(ValueError,payload_from_handoff,h)
        with patch('api_workbench.request_draft') as call:
            out=self.root/'run';r=record(s,i,j,None,Provider('http://127.0.0.1:1/v1','no-request'),out)
            self.assertFalse(r['provider_request_attempted']);self.assertEqual(r['provider_outcome'],'NOT_RUN')
            self.assertEqual(verify(out),r);call.assert_not_called()
            self.assertIn('Narrow editorial consistency candidate',(out/'review.html').read_text())
            self.assertIn('Narrow editorial consistency candidate',(out/'reviewed-handoff.html').read_text())
            self.assertFalse((out/'api-draft-receipt.json').exists())
    def test_negative_legacy_exact(self):
        for raw in (fixtures.capture(ret=fixtures.NEW),fixtures.capture(code='//'+fixtures.CODE)):
            s,i,j=self.ready(raw)
            self.assertEqual(plan(s,i,j),self.legacy_plan(s,i,j))
    def test_missing_role_legacy_exact(self):
        s,i,j=self.ready(anchors=('get_scanner_status','returnvalues'))
        self.assertEqual(plan(s,i,j),self.legacy_plan(s,i,j))
    def test_precondition_pending_no_lint(self):
        s,i,j=self.ready();j['preconditions']=None
        h,p=plan(s,i,j)
        self.assertEqual(h['status'],'PRECONDITION_REVIEW_REQUIRED');self.assertIsNone(p)
        self.assertNotIn('return_consistency',h)
    def test_tampered_embedded_receipt(self):
        s,i,j=self.ready();h,_=plan(s,i,j)
        b=deepcopy(h);b['return_consistency']['handoff_trace_sha256']='0'*64
        l=b['return_consistency'];l['trace_sha256']=digest({k:v for k,v in l.items() if k!='trace_sha256'})
        self.assertFalse(linked_consistency(b))
        b=deepcopy(h);b['original_handoff_status']='RETRIEVE_MORE'
        self.assertFalse(linked_consistency(b))
        b=deepcopy(h);b['status']='DRAFT_REVIEW_REQUIRED'
        self.assertFalse(linked_consistency(b))
    def test_swapped_role_provenance_rejected_even_if_rehashed(self):
        s,i,j=self.ready();h,_=plan(s,i,j)
        b=deepcopy(h);l=b['return_consistency'];l['evidence']['overview']['source_anchor']='returnvalues'
        l['trace_sha256']=digest({k:v for k,v in l.items() if k!='trace_sha256'})
        self.assertFalse(linked_consistency(b))
    def test_batch_plan_changed_and_old_queue_stale(self):
        s,i,j=self.ready()
        (self.root/'judgment.json').write_bytes(json_bytes(j))
        batch=self.root/'batch.json';batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}]}))
        with patch('batch_review.plan',side_effect=self.legacy_plan):
            files,summary=prepare(batch);self.assertTrue(summary['cases'][0]['model_request_planned'])
            old=self.root/'old';write(old,files)
        self.assertRaises(ValueError,verify_batch,old,batch)
        files,summary=prepare(batch);self.assertFalse(summary['cases'][0]['model_request_planned'])
        self.assertEqual(summary['cases'][0]['status'],CONSISTENCY_STOP)
        new=self.root/'new';write(new,files);self.assertEqual(verify_batch(new,batch),summary)
if __name__=='__main__':unittest.main()
