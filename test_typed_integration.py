import unittest,copy,tempfile,threading
from pathlib import Path
from http.server import HTTPServer
from api_workbench import record,verify
from api_agent import Provider
from test_api_workbench_loopback import Handler
import test_retrieval_review as fixtures
from support_entry import run
class TypedIntegration(unittest.TestCase):
    def setup_case(self,reported):
        f=fixtures.RetrievalReview();f.setUp();self.addCleanup(f.doCleanups)
        # Bind fixture question and scope by using reviewed generic field, not installed release.
        sel=f.review['items'][0];t=f.s['review']['task']
        rule={'product':t['product'],'version':t['document_edition'],'operation':t['operation'],'url':sel['url'],'excerpt_sha256':sel['text_sha256'],'review':'CALLER_REVIEW_ASSERTED','state_key':'framework','kind':'VERSION_AT_LEAST','expected':'15.0.90'}
        j={'selection':f.review,'preconditions':{'mode':'CHECK_TYPED_RULES','review':'CALLER_ASSERTED','requirements':[rule],'state':{'framework':reported}},'draft_review':None}
        return f,j
    def run_case(self,reported,expect,calls):
        f,j=self.setup_case(reported)
        with HTTPServer(('127.0.0.1',0),Handler) as server,tempfile.TemporaryDirectory() as d:
            server.requests=[]
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                out=Path(d)/'run';r=record(f.s,f.r,j,None,Provider('http://127.0.0.1:'+str(server.server_port)+'/v1','fixture-model'),out)
                self.assertEqual(r['status'],expect);self.assertEqual(verify(out),r);self.assertEqual(len(server.requests),calls)
                self.assertFalse(r['answer_approved'])
                if calls:self.assertIn('Caller-reviewed prerequisite comparisons',server.requests[0]['messages'][1]['content'])
            finally:server.shutdown();thread.join()
    def test_patch_block(self):self.run_case('15.0.9','DOCUMENTED_PRECONDITION_NOT_MET',0)
    def test_width_unknown(self):self.run_case('15.0','CLARIFY_PRECONDITION_STATE',0)
    def test_met(self):self.run_case('15.0.90','URL_BOUND_REVIEW_REQUIRED',1)
    def test_wrong_source(self):
        from api_workbench import plan
        f,j=self.setup_case('15.0.90');j['preconditions']['requirements'][0]['excerpt_sha256']='0'*64
        with self.assertRaises(ValueError):plan(f.s,f.r,j)
    def test_scope_mismatch(self):
        from api_workbench import plan
        f,j=self.setup_case('15.0.90')
        j['preconditions']['requirements'][0]['state_key']='installed_release'
        j['preconditions']['state']={'installed_release':'15.0.90'}
        with self.assertRaises(ValueError):plan(f.s,f.r,j)
if __name__=='__main__':unittest.main()
