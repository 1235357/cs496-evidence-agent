import unittest
from copy import deepcopy
from version_role_review import inspect,bind
class Roles(unittest.TestCase):
 def make(self,q,roles):
  c=inspect(q,'case');return {'case_id':'case','question_sha256':c['question_sha256'],'mentions_sha256':c['mentions_sha256'],'review':'CALLER_ASSERTED','assignments':[dict(start=m['start'],end=m['end'],literal=m['literal'],role=r) for m,r in zip(c['mentions'],roles)]}
 def test_separate_roles(self):
  q='DataWedge 8.2.16 affected, DataWedge 7.3 prior; docs DataWedge 8.2.';j=self.make(q,['AFFECTED_REPORTED','PREVIOUS_REPORTED','DOCUMENT_REFERENCE']);h=bind(q,j,'case');self.assertEqual(h['affected_reported_release_candidate'],'8.2.16');self.assertFalse(h['scope_modified']);self.assertFalse(h['source_applicability_reviewed'])
 def test_conflicting(self):
  q='DataWedge 8.2.16 or DataWedge 7.3.';j=self.make(q,['AFFECTED_REPORTED']*2);h=bind(q,j,'case');self.assertEqual(h['status'],'CONFLICTING_AFFECTED_REPORTS');self.assertIsNone(h['affected_reported_release_candidate'])
 def test_incomplete(self):
  q='DataWedge 8.2.16 and DataWedge 7.3.';j=self.make(q,['AFFECTED_REPORTED']);h=bind(q,j,'case');self.assertEqual(h['status'],'MENTION_REVIEW_INCOMPLETE');self.assertIsNone(h['affected_reported_release_candidate'])
 def test_changed_question(self):
  q='DataWedge 8.2.16.';j=self.make(q,['AFFECTED_REPORTED'])
  with self.assertRaises(ValueError):bind(q+' new context',j,'case')
 def test_changed_span(self):
  q='DataWedge 8.2.16.';j=self.make(q,['AFFECTED_REPORTED']);j['assignments'][0]['start']+=1
  with self.assertRaises(ValueError):bind(q,j,'case')
 def test_no_inference(self):
  q='Android 14, DataWedge latest';j=self.make(q,[]);h=bind(q,j,'case');self.assertIsNone(h['affected_reported_release_candidate']);self.assertFalse(h['answer_approved']);self.assertEqual(h['status'],'NO_VERSION_MENTIONS')
 def test_duplicate_or_wrong_role(self):
  q='DataWedge 8.2.16.';j=self.make(q,['AFFECTED_REPORTED']);k=deepcopy(j);k['assignments']*=2
  with self.assertRaises(ValueError):bind(q,k,'case')
  j['assignments'][0]['role']='VERIFIED_DEVICE'
  with self.assertRaises(ValueError):bind(q,j,'case')
 def test_case_identity(self):
  q='DataWedge 8.2.16.';j=self.make(q,['AFFECTED_REPORTED'])
  with self.assertRaises(ValueError):bind(q,j,'different-case')
 def test_range_and_uncertain(self):
  q='DataWedge 13+.';h=bind(q,self.make(q,['AFFECTED_REPORTED']),'case');self.assertEqual(h['status'],'AFFECTED_RANGE_REQUIRES_CLARIFICATION');self.assertIsNone(h['affected_reported_release_candidate'])
  q='DataWedge 15.0.9 and DataWedge 13.';h=bind(q,self.make(q,['AFFECTED_REPORTED','OTHER_OR_UNCERTAIN']),'case');self.assertEqual(h['status'],'ROLE_UNCERTAINTY_REMAINS');self.assertIsNone(h['affected_reported_release_candidate'])
 def test_invalid_case_id(self):
  for cid in (None,'',' '*10,'x'*257):
   with self.assertRaises(ValueError):inspect('DataWedge 15.0.9.',cid)
 def test_api_context_does_not_supply_scope(self):
  q='DataWedge 8.1 intents, installed DataWedge 8.1.39, docs DataWedge 8.1.'
  h=bind(q,self.make(q,['API_CONTEXT_REPORTED','AFFECTED_REPORTED','DOCUMENT_REFERENCE']),'case');self.assertEqual(h['schema'],'version-role-review/v2');self.assertEqual(h['affected_reported_release_candidate'],'8.1.39');self.assertFalse(h['scope_modified']);self.assertFalse(h['source_applicability_reviewed']);self.assertFalse(h['device_verified'])
  h=bind(q,self.make(q,['API_CONTEXT_REPORTED','OTHER_OR_UNCERTAIN','DOCUMENT_REFERENCE']),'case');self.assertIsNone(h['affected_reported_release_candidate']);self.assertEqual(h['status'],'ROLE_UNCERTAINTY_REMAINS')
  q='DataWedge 8.1 intents only.';h=bind(q,self.make(q,['API_CONTEXT_REPORTED']),'case');self.assertIsNone(h['affected_reported_release_candidate'])
  q='DataWedge 8.1.39 installed.';h=bind(q,self.make(q,['AFFECTED_REPORTED']),'case');self.assertEqual(h['schema'],'version-role-review/v1')
if __name__=='__main__':unittest.main()
