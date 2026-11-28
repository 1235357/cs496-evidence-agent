import json,unittest
from response_contract import assess_response,SourceRole

class ResponseContract(unittest.TestCase):
    def setUp(self):
        self.roles=[SourceRole('https://example.org/guide','runtime','a','g','13'),
                    SourceRole('https://example.org/faq','runtime','b','g','14')]
        self.response=json.dumps({'answer':'Do not infer the artifact version.','unknown':'Actual runtime','sources':['https://example.org/guide'],'action':'CLARIFY'})
    def test_conflict_never_approval(self):
        result=assess_response(self.response,'EOS',self.roles)
        self.assertFalse(result['answer_approved'])
        self.assertEqual(result['reason'],'CONFLICTING_ROLE_OBSERVATIONS')
        self.assertEqual(result['next_action'],'ESCALATE')
    def test_invalid_observed_format(self):
        result=assess_response('answer: unknown\nsources: []\naction: CLARIFY','EOS',[])
        self.assertEqual(result['reason'],'INVALID_RESPONSE_CONTRACT')
    def test_truncated(self):
        self.assertEqual(assess_response(self.response,'LENGTH_LIMIT',self.roles)['reason'],'GENERATION_INCOMPLETE')
    def test_unbound_source(self):
        self.assertEqual(assess_response(self.response,'EOS',[])['reason'],'INVALID_RESPONSE_CONTRACT')
    def test_unreviewed_candidate(self):
        result=assess_response(self.response,'EOS',self.roles[:1])
        self.assertTrue(result['draft_accepted'])
        self.assertFalse(result['answer_approved'])
    def test_answer_missing_citation(self):
        response=json.dumps({'answer':'Unknown.','unknown':'Runtime','sources':[],'action':'ANSWER'})
        self.assertEqual(assess_response(response,'EOS',[])['reason'],'MISSING_CITATION')
    def test_malformed_role(self):
        for r in [SourceRole('','runtime','a'),SourceRole('https://example.org','runtime','a','g'),SourceRole('https://example.org','runtime','a','g',[]) ]:
            with self.assertRaises(ValueError): assess_response(self.response,'EOS',[r])
        with self.assertRaises(ValueError): assess_response(self.response,'EOS',iter(self.roles))
    def test_repeated_values_and_distinct_groups(self):
        same=SourceRole('https://example.org/faq','runtime','b','g','13')
        other=SourceRole('https://example.org/faq','runtime','b','g2','14')
        for x in (same,other):
            self.assertFalse(assess_response(self.response,'EOS',[self.roles[0],x])['source_conflict'])
    def test_duplicate_json_field(self):
        s='{"answer":"a","answer":"b","unknown":"c","sources":[],"action":"CLARIFY"}'
        self.assertEqual(assess_response(s,'EOS',[])['reason'],'INVALID_RESPONSE_CONTRACT')
