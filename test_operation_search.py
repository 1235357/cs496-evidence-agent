import unittest
from archive_discovery import git_blob
from operation_search import search
class OperationSearch(unittest.TestCase):
 def setUp(self):
  self.url='https://techdocs.zebra.com/example/1-0/guide/setup'
  self.raw=b'<main id="mainContent"><h2 id="sdk">SDK dependency</h2><p>Configure dependency version for build.</p><h2 id="runtime">Runtime version</h2><p>Runtime device release version.</p></main>'
  self.kw=dict(question='Which version?',product='example',version='1.0',revision='rev',registry={'archive_commit':'rev','rows':[{'url':self.url,'blob':git_blob(self.raw)}]},captures=[{'url':self.url,'raw':self.raw}],operation='SDK dependency build',operation_review='CALLER_ASSERTED')
 def test_scope(self):
  r=search(**self.kw);self.assertEqual(r['expanded']['ranked'][0]['anchor'],'sdk');self.assertFalse(r['semantic_operation_verified']);self.assertFalse(r['answer_approved'])
 def test_digest(self):
  r=search(**self.kw);self.kw['operation']='runtime device release';self.assertNotEqual(search(**self.kw)['trace_sha256'],r['trace_sha256'])
 def test_unreviewed(self):
  self.kw['operation_review']='MODEL_PREDICTED'
  with self.assertRaises(ValueError):search(**self.kw)
 def test_unknown_edition(self):
  self.kw['version']=None;r=search(**self.kw);self.assertEqual(r['expanded']['status'],'CLARIFY_DOCUMENT_EDITION')
 def test_wrong_edition(self):
  self.kw['version']='2.0';r=search(**self.kw);self.assertEqual(r['expanded']['ranked'],[])
 def test_short_operation(self):
  self.kw['operation']='SDK'
  with self.assertRaises(ValueError):search(**self.kw)
 def test_bad_capture(self):
  self.kw['captures'][0]['raw']+=b' ';r=search(**self.kw);self.assertEqual(r['expanded']['ranked'],[])
