import json,threading,unittest,socket
from copy import deepcopy
from dataclasses import replace
from http.server import HTTPServer
from unittest.mock import patch
from api_agent import Provider
from batch_api_workbench import run,verify
from batch_review import prepare,write
from case_workbench import json_bytes
from retrieval_cli import load_manifest,candidates
import test_retrieval_cli as fixture
from test_api_workbench_loopback import Handler

class Reject(Handler):
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']))
        self.server.requests.append('rejected')
        self.send_error(503)

class UnknownTransport(Handler):
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']))
        self.server.requests.append('transport failed')
        self.connection.shutdown(socket.SHUT_RDWR)
        self.connection.close()

class BatchApiTest(unittest.TestCase):
    def setUp(self):
        f=fixture.RetrievalCLI();f.setUp();self.addCleanup(f.doCleanups)
        f.load();self.root=f.p
        self.entries=[]
        for n in range(1,4):
            m=deepcopy(f.m);s=m['session'];s['case_id']=s['review']['case_id']='batch-case-'+str(n)
            mp=self.root/f'm{n}.json';mp.write_bytes(json_bytes(m))
            s,i=load_manifest(mp);c=candidates(s,i);selection=c['selection_template']
            selection['items']=[dict(c['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')]
            j={'selection':selection,'draft_review':None,'preconditions':None if n==2 else {'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}}}
            jp=self.root/f'j{n}.json';jp.write_bytes(json_bytes(j))
            self.entries.append({'manifest':mp.name,'judgment':jp.name,'role_judgment':None})
        self.entries.append({'manifest':'missing.json','judgment':'missing.json','role_judgment':None})
        self.batch=self.root/'batch.json';self.batch.write_bytes(json_bytes({'cases':self.entries}))
        self.offline=self.root/'offline';f,_=prepare(self.batch);write(self.offline,f)
        self.output=self.root/'output'
    def server(self,handler=Handler):
        server=HTTPServer(('127.0.0.1',0),handler);server.requests=[]
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        self.addCleanup(t.join);self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        return server,Provider('http://127.0.0.1:'+str(server.server_port)+'/v1','fixture-model')
    def run_batch(self,p,selected=[1,3],cap=2,**kwargs):
        return run(self.batch,self.offline,p,selected,cap,self.output,assert_provider=True,**kwargs)
    def test_actual_loopback_two_and_blocked(self):
        s,p=self.server();r=self.run_batch(p)
        self.assertEqual(len(s.requests),2)
        self.assertEqual(r['attempt_count'],2)
        self.assertEqual([x['provider_attempted'] for x in r['cases']],[True,False,True,False])
        self.assertEqual(verify(self.output,self.batch,self.offline,p,[1,3],2,assert_provider=True),r)
        self.assertFalse(r['answer_approved'])
        with self.assertRaises(FileExistsError):self.run_batch(p)
        self.assertEqual(len(s.requests),2)
    def test_explicit_thinking_option_bound_in_batch(self):
        s,p=self.server();configured=replace(p,disable_thinking=True);r=self.run_batch(configured,[1],1)
        self.assertEqual(s.requests[0]["chat_template_kwargs"],{"enable_thinking":False})
        self.assertEqual(verify(self.output,self.batch,self.offline,configured,[1],1,assert_provider=True),r)
        with self.assertRaises(ValueError):verify(self.output,self.batch,self.offline,p,[1],1,assert_provider=True)
        self.assertFalse(r["answer_approved"])
    def test_provider_failure_stops_later(self):
        s,p=self.server(Reject);r=self.run_batch(p)
        self.assertEqual(len(s.requests),1)
        self.assertEqual(r['status'],'STOPPED_PROVIDER_FAILURE')
        self.assertEqual(r['cases'][2]['status'],'NOT_ATTEMPTED_AFTER_STOP')
        self.assertEqual(verify(self.output,self.batch,self.offline,p,[1,3],2,assert_provider=True),r)
    def test_unknown_transport_stops_later(self):
        s,p=self.server(UnknownTransport);r=self.run_batch(p)
        self.assertEqual(len(s.requests),1)
        self.assertEqual(r['status'],'STOPPED_PROVIDER_FAILURE')
        self.assertEqual(r['cases'][0]['provider_outcome'],'UNKNOWN_TRANSPORT_OUTCOME')
        self.assertEqual(r['cases'][2]['status'],'NOT_ATTEMPTED_AFTER_STOP')
        self.assertEqual(verify(self.output,self.batch,self.offline,p,[1,3],2,assert_provider=True),r)
    def test_no_eligible_zero_calls(self):
        s,p=self.server()
        self.batch.write_bytes(json_bytes({'cases':[self.entries[1],self.entries[3]]}))
        out=self.root/'blocked-offline';files,_=prepare(self.batch);write(out,files)
        r=run(self.batch,out,p,[],1,self.output,assert_provider=True)
        self.assertEqual(r['attempt_count'],0);self.assertEqual(len(s.requests),0)
        self.assertEqual(verify(self.output,self.batch,out,p,[],1,assert_provider=True),r)
    def test_wrong_selection_and_cap(self):
        s,p=self.server()
        for selected,cap in (([2],2),([4],2),([1,3],1),([1,1],2),([],2)):
            with self.subTest(selected=selected,cap=cap),self.assertRaises(ValueError):self.run_batch(p,selected,cap)
        self.assertEqual(len(s.requests),0);self.assertFalse(self.output.exists())
    def test_stale_input(self):
        s,p=self.server();(self.root/'m1.json').write_text('{}')
        with self.assertRaises(ValueError):self.run_batch(p)
        self.assertEqual(len(s.requests),0)
    def test_missing_assertion(self):
        s,p=self.server()
        with self.assertRaises(ValueError):run(self.batch,self.offline,p,[1],1,self.output)
        self.assertEqual(len(s.requests),0)
    def test_verified_results_not_overwritten(self):
        s,p=self.server();self.run_batch(p,[3],1)
        self.assertEqual(len(s.requests),1)
        with self.assertRaises(ValueError):verify(self.output,self.batch,self.offline,p,[1],1,assert_provider=True)
        (self.output/'extra').write_text('x')
        with self.assertRaises(ValueError):verify(self.output,self.batch,self.offline,p,[3],1,assert_provider=True)
    def test_exception_after_reservation_has_no_complete(self):
        s,p=self.server()
        with patch('batch_api_workbench.record',side_effect=OSError('uncertain')):
            with self.assertRaises(OSError):self.run_batch(p)
        self.assertTrue((self.output/'STARTED.json').exists());self.assertFalse((self.output/'COMPLETE.json').exists())
        with self.assertRaises(FileExistsError):self.run_batch(p)
        self.assertEqual(len(s.requests),0)
    def test_secret_in_provider_config(self):
        s,p=self.server()
        with self.assertRaises(ValueError):self.run_batch(p,token='fixture-model')
        self.assertEqual(len(s.requests),0)
    def test_secret_in_nonselected_metadata(self):
        s,p=self.server()
        with self.assertRaises(ValueError):self.run_batch(p,token='batch-case-2')
        self.assertEqual(len(s.requests),0);self.assertFalse(self.output.exists())
if __name__=='__main__':unittest.main()
