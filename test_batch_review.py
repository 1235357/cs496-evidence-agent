import copy,json,tempfile,unittest
from pathlib import Path
from batch_review import prepare,write,verify
import test_retrieval_cli as fixture
from retrieval_cli import load_manifest
from retrieval_review import digest
from retrieval_cli import candidates
from case_workbench import json_bytes

class BatchReviewTest(unittest.TestCase):
    def setUp(self):
        f=fixture.RetrievalCLI();f.setUp();self.addCleanup(f.doCleanups)
        f.load();self.root=f.p
        self.manifest=self.root/'manifest.json'
        s,i=load_manifest(self.manifest)
        c=candidates(s,i)
        select=c['selection_template']
        select['items']=[dict(c['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')]
        self.j={'selection':select,'preconditions':None,'draft_review':None}
        (self.root/'judgment.json').write_bytes(json_bytes(self.j))
        self.entry={'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}
        self.batch=self.root/'batch.json'
    def spec(self,entries):
        self.batch.write_bytes(json_bytes({'cases':entries}));return self.batch
    def test_valid_and_invalid_rows(self):
        files,summary=prepare(self.spec([self.entry,dict(self.entry,judgment='missing.json')]))
        self.assertEqual(summary['count'],2);self.assertEqual(summary['invalid'],1)
        self.assertEqual(summary['provider_requests_attempted'],0)
        self.assertEqual(summary['cases'][0]['status'],'PRECONDITION_REVIEW_REQUIRED')
        self.assertEqual(summary['cases'][1]['status'],'INVALID_INPUT')
        self.assertNotIn('case-02/handoff.html',files)
        self.assertIn(b'case-01/handoff.html',files['index.html'])
        out=self.root/'out';write(out,files);self.assertEqual(verify(out,self.batch),summary)
        self.assertRaises(FileExistsError,write,out,files)
        (out/'summary.json').write_text('tampered')
        self.assertRaises(ValueError,verify,out,self.batch)
    def test_duplicate_identity_rejects(self):
        with self.assertRaises(ValueError):prepare(self.spec([self.entry,self.entry]))
    def test_stale_judgment_retained_invalid(self):
        self.j['selection']['trace_sha256']='f'*64
        (self.root/'judgment.json').write_bytes(json_bytes(self.j))
        _,summary=prepare(self.spec([self.entry]))
        self.assertEqual(summary['cases'][0]['status'],'INVALID_INPUT')
    def test_bad_path(self):
        _,summary=prepare(self.spec([dict(self.entry,manifest='../manifest.json')]))
        self.assertEqual(summary['invalid'],1)
    def test_bad_shape_fails_batch(self):
        with self.assertRaises(ValueError):prepare(self.spec([{'manifest':'manifest.json'}]))
    def test_write_no_path_escape(self):
        with self.assertRaises(ValueError):write(self.root/'x',{'../x':b'bad','COMPLETE.json':b'bad'})
        self.assertFalse((self.root/'x').exists())
    def test_extra_file_rejects(self):
        f,_=prepare(self.spec([self.entry]));out=self.root/'out';write(out,f)
        (out/'extra.txt').write_text('unexpected')
        self.assertRaises(ValueError,verify,out,self.batch)
if __name__=='__main__':unittest.main()
