import unittest
from paired_eval import CONDITIONS,QUESTION,prompt,parse,gate
class PairedTests(unittest.TestCase):
    def test_question_and_policy_fixed(self):
        texts=[prompt(v,e) for _,v,e in CONDITIONS]
        self.assertEqual(len(set(texts)),4)
        self.assertTrue(all(QUESTION in s and 'Choose one action:' in s for s in texts))
        self.assertTrue(all(n not in s for (n,_,_),s in zip(CONDITIONS,texts)))
    def test_gate(self):
        draft={'action':'ANSWER','explanation':'candidate only'}
        self.assertEqual(gate('5.21','5.20',draft),'RETRIEVE_MORE')
        self.assertEqual(gate('5.21',None,draft),'RETRIEVE_MORE')
        self.assertEqual(gate(None,'5.21',draft),'CLARIFY')
        self.assertEqual(gate('5.21','5.21',draft),'ANSWER')
    def test_parse(self):
        self.assertEqual(parse('{"action":"ANSWER","explanation":"x"}')['action'],'ANSWER')
        for x in ('bad','[]','{"action":"made up","explanation":"x"}','{"action":"ANSWER"}'):
            self.assertEqual(parse(x)['action'],'INVALID_FORMAT')
        self.assertEqual(gate('5.21','5.21',parse('bad')),'ESCALATE')

    def test_exact_fence_only(self):
        self.assertEqual(parse('```json\n{"action":"CLARIFY","explanation":"need evidence"}\n```')['action'],'CLARIFY')
        for value in ('prefix ```json\n{"action":"ANSWER","explanation":"x"}\n```',
                      '```json\n{"action":"ANSWER","explanation":"x"}\n``` suffix',
                      '{"action":"ANSWER","action":"CLARIFY","explanation":"x"}',
                      '{"action":"ANSWER","explanation":"x","approval":true}',
                      '{"action":"ANSWER","explanation":" "}',None):
            self.assertEqual(parse(value)['action'],'INVALID_FORMAT')
