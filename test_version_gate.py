import unittest
from version_gate import *
class Gate(unittest.TestCase):
 def test_unknown_even_when_draft_asserts(self):
  self.assertEqual(disposition(CASES['dev-unknown-version'],'You upgraded to 15.0')['status'],'CLARIFY_VERSION')
 def test_missing_operation(self):
  self.assertEqual(disposition(CASES['dev-dw-trigger'],'Request a scan')['status'],'MISSING_REQUIRED_OPERATION')
 def test_missing_citation(self):
  self.assertEqual(disposition(CASES['dev-dw-trigger'],'START_SCANNING')['status'],'MISSING_SOURCE_CITATION')
 def test_review_not_approval(self):
  c=CASES['dev-dw-trigger']; got=disposition(c,'START_SCANNING '+c.source_url); self.assertEqual(got['status'],'CANDIDATE_REVIEW_REQUIRED');self.assertFalse(got['answer_approved'])
 def test_wrong_edition(self):
  self.assertEqual(disposition(Case('x','14.0','15.0','https://example.org','A'),'A')['status'],'VERSION_MISMATCH')
if __name__=='__main__':unittest.main()
