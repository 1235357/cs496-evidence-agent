import unittest, tempfile, hashlib
from pathlib import Path
from unittest.mock import patch
from retrieval_cli import load_manifest,candidates
from retrieval_review import digest
from reviewer_handoff import build
from api_workbench import plan,record,verify,payload_from_handoff
from api_agent import Provider
from case_workbench import json_bytes
from batch_review import prepare,write,verify as verify_batch
from legacy_reference import LEGACY_STOP,linked_legacy,OPERATION,BASE
from test_legacy_reference import S,T
from archive_discovery import git_blob

class LegacyRoute(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=Path(t.name)
        q="Does the EMDK 14.0 Programming Practices Notes outdated SDK version reference agree with same-edition Setup Build Configuration guidance?"
        revision="synthetic:legacy-route"; cid="legacy-route"
        pairs=[(BASE+"14-0/guide/programming_practices/",getattr(self,"source_fixture",S)),(BASE+"14-0/guide/setup/",T)]
        rows=[];caps=[]
        for n,(u,raw) in enumerate(pairs):
            data=raw.encode();name=f"capture-{n}.source.txt";(self.d/name).write_bytes(data)
            caps.append({"url":u,"path":name});rows.append({"url":u,"blob":git_blob(data)})
        m={"session":{"case_id":cid,"question":q,"prediction":None,"review":{"case_id":cid,"question_sha256":hashlib.sha256(q.encode()).hexdigest(),"task":{"product":"emdk-for-android","operation":OPERATION,"intent":"DOCUMENT_FACT","document_edition":"14.0","installed_release":None,"target_release":None,"scope_review":"CALLER_ASSERTED","release_mapping":None}},"conflict":False},"search":{"revision":revision,"registry_path":"registry.json","captures":caps,"limit":10,"operation_description":None}}
        (self.d/"registry.json").write_bytes(json_bytes({"archive_commit":revision,"rows":rows}))
        (self.d/"manifest.json").write_bytes(json_bytes(m))
        self.s,self.i=load_manifest(self.d/"manifest.json");c=candidates(self.s,self.i)
        choices=[dict(x["selection_item"],review="CALLER_REVIEW_ASSERTED") for x in c["candidate_excerpts"] if x["selection_item"]["anchor"] in ("notes","buildconfiguration")]
        self.j={"selection":dict(c["selection_template"],items=choices),"preconditions":{"mode":"DOCUMENT_FACT_NOT_APPLICABLE","review":"CALLER_ASSERTED","requirements":[],"state":{}},"draft_review":None}
        (self.d/"judgment.json").write_bytes(json_bytes(self.j))
    def test_record(self):
        h,p=plan(self.s,self.i,self.j)
        self.assertEqual(h['status'],LEGACY_STOP);self.assertIsNone(p);self.assertTrue(linked_legacy(h))
        with patch('api_workbench.request_draft') as call:
            out=self.d/'run';r=record(self.s,self.i,self.j,None,Provider('http://127.0.0.1:1/v1','never'),out)
            self.assertFalse(r['provider_request_attempted']);self.assertEqual(r,verify(out));call.assert_not_called()
    def test_old_batch_stale(self):
        batch=self.d/'batch.json';batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}]}))
        def old_plan(s,i,j,r=None):
            h=build(s,i,judgment=j,role_judgment=r);return h,payload_from_handoff(h)
        with patch('batch_review.plan',side_effect=old_plan):
            f,x=prepare(batch);self.assertTrue(x['cases'][0]['model_request_planned']);write(self.d/'old',f)
        self.assertRaises(ValueError,verify_batch,self.d/'old',batch)
        f,x=prepare(batch);self.assertEqual(x['cases'][0]['status'],LEGACY_STOP);self.assertFalse(x['cases'][0]['model_request_planned']);write(self.d/'new',f)
        self.assertEqual(x,verify_batch(self.d/'new',batch))
        self.assertIn(b'https://bintray.com',f['case-01/handoff.html']);self.assertIn(b'Exact candidate lint receipt',f['case-01/handoff.html'])
    def test_rehashed_target_rejected(self):
        h,_=plan(self.s,self.i,self.j);r=h['legacy_reference'];r['evidence']['target_url']='https://example.com/'
        r['trace_sha256']=digest({k:v for k,v in r.items() if k!='trace_sha256'})
        h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        self.assertFalse(linked_legacy(h))
if __name__=='__main__':unittest.main()
