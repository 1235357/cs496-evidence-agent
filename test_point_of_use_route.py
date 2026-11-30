import unittest, tempfile, hashlib
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from retrieval_review import digest
from retrieval_cli import load_manifest,candidates
from archive_discovery import git_blob
from case_workbench import json_bytes
from reviewer_handoff import build
from api_workbench import plan,record,verify, payload_from_handoff
from api_agent import Provider
from batch_review import prepare,write,verify as verify_batch
from point_of_use import *
from test_point_of_use import A,G
class PointRoute(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def ready(self,g=G):
        q='EMDK VersionManager initialization prerequisite programmatic steps'
        r='synthetic:point-use';cid='point-case'
        pairs=[(API,A),(GUIDE,g)]
        rows=[];caps=[]
        for n,(u,raw) in enumerate(pairs):
            data=raw.encode();name=f'capture-{n}.source.txt';(self.root/name).write_bytes(data)
            caps.append({'url':u,'path':name});rows.append({'url':u,'blob':git_blob(data)})
        m={'session':{'case_id':cid,'question':q,'prediction':None,'review':{'case_id':cid,'question_sha256':hashlib.sha256(q.encode()).hexdigest(),'task':{'product':'emdk-for-android','operation':'VersionManager programming practices initialization prerequisite','intent':'DOCUMENT_FACT','document_edition':'14.0','installed_release':None,'target_release':None,'scope_review':'CALLER_ASSERTED','release_mapping':None}},'conflict':False},'search':{'revision':r,'registry_path':'registry.json','captures':caps,'limit':10,'operation_description':None}}
        (self.root/'registry.json').write_bytes(json_bytes({'archive_commit':r,'rows':rows}));(self.root/'manifest.json').write_bytes(json_bytes(m))
        s,i=load_manifest(self.root/'manifest.json');c=candidates(s,i)
        choices=[dict(x['selection_item'],review='CALLER_REVIEW_ASSERTED') for x in c['candidate_excerpts'] if x['selection_item']['anchor'] in (API_ANCHOR,GUIDE_ANCHOR)]
        j={'selection':dict(c['selection_template'],items=choices),'preconditions':{'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}},'draft_review':None}
        return s,i,j
    def test_real_route(self):
        s,i,j=self.ready();h,p=plan(s,i,j)
        self.assertEqual(h['status'],POINT_STOP);self.assertIsNone(p);self.assertTrue(linked_point(h))
        with patch('api_workbench.request_draft') as call:
            out=self.root/'run';r=record(s,i,j,None,Provider('http://127.0.0.1:1/v1','never'),out)
            self.assertFalse(r['provider_request_attempted']);self.assertEqual(verify(out),r);call.assert_not_called()
    def test_no_gap_legacy(self):
        s,i,j=self.ready(G.replace('</main>',f'<p>{REMINDER}</p></main>'))
        h=build(s,i,judgment=j);self.assertEqual(plan(s,i,j),(h,payload_from_handoff(h)))
    def test_old_queue_is_stale(self):
        s,i,j=self.ready()
        (self.root/'judgment.json').write_bytes(json_bytes(j))
        batch=self.root/'batch.json';batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}]}))
        def old_plan(s,i,j,r=None):
            h=build(s,i,judgment=j,role_judgment=r);return h,payload_from_handoff(h)
        with patch('batch_review.plan',side_effect=old_plan):
            f,x=prepare(batch);self.assertTrue(x['cases'][0]['model_request_planned']);write(self.root/'old',f)
        self.assertRaises(ValueError,verify_batch,self.root/'old',batch)
        f,x=prepare(batch);self.assertEqual(x['cases'][0]['status'],POINT_STOP);self.assertFalse(x['cases'][0]['model_request_planned']);write(self.root/'new',f)
        self.assertEqual(verify_batch(self.root/'new',batch),x)
    def test_swap_evidence_rehashed(self):
        s,i,j=self.ready();h,_=plan(s,i,j);p=h['point_of_use'];e=p['evidence']
        e['reference'],e['local_fragment']=e['local_fragment'],e['reference'];p['trace_sha256']=digest({k:v for k,v in p.items() if k!='trace_sha256'})
        self.assertFalse(linked_point(h))
if __name__=='__main__':unittest.main()
