import unittest,tempfile,json,threading
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
from api_agent import Provider
from api_workbench import record,verify
import test_retrieval_review as fixtures

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        if self.path!='/v1/chat/completions': self.send_error(404);return
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append(data)
        draft=json.dumps(dict(answer='The supplied excerpt describes example edition details.',unknown='Actual runtime remains unknown.',sources=['S1'],action='CLARIFY'))
        body=json.dumps(dict(model=data['model'],choices=[dict(message=dict(role='assistant',content=draft),finish_reason='stop')])).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

class Loopback(unittest.TestCase):
    def test_real_http_reviewed_manifest_to_candidate(self):
        f=fixtures.RetrievalReview();f.setUp()
        j={'selection':f.review,'preconditions':{'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}},'draft_review':None}
        with HTTPServer(('127.0.0.1',0),Handler) as server,tempfile.TemporaryDirectory() as d:
            server.requests=[]
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                out=Path(d)/'run'
                r=record(f.s,f.r,j,None,Provider('http://127.0.0.1:'+str(server.server_port)+'/v1','fixture-model'),out)
                self.assertEqual(r['status'],'URL_BOUND_REVIEW_REQUIRED')
                self.assertFalse(r['answer_approved']);self.assertEqual(verify(out),r);self.assertEqual(len(server.requests),1)
                request=json.loads(server.requests[0]['messages'][1]['content'])
                self.assertIn('Example edition details.',request['evidence'])
                self.assertIn('S1',request['evidence'])
            finally:server.shutdown();thread.join()
if __name__=='__main__':unittest.main()
