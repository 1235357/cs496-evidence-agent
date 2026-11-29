import unittest,json
from structured_intake import run,sha
Q='Question'; E='[S1] Example'; U='https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/'
def record(draft=None,finish='EOS'):
    return {'question_sha256':sha(Q),'evidence_sha256':sha(E),'draft':draft or json.dumps({'answer':'An example is shown.','unknown':'Exact version unknown.','sources':['S1'],'action':'CLARIFY'}),'finish_reason':finish,'answer_approved':False}
class Tests(unittest.TestCase):
    def test_projection(self):
        r=run(record(),Q,E,{'S1':U})
        self.assertEqual(json.loads(r['projection'])['sources'],[U])
        self.assertFalse(r['answer_approved'])
        self.assertFalse(r['semantic_entailment_verified'])
    def test_fenced(self):
        r=run(record('~~'+record()['draft']),Q,E,{'S1':U})
        self.assertIsNone(r['projection'])
    def test_truncated(self):
        self.assertIsNone(run(record(finish='TOKEN_LIMIT'),Q,E,{'S1':U})['projection'])
    def test_mutated(self):
        with self.assertRaises(ValueError): run(record(),Q,E+'x',{'S1':U})
    def test_wrong_label(self):
        with self.assertRaises(ValueError): run(record(),Q,E,{'S2':U})
    def test_wrong_origin(self):
        with self.assertRaises(ValueError): run(record(),Q,E,{'S1':'https://evil.example/setup'})
    def test_credentials(self):
        with self.assertRaises(ValueError): run(record(),Q,E,{'S1':'https://x@techdocs.zebra.com/setup'})
    def test_unbound_citation(self):
        d=json.loads(record()['draft']);d['sources']=['S2']
        self.assertIsNone(run(record(json.dumps(d)),Q,E,{'S1':U})['projection'])
    def test_unused_binding_changes_trace(self):
        e=E+' [S2] Next'; r=record();r['evidence_sha256']=sha(e)
        a=run(r,Q,e,{'S1':U,'S2':U+'next'})
        b=run(r,Q,e,{'S1':U,'S2':U+'other'})
        self.assertNotEqual(a['trace_sha256'],b['trace_sha256'])
        self.assertEqual(a['projection_sha256'],b['projection_sha256'])
    def test_rejected_binding_changes_trace(self):
        a=run(record(finish='TOKEN_LIMIT'),Q,E,{'S1':U})
        b=run(record(finish='TOKEN_LIMIT'),Q,E,{'S1':U+'other'})
        self.assertNotEqual(a['trace_sha256'],b['trace_sha256'])
    def test_deterministic_and_distinct_hashes(self):
        a=run(record(),Q,E,{'S1':U});b=run(record(),Q,E,{'S1':U})
        self.assertEqual(a,b)
        self.assertNotEqual(a['raw_draft_sha256'],a['projection_sha256'])
    def test_duplicate_json_keys(self):
        self.assertIsNone(run(record('{"answer":"yes","answer":"no","unknown":"unknown","sources":["S1"],"action":"ANSWER"}'),Q,E,{'S1':U})['projection'])
    def test_noncanonical_urls(self):
        for url in ('https://TECHDOCS.ZEBRA.COM/a','https://techdocs.zebra.com/a\n', 'https://techdocs.zebra.com/a/../b','https://techdocs.zebra.com:443/a','https://techdocs.zebra.com/a?b=1','https://techdocs.zebra.com/a%2Fb'):
            with self.subTest(url=url),self.assertRaises(ValueError):run(record(),Q,E,{'S1':url})
    def test_preapproved_rejected(self):
        r=record();r['answer_approved']=True
        with self.assertRaises(ValueError):run(r,Q,E,{'S1':U})
if __name__=='__main__':unittest.main()
