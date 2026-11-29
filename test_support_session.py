import hashlib,json,unittest
from dataclasses import asdict
from evidence_intake import Excerpt,digest
from scoped_disposition import Task
from support_session import run_session
class SupportSession(unittest.TestCase):
 def setUp(self):
  q='Which documented edition is this?';h=hashlib.sha256(q.encode()).hexdigest()
  self.p={'case_id':'dev-1','question':q,'prediction':{'schema':'intent-candidate/v1','question_sha256':h,'model_revision':'local','predicted_intent':'RUNTIME','status':'SCOPE_REVIEW_REQUIRED','answer_approved':False,'scope_review':None},'review':None,'evidence':[asdict(Excerpt('emdk-for-android','14.0','setup','https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/','Example text',digest('Example text'),'CALLER_REVIEW_ASSERTED'))],'conflict':False}
  self.r={'case_id':'dev-1','question_sha256':h,'task':asdict(Task('emdk-for-android','setup','DOCUMENT_FACT','14.0',None,None,'CALLER_ASSERTED'))}
 def test_candidate_not_review(self):
  r=run_session(self.p);self.assertEqual(r['status'],'SCOPE_REVIEW_REQUIRED');self.assertFalse(r['answer_approved'])
 def test_review_can_override_incorrect_model(self):
  self.p['review']=self.r;r=run_session(self.p)
  self.assertEqual(r['status'],'REVIEW_CANDIDATE');self.assertFalse(r['model_agrees_with_review']);self.assertFalse(r['answer_approved'])
 def test_stale_prediction(self):
  self.p['question']='new question'
  with self.assertRaises(ValueError):run_session(self.p)
 def test_stale_review(self):
  self.p['review']=dict(self.r,case_id='other')
  with self.assertRaises(ValueError):run_session(self.p)
 def test_prediction_cannot_approve(self):
  self.p['prediction']['answer_approved']=True
  with self.assertRaises(ValueError):run_session(self.p)
 def test_conflict(self):
  self.p.update(review=self.r,conflict=True);r=run_session(self.p);self.assertEqual(r['status'],'ESCALATE')
 def test_wrong_evidence_edition(self):
  self.p['review']=self.r;self.p['evidence'][0]['version']='15.0'
  self.assertEqual(run_session(self.p)['status'],'RETRIEVE_MORE')

 def test_unreviewed_conflict_escalates(self):
  self.p['conflict']=True
  self.assertEqual(run_session(self.p)['status'],'ESCALATE')
 def test_unreviewed_inputs_bound(self):
  a=run_session(self.p)
  self.p['evidence']=[]
  b=run_session(self.p);self.assertNotEqual(a['input_sha256'],b['input_sha256']);self.assertNotEqual(a['trace_sha256'],b['trace_sha256'])
 def test_reviewed_unknown_scope(self):
  self.p['review']=self.r;self.r['task']['intent']='UNCERTAIN'
  self.assertEqual(run_session(self.p)['status'],'SCOPE_CLARIFICATION_REQUIRED')

 def test_explicit_no_prediction_unreviewed(self):
  self.p['prediction']=None; r=run_session(self.p)
  self.assertEqual(r['schema'],'support-session/v2');self.assertEqual(r['model_inference_status'],'NOT_RUN');self.assertIsNone(r['prediction_sha256']);self.assertIsNone(r['model_revision']);self.assertIsNone(r['predicted_intent']);self.assertEqual(r['status'],'SCOPE_REVIEW_REQUIRED')
 def test_explicit_no_prediction_reviewed(self):
  self.p.update(prediction=None,review=self.r);r=run_session(self.p)
  self.assertEqual(r['status'],'REVIEW_CANDIDATE');self.assertIsNone(r['model_agrees_with_review']);self.assertFalse(r['answer_approved']);self.assertFalse(r['publication_approved'])
  self.p['conflict']=True;self.assertEqual(run_session(self.p)['status'],'ESCALATE')
  self.p['review']['case_id']='other'
  with self.assertRaises(ValueError):run_session(self.p)
 def test_invalid_nonnull_prediction_still_rejected(self):
  self.p['prediction']={}
  with self.assertRaises(ValueError):run_session(self.p)
