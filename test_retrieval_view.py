import unittest,json,subprocess,sys
from pathlib import Path
from html.parser import HTMLParser
from retrieval_view import render
from retrieval_cli import candidates
from archive_discovery import git_blob
import test_retrieval_cli as fixture

class Scan(HTMLParser):
 def __init__(self):super().__init__();self.tags=[];self.text=[];self.attrs=[]
 def handle_starttag(self,t,a):self.tags.append(t);self.attrs+=a
 def handle_data(self,d):self.text.append(d)

class RetrievalView(unittest.TestCase):
 def setUp(self):
  self.f=fixture.RetrievalCLI();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def audit(self,page):
  p=Scan();p.feed(page);self.assertFalse(set(p.tags)&{'script','iframe','form','object','embed','img','a','link'});self.assertFalse(any(k.startswith('on') for k,v in p.attrs));self.assertIn("default-src 'none'",page);return p
 def test_unreviewed(self):
  s,si=self.f.load();p=render(s,si);a=self.audit(p);self.assertIn('EVIDENCE_REVIEW_REQUIRED',p);self.assertIn('Candidate only',p);self.assertIn('Empty selection template',p);self.assertIn('Raw capture SHA-256',p);self.assertIn('Selection: original:1',p);self.assertIn('retrieval trace (--trace)',p);self.assertIn('scope review SHA-256 (--scope-trace)',p);self.assertIn('omitted count',p);self.assertEqual(a.tags.count('table'),1)
 def test_exact_lane_selection(self):
  self.f.m['search']['operation_description']={'operation':'edition details','operation_review':'CALLER_ASSERTED'}
  s,si=self.f.load();r=candidates(s,si);j=r['selection_template'];j['items']=[dict(r['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')]
  p=render(s,si,{'selection':j,'preconditions':None,'draft_review':None});a=self.audit(p);self.assertEqual(a.tags.count('table'),2);self.assertEqual(p.count('Caller asserted relevance'),1);self.assertIn('PRECONDITION_REVIEW_REQUIRED',p);self.assertIn('Candidate only',p);self.assertIn('Search-stage action (before judgment)',p);self.assertEqual(p.count('Next review action'),1)
 def test_unknown_edition(self):
  self.f.session['review']['task']['document_edition']=None;s,si=self.f.load();p=render(s,si);self.assertIn('CLARIFY_DOCUMENT_EDITION',p);self.assertNotIn('Empty selection template',p)
 def test_conflict_scope(self):
  self.f.session['conflict']=True;s,si=self.f.load();p=render(s,si);self.assertIn('ESCALATE',p);self.assertIn('No candidate sections',p);self.assertIn('no selection template is available',p)
 def test_inert_unicode_text(self):
  raw=b'<main id="mainContent"><h2 id="edition">Documented edition &lt;script&gt;</h2><p>Example edition details &lt;img src=x onerror=alert(1)&gt; \xe4\xb8\xad.</p></main>'
  (self.f.p/'cap.html').write_bytes(raw);(self.f.p/'registry.json').write_text(json.dumps({'archive_commit':'r','rows':[{'url':self.f.url,'blob':git_blob(raw)}]}))
  s,si=self.f.load();p=render(s,si);a=self.audit(p);self.assertIn('中',p);self.assertIn('&lt;img',p);self.assertNotIn('<img',p)
 def test_stale_cli_empty_stdout(self):
  s,si=self.f.load();r=candidates(s,si);j=r['selection_template'];j['items']=[dict(r['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')];j['trace_sha256']='0'*64
  jp=self.f.p/'j.json';jp.write_text(json.dumps({'selection':j,'preconditions':None,'draft_review':None}));res=subprocess.run([sys.executable,str(Path(__file__).with_name('retrieval_view.py')),str(self.f.p/'manifest.json'),'--judgment',str(jp)],capture_output=True,timeout=15);self.assertNotEqual(res.returncode,0);self.assertEqual(res.stdout,b'')
 def test_null_judgment_rejected(self):
  self.f.load();jp=self.f.p/'j.json';jp.write_text('null');res=subprocess.run([sys.executable,str(Path(__file__).with_name('retrieval_view.py')),str(self.f.p/'manifest.json'),'--judgment',str(jp)],capture_output=True,timeout=15);self.assertNotEqual(res.returncode,0);self.assertEqual(res.stdout,b'')

 def test_scope_details_and_unknown_release(self):
  s,si=self.f.load();p=render(s,si);self.audit(p)
  from retrieval_review import digest
  for v in ('Caller reviewed scope','DOCUMENT_FACT','emdk-for-android','setup','14.0','installed release','target release','Unknown / not supplied',digest(s['review']),'not a relevance judgment'):
   self.assertIn(v,p)
 def test_no_scope_not_inferred(self):
  self.f.session['review']=None;s,si=self.f.load();p=render(s,si);self.audit(p)
  self.assertIn('No caller scope review supplied',p);self.assertNotIn('scope review SHA-256',p)
 def test_scope_text_inert(self):
  self.f.session['review']['task']['operation']='<img src=x>'
  s,si=self.f.load();p=render(s,si);self.audit(p);self.assertIn('&lt;img src=x&gt;',p)

 def test_advisory_disagreement_and_next_action(self):
  s,si=self.f.load();p=render(s,si);self.audit(p)
  for v in ('Advisory model candidate','model candidate intent','RUNTIME','DOCUMENT_FACT','Differs','Next review action','Inspect candidate passages'):
   self.assertIn(v,p)
 def test_uncertain_scope_not_validated(self):
  self.f.session['review']['task']['intent']='UNCERTAIN'
  s,si=self.f.load();p=render(s,si);self.assertIn('not a validated complete task',p);self.assertIn('Clarify the operation',p)
 def version_inputs(self):
  import hashlib
  q='中 <img> DataWedge 15.0.9 on this device; docs DataWedge 15.0.'
  self.f.session['question']=q;h=hashlib.sha256(q.encode()).hexdigest();self.f.session['prediction']['question_sha256']=h;self.f.session['review']['question_sha256']=h
  return self.f.load()
 def test_version_panel_no_role(self):
  s,si=self.version_inputs();p=render(s,si);self.audit(p);self.assertIn('Version mentions (not verified)',p);self.assertIn('UNREVIEWED_MENTION',p);self.assertIn('Empty role judgment template',p);self.assertIn('character span 18:24',p);self.assertIn('&lt;img&gt;',p)
 def test_version_role_no_scope_mutation(self):
  from version_role_review import inspect
  from copy import deepcopy
  s,si=self.version_inputs();original=deepcopy(s);c=inspect(s['question'],s['case_id']);j={'case_id':s['case_id'],'question_sha256':c['question_sha256'],'mentions_sha256':c['mentions_sha256'],'review':'CALLER_ASSERTED','assignments':[dict(start=m['start'],end=m['end'],literal=m['literal'],role=r) for m,r in zip(c['mentions'],('AFFECTED_REPORTED','DOCUMENT_REFERENCE'))]}
  p=render(s,si,version_judgment=j);self.audit(p);self.assertEqual(s,original);self.assertIn('15.0.9',p);self.assertIn('DOCUMENT_REFERENCE',p);self.assertIn('Review scope manually',p);self.assertIn('Unknown / not supplied',p)
  j['case_id']='wrong'
  with self.assertRaises(ValueError):render(s,si,version_judgment=j)
 def test_null_version_role_cli(self):
  self.f.load();jp=self.f.p/'v.json';jp.write_text('null');res=subprocess.run([sys.executable,str(Path(__file__).with_name('retrieval_view.py')),str(self.f.p/'manifest.json'),'--version-role-judgment',str(jp)],capture_output=True,timeout=15);self.assertNotEqual(res.returncode,0);self.assertEqual(res.stdout,b'')
 def test_prerequisite_summary_unknown(self):
  from retrieval_view import decision_summary
  p=decision_summary({'status':'CLARIFY_PRECONDITION_STATE','support_result':{'precondition_result':{'bindings':[{'state_key':'ready','expected':True,'observed':None,'condition':'UNKNOWN','url':'https://example.test/','excerpt_sha256':'a'*64}]}}})
  self.assertIn('not device telemetry',p);self.assertIn('Unknown / not supplied',p)
 def test_claim_summary_inert(self):
  from retrieval_view import decision_summary
  p=decision_summary({'status':'RETRIEVE_OR_CLARIFY','support_result':{'draft_result':{'claim_bindings':[{'verdict':'INSUFFICIENT','url':'https://example.test/','anchor':'<img>','relation':'ROLE_MAPPED','text_sha256':'b'*64}]}}})
  self.audit("<meta content=\"default-src 'none'\">"+p);self.assertIn('&lt;img&gt;',p);self.assertIn('Retrieve further',p)
