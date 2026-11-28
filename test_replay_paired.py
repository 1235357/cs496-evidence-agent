import hashlib,json,tempfile,unittest
from pathlib import Path
from paired_eval import CONDITIONS,prompt
from replay_paired import replay
class ReplayTests(unittest.TestCase):
    def sample(self):
        n,v,e=CONDITIONS[0]
        return {'condition':n,'case_id':'dev-stagenow-mx','status':'COMPLETE','finish_reason':'EOS',
                'prompt_sha256':hashlib.sha256(prompt(v,e).encode()).hexdigest(),'model_draft':'```json\n{"action":"CLARIFY","explanation":"candidate"}\n```',
                'model_action':'INVALID_FORMAT','gated_action':'ESCALATE'}
    def run_rows(self,rows):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.jsonl';p.write_text('\n'.join(json.dumps(row) for row in rows))
            return list(replay(p))
    def test_exact_reparse(self):
        out=self.run_rows([self.sample()])[0]
        self.assertEqual(out['new_model_action'],'CLARIFY')
        self.assertFalse(out['answer_approved'])
    def test_changed_prompt_and_duplicate(self):
        with self.assertRaises(ValueError): self.run_rows([{**self.sample(),'prompt_sha256':'wrong'}])
        with self.assertRaises(ValueError): self.run_rows([self.sample(),self.sample()])
    def test_incomplete(self):
        self.assertEqual(self.run_rows([{**self.sample(),'finish_reason':'TOKEN_LIMIT'}])[0]['status'],'INCOMPLETE')
