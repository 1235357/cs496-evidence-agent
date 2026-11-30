import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import test_legacy_patch
from case_workbench import json_bytes
from writer_batch import build,write,verify

class WriterBatch(unittest.TestCase):
    def setUp(self):
        fixture=test_legacy_patch.PatchTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        self.d=fixture.d
        self.batch=self.d/'delivery.json'
        self.batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None},{'manifest':'missing.json','judgment':'judgment.json','role_judgment':None}]}))
    def test_delivery_and_verify(self):
        f,r=build(self.batch);self.assertEqual(r['status'],'COMPLETED_WITH_FAILURES')
        self.assertEqual([x['candidate_status'] for x in r['cases']],['EDITORIAL_REVIEW_REQUIRED','NOT_ELIGIBLE'])
        self.assertEqual(r['cases'][1]['review_status'],'INVALID_INPUT')
        with zipfile.ZipFile(io.BytesIO(f['candidate-01.zip'])) as z:self.assertEqual(z.read('review.html'),f['candidate-01.html'])
        self.assertFalse(r['publication_approved']);self.assertEqual(r['provider_requests_attempted'],0)
        out=self.d/'delivery';self.assertEqual(write(self.batch,out),r)
        self.assertEqual(verify(self.batch,out),r)
        self.assertIn(b'<th scope="col">Candidate status</th>',f['index.html'])
        self.assertIn(b'Target documentation section (candidate)',f['index.html'])
        self.assertIn(b'href="candidate-01.html"',f['index.html'])
        self.assertIn(b'href="review/case-01/handoff.html"',f['index.html'])
        self.assertIn('#notes',r['cases'][0]['target_section'])
        self.assertNotIn('target_section',r['cases'][1])
        with self.assertRaises(FileExistsError):write(self.batch,out)
        (out/'candidate-01.html').write_text('changed')
        with self.assertRaises(ValueError):verify(self.batch,out)
    def test_export_failure_visible(self):
        with patch('writer_batch.export',side_effect=ValueError('fixture failure')):f,r=build(self.batch)
        self.assertEqual(r['cases'][0]['candidate_status'],'CANDIDATE_EXPORT_FAILED')
        self.assertNotIn('candidate-01.zip',f)
    def test_extra_member_rejected(self):
        out=self.d/'delivery';write(self.batch,out);(out/'unexpected').mkdir()
        with self.assertRaises(ValueError):verify(self.batch,out)
if __name__=='__main__':unittest.main()
