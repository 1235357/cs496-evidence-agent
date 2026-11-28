import unittest
from compare import CASES,ARMS,prompt,finish_reason
class Compare(unittest.TestCase):
 def test_same_question(self):
  for c in CASES:
   self.assertTrue(all(c['question'] in prompt(c,a) for a in ARMS))
   self.assertNotIn(c['evidence'],prompt(c,'direct'))
   self.assertIn(c['evidence'],prompt(c,'retrieval'))
   self.assertTrue(prompt(c,'gated').startswith(prompt(c,'retrieval')))
 def test_finish_reason(self):
  self.assertEqual(finish_reason([7,2],[2,3],2),'EOS')
  self.assertEqual(finish_reason([7,8],[2,3],2),'TOKEN_LIMIT')
  self.assertEqual(finish_reason([7],[2,3],2),'OTHER_STOP')
 def test_development_only(self):
  self.assertTrue(all(c['split']=='development' and c['exposure']=='seen' for c in CASES))
  self.assertGreaterEqual(len(CASES),5)
 def test_ids(self): self.assertEqual(len({c['id'] for c in CASES}),len(CASES))
if __name__=='__main__':unittest.main()
