import unittest,json,tempfile
from pathlib import Path
from copy import deepcopy
from archive_discovery import git_blob
from retrieval_cli import load_manifest,candidates
from retrieval_review import run
import test_support_session as fixture_module
class RetrievalCLI(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)
  f=fixture_module.SupportSession();f.setUp();self.session={k:v for k,v in f.p.items() if k!='evidence'};self.session['review']=f.r
  self.url='https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/'
  raw=b'<main id="mainContent"><h2 id="edition">Documented edition</h2><p>Example edition details.</p></main>'
  (self.p/'cap.html').write_bytes(raw);(self.p/'registry.json').write_text(json.dumps({'archive_commit':'r','rows':[{'url':self.url,'blob':git_blob(raw)}]}))
  self.m={'session':self.session,'search':{'revision':'r','registry_path':'registry.json','captures':[{'url':self.url,'path':'cap.html'}],'limit':5,'operation_description':None}}
 def load(self):
  path=self.p/'manifest.json';path.write_text(json.dumps(self.m));return load_manifest(path)
 def test_roundtrip(self):
  s,si=self.load();r=candidates(s,si);self.assertEqual(r['status'],'EVIDENCE_REVIEW_REQUIRED')
  self.assertFalse(r['answer_approved']);item=r['candidate_excerpts'][0]['selection_item'];self.assertIsNone(item['review'])
  j=r['selection_template'];j['items']=[dict(item,review='CALLER_REVIEW_ASSERTED')]
  self.assertEqual(run(session=s,search_input=si,selection=j,preconditions=None,draft_review=None)['status'],'PRECONDITION_REVIEW_REQUIRED')
 def test_abs_path(self):
  self.m['search']['captures'][0]['path']=str(self.p/'cap.html')
  with self.assertRaises(ValueError):self.load()
 def test_parent_path(self):
  self.m['search']['registry_path']='../registry.json'
  with self.assertRaises(ValueError):self.load()
 def test_no_candidate_selection(self):
  self.session['review']['task']['document_edition']='15.0'
  s,si=self.load();r=candidates(s,si);self.assertEqual(r['status'],'NO_MATCHING_LOCAL_SECTIONS');self.assertIsNone(r['selection_template'])
 def test_no_scope(self):
  self.session['review']=None;s,si=self.load();r=candidates(s,si);self.assertEqual(r['status'],'SCOPE_REVIEW_REQUIRED');self.assertIsNone(r['selection_template'])
 def test_conflict(self):
  self.session['conflict']=True;s,si=self.load();self.assertEqual(candidates(s,si)['status'],'ESCALATE')
 def test_ambiguous_edition(self):
  self.session['review']['task']['document_edition']=None;s,si=self.load();r=candidates(s,si);self.assertEqual(r['status'],'CLARIFY_DOCUMENT_EDITION');self.assertIsNone(r['selection_template'])
 def test_duplicate_json(self):
  path=self.p/'manifest.json';path.write_text('{"session":{},"session":{}}')
  with self.assertRaises(ValueError):load_manifest(path)

 def test_backslash_path(self):
  self.m['search']['captures'][0]['path']='C:'+chr(92)+'cap.html'
  with self.assertRaises(ValueError):self.load()
 def test_nonfinite_json(self):
  path=self.p/'manifest.json';path.write_text('{"session":NaN}')
  with self.assertRaises(ValueError):load_manifest(path)
 def test_symlink_escape(self):
  import os
  with tempfile.TemporaryDirectory() as outside:
   q=Path(outside)/'outside.html';q.write_text('outside')
   try:(self.p/'link.html').symlink_to(q)
   except (OSError,NotImplementedError):self.skipTest('symlink unavailable')
   self.m['search']['captures'][0]['path']='link.html'
   with self.assertRaises(ValueError):self.load()
 def test_bounded_read(self):
  from retrieval_cli import bounded_bytes
  with self.assertRaises(ValueError):bounded_bytes(self.p/'cap.html',1)

 def test_overflow_number(self):
  path=self.p/'manifest.json';path.write_text('{"session":1e309}')
  with self.assertRaisesRegex(ValueError,'non-finite JSON number'):load_manifest(path)
 def test_subprocess_and_stale_file(self):
  import subprocess,sys
  path=self.p/'manifest.json';path.write_text(json.dumps(self.m))
  cli=Path(__file__).with_name('retrieval_cli.py').resolve()
  def invoke(*args):
   return subprocess.run([sys.executable,str(cli),*map(str,args)],capture_output=True,text=True,timeout=15)
  a=invoke('search',path);self.assertEqual(a.returncode,0,a.stderr)
  out=json.loads(a.stdout);self.assertEqual(out['status'],'EVIDENCE_REVIEW_REQUIRED')
  sel=out['selection_template'];sel['items']=[dict(out['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')]
  j=self.p/'judgment.json';j.write_text(json.dumps({'selection':sel,'preconditions':None,'draft_review':None}))
  b=invoke('review',path,'--judgment',j);self.assertEqual(b.returncode,0,b.stderr)
  self.assertEqual(json.loads(b.stdout)['status'],'PRECONDITION_REVIEW_REQUIRED')
  self.assertFalse(json.loads(b.stdout)['answer_approved'])
  with (self.p/'cap.html').open('ab') as f:f.write(b' ')
  stale=invoke('review',path,'--judgment',j);self.assertNotEqual(stale.returncode,0)
  self.assertIn('stale or unbound retrieval trace',stale.stderr);self.assertEqual(stale.stdout,'')
 def test_subprocess_invalid_input(self):
  import subprocess,sys
  path=self.p/'invalid.json';path.write_text('{"session":1e309}')
  cli=Path(__file__).with_name('retrieval_cli.py').resolve()
  r=subprocess.run([sys.executable,str(cli),'search',str(path)],capture_output=True,text=True,timeout=15)
  self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,'')
  self.assertIn('invalid retrieval CLI input: non-finite JSON number',r.stderr)
