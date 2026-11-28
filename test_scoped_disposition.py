import unittest
from dataclasses import replace
from evidence_intake import Excerpt,digest
from scoped_disposition import Task,ReleaseMapping,disposition
class Scoped(unittest.TestCase):
 def setUp(self):
  self.e=Excerpt('emdk-for-android','14.0','sdk-dependency','https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/','Use dependency placeholder.',digest('Use dependency placeholder.'),'CALLER_REVIEW_ASSERTED')
  self.t=Task('emdk-for-android','sdk-dependency','DOCUMENT_FACT','14.0',None,None,'CALLER_ASSERTED')
 def mapping(self,v,intent='RUNTIME'):
  return ReleaseMapping(self.t.product,self.t.operation,intent,self.t.document_edition,v,self.e.excerpt_sha256,self.e.url,'CALLER_ASSERTED_APPLICABLE')
 def test_document_fact_no_runtime_question(self):
  x=disposition(self.t,[self.e]);self.assertEqual(x['status'],'REVIEW_CANDIDATE');self.assertFalse(x['answer_approved'])
 def test_runtime_requires_installed(self):
  x=disposition(replace(self.t,intent='RUNTIME'),[self.e]);self.assertEqual(x['reason'],'INSTALLED_RELEASE_UNKNOWN')
 def test_runtime_supplied_not_reasked(self):
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='14.0',release_mapping=self.mapping('14.0')),[self.e]);self.assertEqual(x['status'],'REVIEW_CANDIDATE')
 def test_planning_separate(self):
  x=disposition(replace(self.t,intent='PLANNING'),[self.e]);self.assertEqual(x['reason'],'TARGET_RELEASE_UNDECIDED')
 def test_edition_does_not_establish_runtime(self):
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='11.0'),[self.e]);self.assertEqual(x['status'],'RETRIEVE_MORE')
 def test_missing_source(self):
  self.assertEqual(disposition(self.t,[])['status'],'RETRIEVE_MORE')
 def test_conflict_preempts(self):
  self.assertEqual(disposition(self.t,[self.e],conflict=True)['status'],'ESCALATE')
 def test_unreviewed_scope(self):
  with self.assertRaises(ValueError):disposition(replace(self.t,scope_review='MODEL_GUESS'),[self.e])
 def test_wrong_product(self):
  self.assertEqual(disposition(replace(self.t,product='datawedge'),[self.e])['status'],'RETRIEVE_MORE')
 def test_wrong_edition(self):
  self.assertEqual(disposition(replace(self.t,document_edition='15.0'),[self.e])['status'],'RETRIEVE_MORE')

 def test_equal_version_labels_not_mapping(self):
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='14.0'),[self.e]);self.assertEqual(x['status'],'RETRIEVE_MORE')
 def test_different_labels_can_be_explicitly_mapped(self):
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='11.0',release_mapping=self.mapping('11.0')),[self.e]);self.assertEqual(x['status'],'REVIEW_CANDIDATE')

 def test_stale_mapping(self):
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='15.0',release_mapping=self.mapping('14.0')),[self.e]);self.assertEqual(x['status'],'RETRIEVE_MORE')
 def test_mapping_intent_mismatch(self):
  x=disposition(replace(self.t,intent='PLANNING',target_release='14.0',release_mapping=self.mapping('14.0')),[self.e]);self.assertEqual(x['status'],'RETRIEVE_MORE')
 def test_two_bindings_same_url(self):
  e2=replace(self.e,excerpt='Another sentence.',excerpt_sha256=digest('Another sentence.'))
  x=disposition(self.t,[self.e,e2]);self.assertEqual(len(x['bindings']),2);self.assertEqual(len(x['references']),1)
 def test_mapping_unbound_digest(self):
  m=replace(self.mapping('14.0'),evidence_sha256='0'*64)
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='14.0',release_mapping=m),[self.e]);self.assertEqual(x['status'],'RETRIEVE_MORE')

 def test_mapping_unbound_url(self):
  m=replace(self.mapping('14.0'),evidence_url='https://techdocs.zebra.com/emdk-for-android/14-0/faq/')
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='14.0',release_mapping=m),[self.e]);self.assertEqual(x['status'],'RETRIEVE_MORE')
 def test_mapping_binding_identifies_source(self):
  x=disposition(replace(self.t,intent='RUNTIME',installed_release='14.0',release_mapping=self.mapping('14.0')),[self.e])
  self.assertEqual(x['mapping_binding']['url'],self.e.url)
 def test_structured_entrypoint(self):
  from scoped_disposition import run
  from dataclasses import asdict
  payload={'task':asdict(self.t),'evidence':[asdict(self.e)],'conflict':False}
  r=run(payload);self.assertEqual(r['status'],'REVIEW_CANDIDATE');self.assertEqual(len(r['trace_sha256']),64)
 def test_entrypoint_rejects_unknown_fields(self):
  from scoped_disposition import run
  with self.assertRaises(ValueError):run({'task':{},'evidence':[],'conflict':False,'approved':True})
