import hashlib,json,tempfile,unittest
from pathlib import Path
from copy import deepcopy
from case_workbench import prepare,write_bundle
from retrieval_cli import candidates
import test_retrieval_cli as fixture

class Workbench(unittest.TestCase):
 def setUp(self):
  self.f=fixture.RetrievalCLI();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def selection(self,s,i):
  c=candidates(s,i);j=c['selection_template'];j['items']=[dict(c['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')];return {'selection':j,'preconditions':None,'draft_review':None}
 def test_inspect_and_review(self):
  s,i=self.f.load();s['prediction']=None;b=deepcopy(s);f,state=prepare('inspect',s,i);self.assertEqual(state,'EVIDENCE_REVIEW_REQUIRED'); self.assertIn(b'NOT_RUN',f['review.html']);self.assertEqual(set(f),{'candidates.json','role-candidates.json','review.html','role-template.json','selection-template.json','START_HERE.txt'});self.assertEqual(s,b)
  j=self.selection(s,i);f,status=prepare('review',s,i,judgment=j);h=json.loads(f['handoff.json']);self.assertEqual(h['status'],status);self.assertEqual(h['model_inference_status'],'NOT_RUN');self.assertFalse(h['answer_approved']);self.assertGreater(len(h['selected_passages']),0);self.assertEqual(s,b)
 def test_reject_missing_and_stale(self):
  s,i=self.f.load();j=self.selection(s,i);self.assertRaises(ValueError,prepare,'review',s,i);self.assertRaises(ValueError,prepare,'inspect',s,i,judgment=j)
  j['selection']['trace_sha256']='0'*64;self.assertRaises(ValueError,prepare,'review',s,i,judgment=j)
 def test_bundle_exclusive_and_exact(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'new';f={'review.html':b'only text'};r=write_bundle(p,f,stage='inspect',status='pending',input_identity={'case_id':'case'});self.assertEqual(r['files']['review.html']['sha256'],hashlib.sha256(f['review.html']).hexdigest());self.assertEqual(json.loads((p/'COMPLETE.json').read_text()),r)
   self.assertRaises(FileExistsError,write_bundle,p,{'review.html':b'overwrite'},stage='inspect',status='pending',input_identity={'case_id':'case'});self.assertEqual((p/'review.html').read_bytes(),b'only text')
 def test_unsafe_member(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'new';self.assertRaises(ValueError,write_bundle,p,{'../x':b'bad'},stage='inspect',status='pending',input_identity={'case_id':'case'});self.assertFalse(p.exists())

 def test_empty_templates_not_reviewed(self):
  s,i=self.f.load();f,_=prepare('inspect',s,i);self.assertRaises(ValueError,prepare,'review',s,i,judgment=json.loads(f['selection-template.json']));j=self.selection(s,i);self.assertRaises(ValueError,prepare,'review',s,i,judgment=j,role_judgment=json.loads(f['role-template.json']))
  s['review']=None;f,status=prepare('inspect',s,i);self.assertEqual(status,'SCOPE_REVIEW_REQUIRED');self.assertNotIn('selection-template.json',f)
 def test_actual_manifest_byte_hash(self):
  from retrieval_cli import load_manifest
  self.f.load();p=self.f.p/'manifest.json';s,i,h=load_manifest(p,include_manifest_sha256=True);self.assertEqual(h,hashlib.sha256(p.read_bytes()).hexdigest());self.assertEqual((s,i),load_manifest(p))

 def test_cli_invalid_input_and_exclusive(self):
  import subprocess,sys
  from unittest.mock import patch
  s,i=self.f.load();m=self.f.p/'manifest.json';cmd=[sys.executable,str(Path(__file__).with_name('case_workbench.py'))];out=self.f.p/'new-outputs';j=self.f.p/'j.json';j.write_text('null')
  a=subprocess.run(cmd+['review',str(m),'--judgment',str(j),'--output',str(out)],capture_output=True,timeout=15);self.assertNotEqual(a.returncode,0);self.assertFalse(out.exists());self.assertEqual(a.stdout,b'')
  original=json.loads(m.read_text());bad=deepcopy(original);bad['session']['question']=1;m.write_text(json.dumps(bad));a=subprocess.run(cmd+['inspect',str(m),'--output',str(out)],capture_output=True,timeout=15);self.assertNotEqual(a.returncode,0);self.assertNotIn(b'Traceback',a.stderr);self.assertFalse(out.exists());m.write_text(json.dumps(original))
  out.write_text('unchanged');a=subprocess.run(cmd+['inspect',str(m),'--output',str(out)],capture_output=True,timeout=15);self.assertNotEqual(a.returncode,0);self.assertEqual(out.read_text(),'unchanged')
  target=self.f.p/'new-dir';target.mkdir();link=self.f.p/'link-dir'
  try:link.symlink_to(target,target_is_directory=True)
  except OSError:return # Windows symlink privilege may be unavailable
  a=subprocess.run(cmd+['inspect',str(m),'--output',str(link)],capture_output=True,timeout=15);self.assertNotEqual(a.returncode,0);self.assertEqual(list(target.iterdir()),[])
 def test_completion_precomputed_and_partial_failure(self):
  from unittest.mock import patch
  p=self.f.p/'partial';orig=Path.open
  with patch('case_workbench.json_bytes',side_effect=ValueError('invalid receipt')):
   self.assertRaises(ValueError,write_bundle,p,{'a':b'a'},stage='inspect',status='pending',input_identity={});self.assertFalse(p.exists())
  def fail_second(path,*a,**k):
   if path.name=='b':raise OSError('simulated failure')
   return orig(path,*a,**k)
  with patch.object(Path,'open',fail_second):
   self.assertRaises(OSError,write_bundle,p,{'a':b'a','b':b'b'},stage='inspect',status='pending',input_identity={})
  self.assertFalse((p/'COMPLETE.json').exists());self.assertEqual((p/'a').read_bytes(),b'a')
