import unittest
from dataclasses import replace
from evidence_intake import Excerpt,digest,intake

class IntakeTests(unittest.TestCase):
    def setUp(self):
        s='Synthetic reviewed excerpt: command and decoding are distinct.'
        self.e=Excerpt('datawedge','15.0','scan','https://techdocs.zebra.com/datawedge/15-0/guide/api/scan/',s,digest(s),'CALLER_REVIEW_ASSERTED')
    def go(self, rows, version='15.0', **kwargs):
        return intake('datawedge',version,'scan',rows,**kwargs)
    def test_candidate(self):
        r=self.go([self.e,self.e])
        self.assertEqual(r['disposition'],'CANDIDATE_REVIEW_REQUIRED')
        self.assertEqual(len(r['references']),1)
        self.assertFalse(r['answer_approved'])
        self.assertFalse(r['publisher_authenticity_verified'])
    def test_unknown(self):
        self.assertEqual(self.go([self.e],None)['disposition'],'CLARIFY_PRODUCT_VERSION')
    def test_wrong_docs(self):
        for e in [replace(self.e,version='14.0'),replace(self.e,url=self.e.url.replace('15-0','14-0')),
                  replace(self.e,url=self.e.url.replace('techdocs.zebra.com','techdocs.zebra.com.example.net')),
                  replace(self.e,excerpt='tampered'),replace(self.e,review='QUARANTINED'),
                  replace(self.e,operation='other')]:
            with self.subTest(e=e):
                self.assertEqual(self.go([e])['disposition'],'MISSING_VERSIONED_EVIDENCE')
    def test_prerequisite(self):
        self.assertEqual(self.go([self.e],platform_major=13,minimum_platform_major=14)['disposition'],'CALLER_ASSERTED_PREREQUISITE_NOT_MET')
    def test_runtime(self):
        self.assertEqual(self.go([self.e],runtime_failure=True)['disposition'],'ENGINEERING_REVIEW_REQUIRED')

    def test_missing_and_malformed(self):
        for rows in ([],[None],[replace(self.e,excerpt=None)]):
            self.assertEqual(self.go(rows)['disposition'],'MISSING_VERSIONED_EVIDENCE')
        with self.assertRaises(ValueError):
            self.go([self.e],platform_major='13')
    def test_missing_platform(self):
        self.assertEqual(self.go([self.e],minimum_platform_major=14)['disposition'],'CLARIFY_PLATFORM')
