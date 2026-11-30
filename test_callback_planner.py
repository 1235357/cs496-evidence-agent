import unittest
from pathlib import Path
from unittest.mock import patch
from api_agent import Provider
from api_workbench import plan,record,verify,CALLBACK_STOP
from case_workbench import json_bytes
from batch_review import prepare,write,verify as verify_batch
import test_return_consistency as fixtures
from test_callback_review_handoff import raw,ANCHOR,URL,OP
from test_callback_consistency import bundle,direct

class CallbackPlan(unittest.TestCase):
 def setUp(self):
  self.f=fixtures.ReturnLint();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def inputs(self,code):
  return self.f.case(raw(code.replace('RESULT_EXAMPLE','RESULT_GET_ACTIVE_PROFILE')),anchors=(ANCHOR,),operation=OP,url=URL)
 def test_default_route_no_provider_for_three_outcomes(self):
  for code,expected in [(bundle('getIntent().getExtras()'),'CANDIDATE_SOURCE_MISMATCH'),(direct(),'NO_MISMATCH_DETECTED'),(direct()[:-1],'REVIEW_REQUIRED')]:
   with self.subTest(expected=expected):
    h,p=plan(*self.inputs(code));self.assertIsNone(p);self.assertEqual(h['status'],CALLBACK_STOP);self.assertEqual(h['callback_review']['status'],expected)
 def test_record_exact_sources_required(self):
  args=(*self.inputs(bundle('getIntent().getExtras()')),None)
  out=self.f.root/'run'
  with patch('api_workbench.request_draft') as req:
   c=record(*args,Provider('https://example.com/v1','unused'),out);req.assert_not_called()
  self.assertFalse(c['provider_request_attempted'])
  self.assertEqual(verify(out,source_inputs=args),c)
  with self.assertRaises(ValueError):verify(out)
  other=(*self.inputs(direct()),None)
  with self.assertRaises(ValueError):verify(out,source_inputs=other)
 def test_batch_route_is_not_draft_or_patch_eligible(self):
  s,i,j=self.inputs(bundle('getIntent().getExtras()'))
  root=self.f.root;(root/'judgment.json').write_bytes(json_bytes(j))
  batch=root/'batch.json';batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}]}))
  files,r=prepare(batch)
  self.assertEqual(r['cases'][0]['status'],CALLBACK_STOP)
  self.assertFalse(r['cases'][0]['model_request_planned']);self.assertEqual(r['eligible_for_draft_plan'],0)
  out=root/'offline';write(out,files);self.assertEqual(verify_batch(out,batch),r)
  from writer_batch import build as build_writer
  generated,writer_summary=build_writer(batch)
  self.assertEqual(writer_summary['cases'][0]['candidate_status'],'NOT_ELIGIBLE')
  self.assertNotIn('candidate-01.zip',generated)
if __name__=='__main__':unittest.main()
