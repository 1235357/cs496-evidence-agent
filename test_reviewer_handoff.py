import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path
import test_retrieval_cli as fixture
from test_retrieval_view import Scan
from retrieval_cli import candidates
from retrieval_review import digest, run
from reviewer_handoff import build, render
from version_role_review import inspect

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture.RetrievalCLI();self.f.setUp();self.addCleanup(self.f.doCleanups)
    def selection(self,s,i):
        r=candidates(s,i);j=r["selection_template"]
        j["items"]=[dict(r["candidate_excerpts"][0]["selection_item"],review="CALLER_REVIEW_ASSERTED")]
        return {"selection":j,"preconditions":None,"draft_review":None}
    def test_unreviewed(self):
        s,i=self.f.load();h=build(s,i)
        self.assertEqual(h["status"],"EVIDENCE_REVIEW_REQUIRED")
        self.assertGreater(h["candidate_entries_shown_across_lanes"],0);self.assertEqual(h["selected_passages"],[])
        self.assertIsNone(h["decision_trace_sha256"])
    def test_selected_recomputed(self):
        s,i=self.f.load();j=self.selection(s,i);before=copy.deepcopy([s,i,j])
        h=build(s,i,judgment=j);r=run(session=s,search_input=i,**j)
        self.assertEqual(h["decision_trace_sha256"],r["trace_sha256"])
        self.assertEqual(h["selected_passages"][0]["binding"],r["section_bindings"][0])
        self.assertEqual(h["status"],r["status"])
        self.assertEqual([s,i,j],before)
        self.assertIn("source_kind_caller_metadata",h["selected_passages"][0])
        s["review"]["task"]["operation"]="changed afterwards"
        self.assertEqual(h["scope"],before[0]["review"]["task"])
        self.assertEqual(h["trace_sha256"],digest({k:v for k,v in h.items() if k!="trace_sha256"}))
        for k in ("answer_approved","publication_approved","device_verified","source_authenticity_verified","semantic_entailment_verified"):self.assertFalse(h[k])
    def test_stale_rejected(self):
        s,i=self.f.load();j=self.selection(s,i);j["selection"]["scope_review_sha256"]="0"*64
        with self.assertRaises(ValueError):build(s,i,judgment=j)
        p=self.f.p/"j.json";p.write_text(json.dumps(j))
        proc=subprocess.run([sys.executable,str(Path(__file__).with_name("reviewer_handoff.py")),str(self.f.p/"manifest.json"),"--judgment",str(p)],capture_output=True,timeout=15)
        self.assertNotEqual(proc.returncode,0);self.assertEqual(proc.stdout,b"")
    def test_inert_render(self):
        s,i=self.f.load();h=build(s,i);h["question"]='<img src=x onerror=alert(1)>'
        html=render(h);scan=Scan();scan.feed(html)
        self.assertFalse(set(scan.tags)&{"img","script","iframe","a","form","link"})
        self.assertIn("&lt;img",html);self.assertIn("default-src 'none'",html)
    def test_no_scope(self):
        self.f.session["review"]=None;s,i=self.f.load();h=build(s,i)
        self.assertEqual(h["status"],"SCOPE_REVIEW_REQUIRED")
        self.assertIsNone(h["scope"]); self.assertEqual(h["selected_passages"],[])
    def test_role_mismatch_never_changes_scope(self):
        import hashlib
        q="DataWedge 15.0.9";self.f.session["question"]=q
        self.f.session["prediction"]["question_sha256"]=hashlib.sha256(q.encode()).hexdigest()
        self.f.session["review"]["question_sha256"]=self.f.session["prediction"]["question_sha256"]
        s,i=self.f.load();n=inspect(q,s["case_id"]);before=copy.deepcopy(s)
        role={k:n[k] for k in ("case_id","question_sha256","mentions_sha256")};role.update(review="CALLER_ASSERTED",assignments=[dict((k,m[k]) for k in ("start","end","literal"))|{"role":"AFFECTED_REPORTED"} for m in n["mentions"]])
        h=build(s,i,role_judgment=role)
        self.assertTrue(h["scope_mismatch"]);self.assertEqual(h["scope"],before["review"]["task"])
        self.assertIn("nothing has been changed",render(h));self.assertEqual(s,before)
        s["conflict"]=True
        conflict=build(s,i,role_judgment=role)
        self.assertEqual(conflict["status"],"ESCALATE");self.assertIn("Resolve",conflict["next_action"])
        role["case_id"]="different"
        with self.assertRaises(ValueError):build(s,i,role_judgment=role)

    def test_manual_intake_across_views(self):
        from retrieval_view import render as view
        from scope_handoff import build as scope_build, verify
        s,i=self.f.load();s['prediction']=None;review=s['review'];s['review']=None
        h=build(s,i);self.assertEqual(h['schema'],'reviewer-handoff/v2');self.assertEqual(h['model_inference_status'],'NOT_RUN');self.assertIn('Review the question',h['next_action']);self.assertNotIn('model candidate',h['next_action']);self.assertFalse(h['answer_approved']);self.assertEqual(h['selected_passages'],[])
        for html in (view(s,i),render(h)):
            self.assertIn('NOT_RUN',html);self.assertNotIn('prediction recorded in the input',html);self.assertNotIn('Review the model candidate',html)
        s['review']=review;j=self.selection(s,i);h=build(s,i,judgment=j);self.assertTrue(h['selected_passages']);self.assertFalse(h['answer_approved']);self.assertFalse(h['publication_approved']);self.assertEqual(h['model_inference_status'],'NOT_RUN')
        sc=scope_build(s,i,j);self.assertEqual(sc['schema'],'cs496-scope-handoff/v2');self.assertEqual(sc['model_inference_status'],'NOT_RUN');self.assertIsNone(sc['prediction_sha256']);self.assertTrue(verify(sc,s,i,j));self.assertFalse(sc['upstream_compatibility_verified'])
        self.assertNotIn('prediction recorded in the input',view(s,i,j))

if __name__=="__main__":unittest.main()
