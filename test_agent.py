import unittest
from agent import *
class TestAgent(unittest.TestCase):
    def setUp(self):
        self.r=Reference('1','Example','2.0','read','https://example.org/guide','Authored fixture')
    def q(self,v): return Question('Q','G','Example',v,'read','How do I read?')
    def test_exact(self):
        got=make_packet(self.q('2.0'),[self.r]); self.assertEqual(got['status'],'REVIEW_REQUIRED');self.assertFalse(got['answer_approved'])
    def test_wrong(self): self.assertEqual(make_packet(self.q('1.0'),[self.r])['status'],'INSUFFICIENT_EVIDENCE')
    def test_unknown(self): self.assertEqual(make_packet(self.q(None),[self.r])['status'],'CLARIFY_VERSION')
    def test_duplicate(self):
        x={'product':'Example','version':'2.0','operation':'read','barrier':'missing prerequisite','group_id':'G','review_status':'CONFIRMED_DOCUMENTATION_BARRIER'}
        self.assertEqual(writer_groups([x,x])[0]['independent_groups'],1)
        self.assertEqual(writer_groups([x,{**x,'group_id':'G2'}])[0]['status'],'REVIEW_REQUIRED')
    def test_missing_source(self): self.assertEqual(make_packet(self.q('2.0'),[])['status'],'INSUFFICIENT_EVIDENCE')
    def test_version_groups(self):
        x={'product':'Example','version':'2.0','operation':'read','barrier':'missing','group_id':'G','review_status':'CONFIRMED_DOCUMENTATION_BARRIER'}
        self.assertEqual(len(writer_groups([x,{**x,'version':'1.0','group_id':'G2'}])),2)
    def test_unconfirmed(self): self.assertEqual(writer_groups([{'review_status':'CANDIDATE'}]),[])
if __name__=='__main__': unittest.main()
