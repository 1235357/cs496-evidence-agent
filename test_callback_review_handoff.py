import unittest
from html import escape
import test_return_consistency
from test_callback_consistency import bundle,direct
from callback_review_handoff import run
from case_workbench import json_bytes
import subprocess,sys,json
URL='https://techdocs.zebra.com/datawedge/15-0/guide/api/getactiveprofile/'
OP='GET_ACTIVE_PROFILE callback result source'
ANCHOR='examplecode'
def raw(code,extra=''):
 return ('<main id="mainContent"><h2 id="examplecode">Example Code</h2><pre>'+escape(code)+'</pre>'+extra+'</main>').encode()
class BoundCallback(unittest.TestCase):
 def setUp(self):
  self.f=test_return_consistency.ReturnLint();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def eval(self,code,extra='',operation=OP,url=URL):
  s,i,j=self.f.case(raw(code.replace('RESULT_EXAMPLE','RESULT_GET_ACTIVE_PROFILE'),extra),anchors=(ANCHOR,),operation=operation,url=url)
  return run(s,i,j)
 def test_candidate_and_clean(self):
  a=self.eval(bundle('getIntent().getExtras()'))
  self.assertEqual(a['status'],'CANDIDATE_SOURCE_MISMATCH');self.assertEqual(a['binding']['url'],URL)
  self.assertFalse(a['automatic_patch']);self.assertFalse(a['publication_approved'])
  self.assertEqual(self.eval(direct())['status'],'NO_MISMATCH_DETECTED')
 def test_scope_and_ambiguity(self):
  self.assertEqual(self.eval(bundle('getIntent().getExtras()'),operation='GET_ACTIVE_PROFILE return description')['status'],'REVIEW_REQUIRED')
  self.assertEqual(self.eval(bundle('getIntent().getExtras()'),extra='<pre>second</pre>')['status'],'REVIEW_REQUIRED')
  from archive_sections import candidate_section
  from archive_discovery import git_blob
  source=raw(direct(),'<h2 id="examplecode">duplicate</h2>')
  registry={'archive_commit':'fixture','rows':[{'url':URL,'blob':git_blob(source)}]}
  self.assertEqual(candidate_section(source,url=URL,anchor=ANCHOR,registry=registry,revision='fixture')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
 def test_wrong_result_key(self):
  code=bundle('getIntent().getExtras()').replace('RESULT_EXAMPLE','RESULT_SCANNER_STATUS')
  self.assertEqual(self.eval(code)['status'],'REVIEW_REQUIRED')
 def test_receipt_recompute(self):
  code=bundle('getIntent().getExtras()').replace('RESULT_EXAMPLE','RESULT_GET_ACTIVE_PROFILE')
  s,i,j=self.f.case(raw(code),anchors=(ANCHOR,),operation=OP,url=URL)
  root=self.f.root; (root/'judgment.json').write_bytes(json_bytes(j))
  out=root/'receipt.json'
  cmd=[sys.executable,'callback_review_handoff.py',str(root/'manifest.json'),'--judgment',str(root/'judgment.json'),'--output',str(out)]
  self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
  self.assertEqual(subprocess.run(cmd+['--verify'],capture_output=True).returncode,0)
  row=json.loads(out.read_bytes());row['code_raw_sha256']='0'*64;out.write_bytes(json_bytes(row))
  self.assertNotEqual(subprocess.run(cmd+['--verify'],capture_output=True).returncode,0)
 def test_input_drift(self):
  s,i,j=self.f.case(raw(direct()),anchors=(ANCHOR,),operation=OP,url=URL)
  j['selection']['trace_sha256']='0'*64
  with self.assertRaises(ValueError):run(s,i,j)
if __name__=='__main__':unittest.main()
