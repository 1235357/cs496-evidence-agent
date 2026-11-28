import unittest
from archive_discovery import git_blob
from section_search import search
class SectionSearch(unittest.TestCase):
 def setUp(self):
  self.u='https://techdocs.zebra.com/example/1-0/guide/setup'
  self.raw=b'<main id="mainContent"><h2 id="sdk">SDK dependency</h2><p>Configure dependency version.</p><h2 id="scan">Scanner</h2><p>Scan barcode.</p></main>'
  self.reg={'archive_commit':'rev','rows':[{'url':self.u,'blob':git_blob(self.raw)}]}
  self.kw={'question':'Which SDK dependency version?','product':'example','version':'1.0','revision':'rev','registry':self.reg,'captures':[{'url':self.u,'raw':self.raw}]}
 def test_ranked(self):
  r=search(**self.kw);self.assertEqual(r['ranked'][0]['anchor'],'sdk');self.assertFalse(r['answer_approved'])
 def test_unknown(self):
  self.kw['version']=None
  self.assertEqual(search(**self.kw)['status'],'CLARIFY_DOCUMENT_EDITION')
 def test_mismatch(self):
  self.kw['version']='2.0'
  self.assertEqual(search(**self.kw)['status'],'NO_MATCHING_LOCAL_SECTIONS')
 def test_hash_mismatch(self):
  self.kw['captures'][0]['raw']+=b' '
  self.assertEqual(search(**self.kw)['eligible_section_count'],0)
 def test_quarantined(self):
  self.reg['rows'][0]['review']='QUARANTINE_FOR_VERSION_EVIDENCE'
  self.assertEqual(search(**self.kw)['ranked'],[])
 def test_unknown_query(self):
  self.kw['question']='Do I deploy cloud containers?'
  self.assertEqual(search(**self.kw)['ranked'],[])
 def test_duplicate(self):
  self.kw['captures']*=2
  with self.assertRaises(ValueError):search(**self.kw)
 def test_deterministic(self):
  self.assertEqual(search(**self.kw),search(**self.kw))
 def test_reject_alias(self):
  self.kw['version']='latest'
  with self.assertRaises(ValueError):search(**self.kw)

 def test_weak_single_term(self):
  self.kw['question']='Scanner latency'
  self.assertEqual(search(**self.kw)['status'],'WEAK_MATCH_REVIEW_REQUIRED')

 def test_raw_unranked_capture_trace(self):
  self.kw['question']='No relevant tokens'
  a=search(**self.kw)
  self.kw['captures'][0]['raw']+=b' '
  b=search(**self.kw)
  self.assertNotEqual(a['trace_sha256'],b['trace_sha256'])
  self.assertNotEqual(a['input_captures'],b['input_captures'])
 def test_candidates_not_evidence(self):
  r=search(**self.kw)
  self.assertEqual(r['status'],'LEXICAL_CANDIDATES_REVIEW_REQUIRED')
  self.assertTrue(r['ranked'][0]['capture_blob'])
  self.assertFalse(r['completeness_verified'])

 def test_unknown_edition_still_binds_inputs(self):
  self.kw['version']=None
  a=search(**self.kw)
  self.kw['captures'][0]['raw']+=b' '
  self.assertNotEqual(a['trace_sha256'],search(**self.kw)['trace_sha256'])
