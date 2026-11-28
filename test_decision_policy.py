import unittest
from dataclasses import replace
from decision_policy import Context,MinimumObservation,decide
from evidence_intake import Excerpt,digest
class DecisionPolicyTests(unittest.TestCase):
    def setUp(self):
        txt='Synthetic minimum requirement description.'
        self.e=Excerpt('fixture','5.21','staging','https://techdocs.zebra.com/fixture/5-21/about/',txt,digest(txt),'CALLER_REVIEW_ASSERTED')
        self.obs=MinimumObservation(self.e,14,'CALLER_ASSERTED')
        self.c=Context('fixture','5.21','staging',13)
    def test_false_clarification(self):
        r=decide(self.c,[self.obs])
        self.assertEqual(r['reason'],'CALLER_ASSERTED_MINIMUM_NOT_MET')
        self.assertFalse(r['answer_approved'])
        self.assertFalse(r['mapping_independently_verified'])
    def test_not_full_compatibility(self):
        r=decide(replace(self.c,platform_major=14),[self.obs])
        self.assertEqual(r['reason'],'CALLER_ASSERTED_MINIMUM_MET_NOT_FULL_COMPATIBILITY')
    def test_missing(self):
        self.assertEqual(decide(self.c,[])['status'],'RETRIEVE_MORE')
        self.assertEqual(decide(replace(self.c,version=None),[self.obs])['status'],'CLARIFY')
        self.assertEqual(decide(replace(self.c,platform_major=None),[self.obs])['status'],'CLARIFY')
    def test_context_mismatch(self):
        for c in (replace(self.c,operation='other'),replace(self.c,version='5.20'),replace(self.c,product='other')):
            self.assertEqual(decide(c,[self.obs])['status'],'RETRIEVE_MORE')
    def test_conflict_and_invalid(self):
        self.assertEqual(decide(self.c,[self.obs,replace(self.obs,minimum_major=15)])['status'],'ESCALATE')
        for o in (replace(self.obs,minimum_major=0),replace(self.obs,mapping_status='UNKNOWN'),
                  replace(self.obs,evidence=replace(self.e,excerpt='changed'))):
            self.assertEqual(decide(self.c,[o])['status'],'RETRIEVE_MORE')
