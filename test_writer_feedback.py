import unittest,json
import test_writer_batch
from writer_batch import write as write_delivery,verify as verify_delivery
from writer_feedback import build,write,verify_feedback
from case_workbench import json_bytes

class WriterFeedback(unittest.TestCase):
    def setUp(self):
        fixture=test_writer_batch.WriterBatch();fixture.setUp();self.addCleanup(fixture.doCleanups)
        self.d=fixture.d;self.batch=fixture.batch;self.delivery=self.d/'delivery'
        write_delivery(self.batch,self.delivery)
        self.args=dict(ordinal=1,decision='REQUEST_CHANGES',reviewer='fixture reviewer',rationale='Clarify the wording',reviewed_at='2026-11-30T12:00:00-06:00')
    def test_asserted_only_and_original_unchanged(self):
        p=self.d/'feedback.json'
        r=write(self.batch,self.delivery,p,**self.args)
        self.assertEqual(r,verify_feedback(self.batch,self.delivery,p))
        self.assertEqual(r['reviewed_at_asserted'],'2026-11-30T18:00:00+00:00')
        self.assertEqual(r['disposition'],'REQUEST_CHANGES')
        self.assertFalse(r['publication_approved']);self.assertFalse(r['reviewer_identity_verified'])
        self.assertEqual(r['candidate_zip_sha256'],verify_delivery(self.batch,self.delivery)['cases'][0]['zip_sha256'])
        with self.assertRaises(FileExistsError):write(self.batch,self.delivery,p,**self.args)
    def test_ineligible_or_invalid_rejected(self):
        for changes in ({'ordinal':2},{'ordinal':True},{'decision':'PENDING'},{'reviewer':''},{'reviewed_at':'2026-11-30T12:00:00'},{'rationale':'x'*2001}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                build(self.batch,self.delivery,**(self.args|changes))
    def test_drift_rejected(self):
        p=self.d/'feedback.json';r=write(self.batch,self.delivery,p,**self.args)
        p.write_bytes(json_bytes(r|{'case_id':'different'}))
        with self.assertRaises(ValueError):verify_feedback(self.batch,self.delivery,p)
        p.write_bytes(json_bytes(r))
        z=self.delivery/'candidate-01.zip';z.write_bytes(z.read_bytes()+b'x')
        with self.assertRaises(ValueError):verify_feedback(self.batch,self.delivery,p)
    def test_separate_immutable_output(self):
        with self.assertRaises(ValueError):
            write(self.batch,self.delivery,self.delivery/'feedback.json',**self.args)
        verify_delivery(self.batch,self.delivery)
if __name__=='__main__':unittest.main()
