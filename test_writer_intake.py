import copy,json,unittest
from pathlib import Path
import test_retrieval_cli as fixtures
from retrieval_cli import candidates
from reviewer_handoff import build
from writer_intake import _candidate,_group,write_report
from test_editorial_view import Elements
from retrieval_review import digest
class WriterIntake(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.RetrievalCLI();self.f.setUp();self.addCleanup(self.f.doCleanups)
        s,i=self.f.load();c=candidates(s,i);j=c['selection_template'];j['items']=[dict(c['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')]
        self.e={'selection':j,'preconditions':None,'draft_review':None}
        self.h=build(s,i,judgment=self.e)
        self.j=dict(trace_sha256=self.h['trace_sha256'],verdict='CANDIDATE',family='same-thread',category='navigation',binding=self.h['selected_passages'][0]['binding'],rationale='Review need',proposed_text='Candidate cross-reference')
    def pair(self,**changes):
        h=copy.deepcopy(self.h);h.update(changes);h['trace_sha256']=digest({k:v for k,v in h.items() if k!='trace_sha256'})
        j=copy.deepcopy(self.j);j['trace_sha256']=h['trace_sha256'];j['binding']=h['selected_passages'][0]['binding'];return h,j
    def test_export_generator(self):
        p=self.f.p;e=p/'e.json';j=p/'j.json';e.write_text(json.dumps(self.e));j.write_text(json.dumps(self.j));out=p/'out'
        receipt=write_report(iter([(p/'manifest.json',e,None,j)]),out)
        self.assertEqual(len(receipt['input']['cases']),1)
        self.assertEqual(json.loads((out/'COMPLETE.json').read_text()),receipt)
        self.assertFalse(receipt['publication_approved'])
        h=(out/'writer-candidates.html').read_text()
        expected=_group([(self.h,self.j)])
        actual=json.loads((out/'writer-candidates.json').read_text())
        self.assertEqual(actual,expected)
        self.assertIn(expected['records'][0]['review_trace_sha256'],h)
        self.assertIn(expected['records'][0]['question_sha256'],h)
        phtml=Elements();phtml.feed(h)
        self.assertFalse(any(t in ('script','form','iframe') for t,_ in phtml.tags))
        self.assertIn('Caller-asserted families',h)
        no=copy.deepcopy(self.j);no.update(verdict='NO_EDIT',family=None,category=None,binding=None,proposed_text=None);j.write_text(json.dumps(no));out2=p/'out-no-edit'
        receipt2=write_report(iter([(p/'manifest.json',e,None,j)]),out2)
        self.assertFalse(receipt2['publication_approved'])
        self.assertEqual(json.loads((out2/'writer-candidates.json').read_text()),_group([(self.h,no)]))
        self.assertIn(self.h['trace_sha256'],(out2/'writer-candidates.html').read_text())
    def test_no_edit(self):
        j=copy.deepcopy(self.j);j.update(verdict='NO_EDIT',family=None,category=None,binding=None,proposed_text=None)
        self.assertEqual(len(_group([(self.h,j)])['no_edit']),1)
    def test_duplicate(self):
        h,j=self.pair(case_id=' '+self.h['case_id']+' ')
        with self.assertRaisesRegex(ValueError,'duplicate'):_group([(self.h,self.j),(h,j)])
    def test_same_family(self):
        h,j=self.pair(case_id='other')
        g=_group([(self.h,self.j),(h,j)])['groups']
        self.assertEqual(len(g),1);self.assertEqual(g[0]['caller_asserted_family_count'],1)
    def test_stale_and_scope(self):
        j=copy.deepcopy(self.j);j['trace_sha256']='stale'
        with self.assertRaises(ValueError):_candidate(self.h,j)
        for k,v in [('scope_mismatch',True),('decision_trace_sha256',None)]:
            h,j=self.pair(**{k:v})
            with self.assertRaisesRegex(ValueError,'unreviewed'):_candidate(h,j)
    def test_group_dimensions(self):
        for k,v in [('product','another'),('document_edition','other-edition')]:
            scope=copy.deepcopy(self.h['scope']);scope[k]=v
            h,j=self.pair(case_id='other',scope=scope)
            self.assertEqual(len(_group([(self.h,self.j),(h,j)])['groups']),2)
        for k,v in [('url','https://example.invalid/'),('anchor','other')]:
            evidence=copy.deepcopy(self.h['selected_passages']);evidence[0]['binding'][k]=v
            h,j=self.pair(case_id='other',selected_passages=evidence)
            self.assertEqual(len(_group([(self.h,self.j),(h,j)])['groups']),2)
        h,j=self.pair(case_id='other');j['category']='another'
        self.assertEqual(len(_group([(self.h,self.j),(h,j)])['groups']),2)
if __name__=='__main__':unittest.main()
