import unittest
from dataclasses import replace
from release_policy import ReleaseContext,Introduction,decide_release
from evidence_intake import Excerpt,digest
class ReleaseTests(unittest.TestCase):
    def setUp(self):
        text='Synthetic release introduction statement.'
        self.e=Excerpt('fixture','15.0','export','https://techdocs.zebra.com/fixture/15-0/about/',text,digest(text),'CALLER_REVIEW_ASSERTED')
        self.o=Introduction(self.e,'15.0.14','CALLER_ASSERTED')
        self.c=ReleaseContext('fixture','15.0','15.0.2','export')
    def reason(self,c,o):
        r=decide_release(c,o);self.assertFalse(r['answer_approved']);return r['reason']
    def test_build_before_and_after(self):
        self.assertEqual(self.reason(self.c,[self.o]),'CANDIDATE_BEFORE_ASSERTED_INTRODUCTION')
        for v in ('15.0.14','15.0.100'):
            self.assertEqual(self.reason(replace(self.c,installed_build=v),[self.o]),'CANDIDATE_AT_OR_AFTER_ASSERTED_INTRODUCTION_NOT_FULL_COMPATIBILITY')
    def test_unknown_build(self):
        for v in (None,'15.0','15.0.x','15.0.014'):
            self.assertEqual(self.reason(replace(self.c,installed_build=v),[self.o]),'CLARIFY_INSTALLED_BUILD')
    def test_scope(self):
        self.assertEqual(self.reason(replace(self.c,installed_build='14.3.4'),[self.o]),'SERIES_BUILD_MISMATCH')
        self.assertEqual(self.reason(replace(self.c,operation='other'),[self.o]),'RETRIEVE_RELEASE_EVIDENCE')
    def test_platform(self):
        o=replace(self.o,platform_major=14)
        self.assertEqual(self.reason(self.c,[o]),'CLARIFY_PLATFORM')
        self.assertEqual(self.reason(replace(self.c,platform_major=13),[o]),'RETRIEVE_RELEASE_EVIDENCE')
        self.assertEqual(self.reason(replace(self.c,platform_major=14),[o]),'CANDIDATE_BEFORE_ASSERTED_INTRODUCTION')
    def test_conflicts(self):
        self.assertEqual(self.reason(self.c,[self.o,replace(self.o,first_build='15.0.28')]),'CONFLICTING_RELEASE_OBSERVATIONS')
    def test_invalid_observation(self):
        for ob in (replace(self.o,first_build='14.3.4'),replace(self.o,mapping_status='UNKNOWN'),replace(self.o,evidence=replace(self.e,excerpt='tampered'))):
            self.assertEqual(self.reason(self.c,[ob]),'RETRIEVE_RELEASE_EVIDENCE')

    def test_invalid_context_and_large_build(self):
        for platform in (True,14.0,-1,'14'):
            with self.assertRaises(ValueError):decide_release(replace(self.c,platform_major=platform),[self.o])
        self.assertEqual(self.reason(replace(self.c,installed_build='15.0.'+'9'*5000),[self.o]),'CLARIFY_INSTALLED_BUILD')
