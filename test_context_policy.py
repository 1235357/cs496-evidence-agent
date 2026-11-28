import unittest
from context_policy import PlatformContext,route
class ContextPolicyTests(unittest.TestCase):
 def test_unknown(self): self.assertEqual(route(PlatformContext(None,'15.0')),'CLARIFY_PRODUCT_VERSION')
 def test_missing_evidence(self): self.assertEqual(route(PlatformContext('15.0',None)),'MISSING_VERSIONED_EVIDENCE')
 def test_mismatch(self): self.assertEqual(route(PlatformContext('14.0','15.0')),'VERSION_MISMATCH')
 def test_android13(self): self.assertEqual(route(PlatformContext('5.21','5.21',13,14)),'DOCUMENTED_PREREQUISITE_NOT_MET')
 def test_android_unknown(self): self.assertEqual(route(PlatformContext('5.21','5.21',None,14)),'CLARIFY_PLATFORM')
 def test_android14_is_not_certified(self): self.assertEqual(route(PlatformContext('5.21','5.21',14,14)),'CANDIDATE_REVIEW_REQUIRED')
 def test_runtime_failure(self): self.assertEqual(route(PlatformContext('6.8','6.8',runtime_failure=True)),'ENGINEERING_REVIEW_REQUIRED')
if __name__=='__main__': unittest.main()
