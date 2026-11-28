import json,unittest,hashlib
from copy import deepcopy
from support_entry import run,digest
import test_support_session as fixtures
from archive_workflow import gather
from archive_discovery import git_blob
from evidence_intake import digest as text_digest
class SupportEntry(unittest.TestCase):
 def setUp(self):
  f=fixtures.SupportSession();f.setUp();self.s=f.p;self.s['review']=f.r
  self.p={'session':self.s,'preconditions':None,'draft_review':None}
  e=self.s['evidence'][0]
  self.rule={k:e[k] for k in ('product','version','operation','url','excerpt_sha256','review')}
  self.rule.update(state_key='ready',expected=True)
 def pre(self,state):
  self.p['preconditions']={'mode':'CHECK_RULES','review':'CALLER_ASSERTED','requirements':[self.rule],'state':{'ready':state}}
 def test_unreviewed(self):
  self.s['review']=None
  self.assertEqual(run(self.p)['status'],'SCOPE_REVIEW_REQUIRED')
 def test_unknown(self):
  self.pre(None)
  self.assertEqual(run(self.p)['status'],'CLARIFY_PRECONDITION_STATE')
 def test_unmet(self):
  self.pre(False)
  r=run(self.p); self.assertEqual(r['status'],'DOCUMENTED_PRECONDITION_NOT_MET')
  self.assertFalse(r['answer_approved'])
 def test_ready_requires_draft(self):
  self.pre(True)
  self.assertEqual(run(self.p)['status'],'DRAFT_REVIEW_REQUIRED')
 def test_cannot_skip(self):
  self.p['draft_review']={}
  with self.assertRaises(ValueError):run(self.p)
 def test_reject_inapplicable_rule(self):
  self.pre(True);self.rule['operation']='other'
  with self.assertRaises(ValueError):run(self.p)
 def test_stop_on_conflict(self):
  self.s['conflict']=True
  self.assertEqual(run(self.p)['status'],'ESCALATE')
  self.pre(True)
  with self.assertRaises(ValueError):run(self.p)
 def test_archive_question_bound(self):
  self.pre(True);self.p['draft_review']={'archive':{},'mappings':[],'attempts':[],'annotations':[],'coverage_asserted':False}
  with self.assertRaises(ValueError):run(self.p)
 def candidate(self):
  self.pre(True)
  e=self.s['evidence'][0];raw=b'<main id="mainContent"><h2 id="a">Example</h2><p>Details</p></main>'
  a=gather(question=self.s['question'],product=e['product'],version=e['version'],operation=e['operation'],revision='r',registry={'archive_commit':'r','rows':[{'url':e['url'],'blob':git_blob(raw)}]},captures=[{'url':e['url'],'anchor':'a','raw':raw}])
  c=a['sections'][0]; e.update(excerpt=c['text'],excerpt_sha256=c['text_sha256']);self.rule['excerpt_sha256']=c['text_sha256']
  m={k:c[k] for k in ('url','anchor','text_sha256')};m.update(role='guide',statement='Caller-reviewed prerequisite',conflict_group=None,value=None)
  draft=json.dumps({'answer':'Candidate answer','unknown':'Unknown details','sources':[e['url']],'action':'ANSWER'})
  self.p['draft_review']={'archive':a,'mappings':[m],'attempts':[{'draft':draft,'finish_reason':'EOS'}],'annotations':[],'coverage_asserted':False}
 def test_full_candidate(self):
  self.candidate();r=run(self.p)
  self.assertEqual(r['status'],'SEMANTIC_REVIEW_INCOMPLETE');self.assertFalse(r['answer_approved'])
 def test_cross_evidence(self):
  self.candidate();self.p['draft_review']['mappings'][0]['text_sha256']='wrong'
  with self.assertRaises(ValueError):run(self.p)
 def test_no_draft_before_preconditions(self):
  self.candidate();self.p['preconditions']['state']['ready']=False
  with self.assertRaises(ValueError):run(self.p)

 def test_document_only_no_runtime_rules(self):
  self.p['preconditions']={'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}}
  self.assertEqual(run(self.p)['status'],'DRAFT_REVIEW_REQUIRED')
 def test_runtime_skip_rejected(self):
  from scoped_disposition import ReleaseMapping
  from dataclasses import asdict
  t=self.s['review']['task'];t['intent']='RUNTIME';t['installed_release']='14.0'
  e=self.s['evidence'][0]
  t['release_mapping']=asdict(ReleaseMapping(e['product'],e['operation'],'RUNTIME','14.0','14.0',e['excerpt_sha256'],e['url'],'CALLER_ASSERTED_APPLICABLE'))
  self.p['preconditions']={'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}}
  with self.assertRaises(ValueError):run(self.p)
 def test_missing_rule_not_used_as_skip(self):
  self.p['preconditions']={'mode':'CHECK_RULES','review':'CALLER_ASSERTED','requirements':[],'state':{}}
  self.assertEqual(run(self.p)['status'],'RETRIEVE_REVIEWED_RULE')
 def test_prerequisite_source_required_in_draft(self):
  self.candidate();self.p['draft_review']['mappings']=[]
  with self.assertRaises(ValueError):run(self.p)
