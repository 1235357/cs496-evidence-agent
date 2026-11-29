import unittest
from copy import deepcopy
from archive_discovery import git_blob
from section_search import search
from retrieval_review import run,digest
import test_support_session as fixture_module
class RetrievalReview(unittest.TestCase):
 def setUp(self):
  fixture=fixture_module.SupportSession();fixture.setUp()
  self.s={k:v for k,v in fixture.p.items() if k!='evidence'};self.s['review']=fixture.r
  self.url='https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/'
  self.raw=b'<main id="mainContent"><h2 id="edition">Documented edition</h2><p>Example edition details.</p></main>'
  self.r={'revision':'r','registry':{'archive_commit':'r','rows':[{'url':self.url,'blob':git_blob(self.raw)}]},'captures':[{'url':self.url,'raw':self.raw}],'limit':5,'operation_description':None}
  receipt=search(question=self.s['question'],product='emdk-for-android',version='14.0',**{k:v for k,v in self.r.items() if k!='operation_description'})
  c=receipt['ranked'][0]
  self.review={'case_id':self.s['case_id'],'question_sha256':receipt['question_sha256'],'trace_sha256':receipt['trace_sha256'],'scope_review_sha256':digest(self.s['review']),'items':[dict({k:c[k] for k in ('url','anchor','text_sha256','capture_blob')},lane='original',review='CALLER_REVIEW_ASSERTED')]}
  self.kw=dict(session=self.s,search_input=self.r,selection=self.review,preconditions=None,draft_review=None)
 def test_candidate(self):
  r=run(**self.kw);self.assertEqual(r['status'],'PRECONDITION_REVIEW_REQUIRED');self.assertFalse(r['answer_approved'])
 def test_forged_anchor(self):
  self.review['items'][0]['anchor']='other'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_forged_digest(self):
  self.review['items'][0]['text_sha256']='wrong'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_stale_trace(self):
  self.r['captures'][0]['raw']+=b' '
  with self.assertRaises(ValueError):run(**self.kw)
 def test_wrong_edition(self):
  self.s['review']['task']['document_edition']='15.0'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_wrong_case(self):
  self.review['case_id']='else'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_unreviewed_item(self):
  self.review['items'][0]['review']='MODEL_CANDIDATE'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_duplicate(self):
  self.review['items']*=2
  with self.assertRaises(ValueError):run(**self.kw)
 def test_no_caller_evidence_override(self):
  self.s['evidence']=[]
  with self.assertRaises(ValueError):run(**self.kw)
 def test_conflict(self):
  self.s['conflict']=True
  self.assertEqual(run(**self.kw)['status'],'ESCALATE')
 def test_document_only(self):
  self.kw['preconditions']={'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}}
  self.assertEqual(run(**self.kw)['status'],'DRAFT_REVIEW_REQUIRED')

 def test_changed_operation(self):
  self.s['review']['task']['operation']='other'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_forged_draft_archive(self):
  self.kw['draft_review']={'archive':{}}
  with self.assertRaises(ValueError):run(**self.kw)
 def test_expanded_lane(self):
  from operation_search import search as expanded_search
  self.r['operation_description']={'operation':'edition details','operation_review':'CALLER_ASSERTED'}
  r=expanded_search(question=self.s['question'],product='emdk-for-android',version='14.0',**{k:v for k,v in self.r.items() if k!='operation_description'},**self.r['operation_description'])
  self.review['trace_sha256']=r['trace_sha256'];self.review['items'][0]['lane']='expanded'
  self.assertEqual(run(**self.kw)['status'],'PRECONDITION_REVIEW_REQUIRED')
 def test_forged_lane(self):
  self.review['items'][0]['lane']='expanded'
  with self.assertRaises(ValueError):run(**self.kw)
 def draft(self):
  import json
  self.kw['preconditions']={'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}}
  item=self.review['items'][0]
  mapping={k:item[k] for k in ('url','anchor','text_sha256')}
  mapping.update(role='guide',statement='Caller-reviewed section',conflict_group=None,value=None)
  self.kw['draft_review']={'mappings':[mapping],'attempts':[{'draft':json.dumps({'answer':'Candidate answer','unknown':'Unknown details','sources':[self.url],'action':'ANSWER'}),'finish_reason':'EOS'}],'annotations':[],'coverage_asserted':False}
 def test_full_draft_review(self):
  self.draft()
  result=run(**self.kw)
  self.assertEqual(result['status'],'SEMANTIC_REVIEW_INCOMPLETE');self.assertFalse(result['answer_approved'])
 def test_draft_wrong_anchor(self):
  self.draft();self.kw['draft_review']['mappings'][0]['anchor']='wrong'
  with self.assertRaises(ValueError):run(**self.kw)
 def test_equal_text_different_anchors(self):
  raw=b'<main id="mainContent"><h2 id="one">Documented edition</h2><p>Same text.</p><h2 id="two">Documented edition</h2><p>Same text.</p></main>'
  self.r['captures'][0]['raw']=raw;self.r['registry']['rows'][0]['blob']=git_blob(raw)
  r=search(question=self.s['question'],product='emdk-for-android',version='14.0',**{k:v for k,v in self.r.items() if k!='operation_description'})
  self.assertEqual(len(r['ranked']),2);self.assertEqual(r['ranked'][0]['text_sha256'],r['ranked'][1]['text_sha256'])
  self.review['trace_sha256']=r['trace_sha256']
  self.review['items']=[dict({k:c[k] for k in ('url','anchor','text_sha256','capture_blob')},lane='original',review='CALLER_REVIEW_ASSERTED') for c in r['ranked']]
  with self.assertRaisesRegex(ValueError,'ambiguous identical text'):run(**self.kw)
 def test_missing_edition(self):
  self.s['review']['task']['document_edition']=None;self.review['scope_review_sha256']=digest(self.s['review'])
  with self.assertRaises(ValueError):run(**self.kw)
