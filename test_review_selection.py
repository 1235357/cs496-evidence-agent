import unittest,subprocess,sys
from pathlib import Path
from copy import deepcopy
from retrieval_cli import candidates
from retrieval_review import run
from review_selection import compose
import test_retrieval_cli as fixture

class Selection(unittest.TestCase):
 def setUp(self):
  self.f=fixture.RetrievalCLI();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def setup_search(self,expanded=False):
  if expanded:self.f.m['search']['operation_description']={'operation':'edition details','operation_review':'CALLER_ASSERTED'}
  s,si=self.f.load();r=candidates(s,si);return s,si,r['selection_template']['trace_sha256'],r['selection_template']['scope_review_sha256']
 def test_roundtrip(self):
  s,si,t,st=self.setup_search();j=compose(s,si,trace=t,scope_trace=st,selectors=['original:1'],assert_relevance=True)
  self.assertEqual(run(session=s,search_input=si,**j)['status'],'PRECONDITION_REVIEW_REQUIRED')
  self.assertIsNone(j['draft_review']);self.assertIsNone(j['preconditions'])
 def test_missing_assertion(self):
  s,si,t,st=self.setup_search()
  with self.assertRaises(ValueError):compose(s,si,trace=t,scope_trace=st,selectors=['original:1'])
 def test_stale(self):
  s,si,t,st=self.setup_search()
  with self.assertRaises(ValueError):compose(s,si,trace='0'*64,scope_trace=st,selectors=['original:1'],assert_relevance=True)
 def test_invalid_selectors(self):
  s,si,t,st=self.setup_search()
  for x in [[],['original:0'],['original:01'],['fake:1'],['expanded:1'],['original:20'],['original:1']*21,['original:1']*2]:
   with self.subTest(x=x),self.assertRaises(ValueError):compose(s,si,trace=t,scope_trace=st,selectors=x,assert_relevance=True)
 def test_duplicate_across_lanes(self):
  s,si,t,st=self.setup_search(True)
  with self.assertRaises(ValueError):compose(s,si,trace=t,scope_trace=st,selectors=['original:1','expanded:1'],assert_relevance=True)
 def test_no_edition(self):
  s,si,t,st=self.setup_search();s['review']['task']['document_edition']=None
  with self.assertRaises(ValueError):compose(s,si,trace=t,scope_trace=st,selectors=['original:1'],assert_relevance=True)
 def test_cli_stale_no_stdout(self):
  s,si,t,st=self.setup_search()
  a=subprocess.run([sys.executable,str(Path(__file__).with_name('review_selection.py')),str(self.f.p/'manifest.json'),'--trace','0'*64,'--scope-trace',st,'--select','original:1','--assert-relevance'],capture_output=True,timeout=15)
  self.assertNotEqual(a.returncode,0);self.assertEqual(a.stdout,b'')

 def test_scope_change_same_ranking_rejected(self):
  s,si,t,st=self.setup_search();s['review']['task']['operation']='different operation'
  self.assertEqual(candidates(s,si)['selection_template']['trace_sha256'],t)
  with self.assertRaises(ValueError):compose(s,si,trace=t,scope_trace=st,selectors=['original:1'],assert_relevance=True)

 def test_ineligible_url_rejected(self):
  import json
  from archive_discovery import git_blob
  for url in ('https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/#edition','https://techdocs.zebra.com/emdk-for-android/14-0'):
   with self.subTest(url=url):
    self.f.m['search']['captures'][0]['url']=url
    raw=(self.f.p/'cap.html').read_bytes()
    (self.f.p/'registry.json').write_text(json.dumps({'archive_commit':'r','rows':[{'url':url,'blob':git_blob(raw)}]}))
    s,si,t,st=self.setup_search()
    with self.assertRaises(ValueError):compose(s,si,trace=t,scope_trace=st,selectors=['original:1'],assert_relevance=True)
