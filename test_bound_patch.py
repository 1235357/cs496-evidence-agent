import json,unittest
from pathlib import Path
from case_workbench import json_bytes
from candidate_patch import recompute,judgment_template,write_patch,verify_patch
from writer_intake import write_report
from test_writer_intake import WriterIntake
class BoundPatch(unittest.TestCase):
    def setUp(self):
        self.f=WriterIntake();self.f.setUp();self.addCleanup(self.f.doCleanups)
        p=self.p=self.f.f.p
        e=p/'e.json';j=p/'j.json'
        e.write_bytes(json_bytes(self.f.e));j.write_bytes(json_bytes(self.f.j))
        self.a=(p/'manifest.json',e,None,j)
        self.writer=p/'writer';write_report([self.a],self.writer)
        self.a=(*self.a,self.writer)
        r,_,c,d=recompute(*self.a)
        self.j=judgment_template(r,c,d,'REPLACE_PARAGRAPH','Example edition details.')
        self.j['review']='CALLER_REVIEW_ASSERTED'
        self.pj=p/'patch.json'
    def run_patch(self):
        self.pj.write_bytes(json_bytes(self.j))
        return write_patch(*self.a,self.pj,self.p/'patch')
    def test_real_handoff_binding(self):
        a=self.run_patch();self.assertEqual(a['stage'],'bound-writer-patch')
        self.assertIn(b'Candidate cross-reference',(self.p/'patch/clean.source.txt').read_bytes())
        self.assertFalse(a['publication_approved'])
    def test_missing_review(self):
        self.j['review']=None
        with self.assertRaises(ValueError):self.run_patch()
    def test_candidate_mismatch(self):
        self.j['candidate_sha256']='0'*64
        with self.assertRaises(ValueError):self.run_patch()
    def test_target_mismatch(self):
        self.j['expected_text']='Other'
        with self.assertRaises(ValueError):self.run_patch()
    def test_writer_receipt_integrity(self):
        (self.writer/'COMPLETE.json').write_text('{}')
        with self.assertRaises(ValueError):self.run_patch()
    def test_render_correspondence(self):
        (self.writer/'writer-candidates.html').write_text('different view')
        with self.assertRaises(ValueError):self.run_patch()
    def test_original_recompute(self):
        p=self.a[3];j=json.loads(p.read_text());j['rationale']='Different reviewed rationale';p.write_bytes(json_bytes(j))
        with self.assertRaises(ValueError):self.run_patch()
    def test_verify_recomputation(self):
        r=self.run_patch();self.assertEqual(verify_patch(*self.a,self.pj,self.p/'patch'),r)
    def test_verify_contains_all_outputs(self):
        self.run_patch()
        (self.p/'patch/clean.source.txt').write_text('not the review')
        with self.assertRaises(ValueError):verify_patch(*self.a,self.pj,self.p/'patch')
    def test_cli_template_not_approved(self):
        import os,subprocess,sys
        cmd=[sys.executable,str(Path(__file__).with_name('candidate_patch.py')),'template',str(self.a[0]),'--evidence-judgment',str(self.a[1]),'--editorial-judgment',str(self.a[3]),'--writer-directory',str(self.writer),'--operation','REPLACE_PARAGRAPH','--expected-text','Example edition details.','--output',str(self.pj)]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=15)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIsNone(json.loads(self.pj.read_text())['review'])
if __name__=='__main__':unittest.main()
