import unittest
from compare import CASES,ARMS,prompt
class Compare(unittest.TestCase):
 def test_same_question(self):
  for c in CASES:
   self.assertTrue(all(c['question'] in prompt(c,a) for a in ARMS))
   self.assertNotIn(c['evidence'],prompt(c,'direct'))
   self.assertIn(c['evidence'],prompt(c,'retrieval'))
   self.assertTrue(prompt(c,'gated').startswith(prompt(c,'retrieval')))
 def test_ids(self): self.assertEqual(len({c['id'] for c in CASES}),len(CASES))
if __name__=='__main__':unittest.main()
