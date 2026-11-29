import unittest
from copy import deepcopy
from scope_handoff import build,verify
from retrieval_cli import candidates
from review_selection import compose
import test_retrieval_cli as fixture

class Handoff(unittest.TestCase):
 def setUp(self):
  self.f=fixture.RetrievalCLI();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def inputs(self,purpose='DOCUMENT_FACT',installed=None,target=None):
  s,si=self.f.load();s['review']['task'].update(intent=purpose,installed_release=installed,target_release=target,release_mapping=None)
  return s,si
 def selected(self,s,si):
  t=candidates(s,si)['selection_template'];return compose(s,si,trace=t['trace_sha256'],scope_trace=t['scope_review_sha256'],selectors=['original:1'],assert_relevance=True)
 def test_document(self):
  s,si=self.inputs();j=self.selected(s,si);h=build(s,si,j);self.assertEqual(h['legacy_projection']['kind'],'unknown');self.assertEqual(h['reviewed_purpose'],'DOCUMENT_FACT');self.assertTrue(verify(h,s,si,j));self.assertFalse(h['source_applicability_reviewed'])
 def test_runtime_planning(self):
  for purpose,installed,target,kind in [('RUNTIME','12',None,'runtime'),('PLANNING',None,'14','planning'),('PLANNING','12','14','unknown'),('RUNTIME','12','14','unknown')]:
   s,si=self.inputs(purpose,installed,target);h=build(s,si);self.assertEqual(h['legacy_projection']['kind'],kind);self.assertEqual(h['scope_review']['task']['installed_release'],installed);self.assertEqual(h['scope_review']['task']['target_release'],target);self.assertFalse(h['upstream_compatibility_verified'])
 def test_tamper(self):
  s,si=self.inputs();j=self.selected(s,si);h=build(s,si,j)
  for k,v in [('schema','v2'),('answer_approved',True),('answer_approved',0),('reviewed_purpose','RUNTIME'),('upstream_compatibility_verified',True)]:
   altered=deepcopy(h);altered[k]=v
   with self.assertRaises(ValueError):verify(altered,s,si,j)
  for k in ['anchor','text_sha256','capture_blob']:
   altered=deepcopy(j);altered['selection']['items'][0][k]='bad'
   with self.assertRaises(ValueError):build(s,si,altered)
 def test_conflict(self):
  s,si=self.inputs();j=self.selected(s,si);s['conflict']=True
  self.assertEqual(build(s,si)['legacy_projection']['disposition'],'BLOCKED_CONFLICT')
  with self.assertRaises(ValueError):build(s,si,j)
 def test_missing_review(self):
  s,si=self.inputs();j=self.selected(s,si);s['review']=None
  self.assertIsNone(build(s,si)['reviewed_purpose'])
  with self.assertRaises(ValueError):build(s,si,j)
 def test_stale_scope(self):
  s,si=self.inputs();j=self.selected(s,si);s['review']['task']['operation']='changed'
  with self.assertRaises(ValueError):build(s,si,j)
 def test_missing_edition_candidate(self):
  s,si=self.inputs();s['review']['task']['document_edition']=None
  h=build(s,si);self.assertEqual(h['source_status'],'CLARIFY_DOCUMENT_EDITION');self.assertIsNotNone(h['candidate_sha256']);self.assertTrue(verify(h,s,si))
 def test_candidate_change(self):
  s,si=self.inputs();h=build(s,si);changed=deepcopy(si);changed['limit']=1
  with self.assertRaises(ValueError):verify(h,s,changed)
 def test_uncertain(self):
  s,si=self.inputs('UNCERTAIN');h=build(s,si);self.assertEqual(h['source_status'],'SCOPE_CLARIFICATION_REQUIRED');self.assertEqual(h['reviewed_purpose'],'UNCERTAIN');self.assertEqual(h['legacy_projection']['kind'],'unknown')
 def test_uncertain_projection_never_leaks_unvalidated_edition(self):
  s,si=self.inputs('UNCERTAIN');s['review']['task']['document_edition']={'malformed':True};h=build(s,si);self.assertIsNone(h['legacy_projection']['version']);self.assertEqual(h['scope_review']['task']['document_edition'],{'malformed':True})
 def test_extra_session_field(self):
  s,si=self.inputs();s['evidence']=[]
  with self.assertRaises(ValueError):build(s,si)
 def test_cli_null_judgment(self):
  import subprocess,sys
  from pathlib import Path
  self.f.load();path=self.f.p/'null.json';path.write_text('null')
  for mode in ('build','verify'):
   args=[sys.executable,str(Path(__file__).with_name('scope_handoff.py')),mode,str(self.f.p/'manifest.json'),'--judgment',str(path)]
   if mode=='verify':args+=['--handoff',str(path)]
   a=subprocess.run(args,capture_output=True,timeout=15)
   self.assertNotEqual(a.returncode,0);self.assertEqual(a.stdout,b'');self.assertIn(b'explicit judgment object',a.stderr)
if __name__=='__main__':unittest.main()
