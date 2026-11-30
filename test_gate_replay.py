import unittest
from gate_replay import replay
class GateReplay(unittest.TestCase):
    def test_cases(self):
        r=dict(case_id='dev-unknown-version',arm='direct',status='COMPLETE',finish_reason='EOS',answer='Unsupported')
        self.assertEqual(replay(r)['status'],'CLARIFY_VERSION')
        r['case_id']='dev-scanner-example';self.assertEqual(replay(r)['status'],'NO_CONFIGURED_GATE')
        r['finish_reason']='TOKEN_LIMIT';self.assertEqual(replay(r)['status'],'INCOMPLETE_MODEL_OUTPUT')
        self.assertFalse(replay(r)['answer_approved'])
        r['status']='FAILED';self.assertEqual(replay(r)['status'],'FAILED')
        r.update(status='COMPLETE',finish_reason='EOS',answer=' ');self.assertEqual(replay(r)['status'],'INVALID_MODEL_RECORD')
        r.update(arm='bogus');self.assertEqual(replay(r)['status'],'INVALID_MODEL_RECORD')
if __name__=='__main__':unittest.main()
