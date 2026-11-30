"""Authored synthetic routing controls, not vendor page captures or model runs."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
from archive_discovery import git_blob
from retrieval_cli import load_manifest,candidates
from reviewer_handoff import build
from retrieval_review import digest
from case_workbench import json_bytes
from api_agent import Provider,digest as api_digest,provider_config
from api_workbench import plan,record,verify,payload_from_handoff
from target_uri_handoff import linked_target_uri,TARGET_STOP,OPERATION
from batch_review import prepare,write,verify as verify_batch

class TargetRoute(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.cases={}
        for v,label in [('2.5','Old fixture paragraph'),('5.4','New fixture paragraph')]:
            self.cases[v]=self.make_case(v,label)
        known={v:{x[3]['selected_passages'][0]['binding']['text_sha256']:'SOURCE'} for v,x in self.cases.items()}
        self.guard=patch('target_uri_handoff.KNOWN',known);self.guard.start();self.addCleanup(self.guard.stop)
    def make_case(self,v,label,tag=None):
        d=self.root/(tag or v);d.mkdir()
        raw=('<main id="mainContent"><h2 id="target-uri">Target URI</h2><p>'+label+'</p></main>').encode()
        rev='synthetic:'+hashlib.sha256(raw).hexdigest();url='https://techdocs.zebra.com/stagenow/'+v.replace('.','-')+'/csp/file/'
        q='What is the Target URI role?';cid='fixture-'+(tag or v)
        m={'session':{'case_id':cid,'question':q,'prediction':None,'review':{'case_id':cid,'question_sha256':hashlib.sha256(q.encode()).hexdigest(),'task':{'product':'stagenow','operation':OPERATION,'intent':'DOCUMENT_FACT','document_edition':v,'installed_release':None,'target_release':None,'scope_review':'CALLER_ASSERTED','release_mapping':None}},'conflict':False},'search':{'revision':rev,'registry_path':'registry.json','captures':[{'url':url,'path':'source.html'}],'limit':10,'operation_description':None}}
        (d/'source.html').write_bytes(raw);(d/'registry.json').write_bytes(json_bytes({'archive_commit':rev,'rows':[{'url':url,'blob':git_blob(raw)}]}));(d/'manifest.json').write_bytes(json_bytes(m))
        s,i=load_manifest(d/'manifest.json');c=candidates(s,i)
        j={'selection':dict(c['selection_template'],items=[dict(x['selection_item'],review='CALLER_REVIEW_ASSERTED') for x in c['candidate_excerpts']]),'preconditions':{'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}},'draft_review':None}
        (d/'judgment.json').write_bytes(json_bytes(j))
        return s,i,j,build(s,i,judgment=j)
    def args(self,v):return self.cases[v][:3]
    def test_old_exact_plan_and_mock_one_call(self):
        s,i,j,old=self.cases['2.5'];h,p=plan(s,i,j)
        self.assertEqual((h,p),(old,payload_from_handoff(old)))
        provider=Provider('http://127.0.0.1:1/v1','mock')
        r={'schema':'api-agent-draft/v1','status':'ESCALATE_PROVIDER_FAILURE','provider_outcome':'UNKNOWN_TRANSPORT_OUTCOME','provider_config_sha256':api_digest(json.dumps(provider_config(provider),sort_keys=True)), 'question_sha256':api_digest(p['question']),'evidence_sha256':api_digest(p['evidence']),'answer_approved':False,'publication_approved':False,'execution_approved':False,'semantic_entailment_verified':False,'automatic_replay':False,'review':None}
        r['trace_sha256']=api_digest(json.dumps(r,sort_keys=True,ensure_ascii=False))
        with patch('api_workbench.request_draft',return_value=r) as call:
            out=self.root/'old-run';receipt=record(s,i,j,None,provider,out)
            call.assert_called_once_with(provider,**p,token=None)
        self.assertTrue(receipt['provider_request_attempted']);self.assertEqual(verify(out),receipt)
    def test_conflict_stops_provider_and_verifies(self):
        h,p=plan(*self.args('5.4'));self.assertIsNone(p);self.assertEqual(h['status'],TARGET_STOP)
        self.assertTrue(linked_target_uri(h));self.assertEqual(h['original_handoff_trace_sha256'],self.cases['5.4'][3]['trace_sha256'])
        with patch('api_workbench.request_draft') as call:
            out=self.root/'new-run';r=record(*self.args('5.4'),None,Provider('http://127.0.0.1:1/v1','mock'),out)
            call.assert_not_called()
        self.assertFalse(r['provider_request_attempted']);self.assertEqual(r['provider_outcome'],'NOT_RUN')
        self.assertEqual(verify(out),r)
        self.assertIn('TargetURI role wording conflict candidate',(out/'review.html').read_text())
        self.assertIn('TargetURI role wording conflict candidate',(out/'reviewed-handoff.html').read_text())
    def test_unknown_fragment_preserves_exact_plan(self):
        s,i,j,old=self.make_case('5.4','Unrecognized authored fixture','unknown')
        self.assertEqual(plan(s,i,j),(old,payload_from_handoff(old)))
    def test_pending_preconditions_stay_pending(self):
        s,i,j=self.args('5.4');j=deepcopy(j);j['preconditions']=None
        h,p=plan(s,i,j);self.assertIsNone(p);self.assertEqual(h['status'],'PRECONDITION_REVIEW_REQUIRED');self.assertNotIn('target_uri_review',h)
    def test_changed_nested_receipt_rejected(self):
        h,_=plan(*self.args('5.4'));h=deepcopy(h);l=h['target_uri_review'];l['binding']['anchor']='other'
        l['trace_sha256']=digest({k:v for k,v in l.items() if k!='trace_sha256'})
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        self.assertFalse(linked_target_uri(h))
    def test_batch_eligible_status_and_replay(self):
        batch=self.root/'batch.json'
        batch.write_bytes(json_bytes({'cases':[{'manifest':v+'/manifest.json','judgment':v+'/judgment.json','role_judgment':None} for v in ('2.5','5.4')]}))
        files,summary=prepare(batch)
        self.assertEqual([x['model_request_planned'] for x in summary['cases']],[True,False])
        self.assertEqual(summary['provider_requests_attempted'],0)
        out=self.root/'queue';write(out,files);self.assertEqual(verify_batch(out,batch),summary)
    def test_duplicate_capture_and_changed_registry(self):
        from target_uri_handoff import analyze_handoff
        s,i,j,h=self.cases['5.4'];x=deepcopy(i);x['captures'].append(deepcopy(x['captures'][0]))
        self.assertEqual(analyze_handoff(h,x)['status'],'INSUFFICIENT_OR_AMBIGUOUS')
        x=deepcopy(i);x['registry']['rows'][0]['blob']='changed'
        self.assertEqual(analyze_handoff(h,x)['status'],'INSUFFICIENT_OR_AMBIGUOUS')
if __name__=='__main__':unittest.main()
