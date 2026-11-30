import unittest
from copy import deepcopy
from archive_discovery import git_blob
from section_search import search
from release_heading_context import classify
from retrieval_cli import candidates
from retrieval_review import run
from retrieval_view import render
from operation_search import search as expanded_search
import test_support_session as fixture_module

class Releases(unittest.TestCase):
    def setup(self,body):
        self.url='https://techdocs.zebra.com/stagenow/5-21/about/'
        raw=('<main id="mainContent">'+body+'</main>').encode()
        self.kw=dict(question='Android minimum requirement for profile',product='stagenow',version='5.21',revision='r',registry={'archive_commit':'r','rows':[{'url':self.url,'blob':git_blob(raw)}]},captures=[{'url':self.url,'raw':raw}],limit=10)
        return raw
    def test_current_history_and_mixed(self):
        raw=self.setup('<h1 id="root">Profile requirement</h1><h2 id="new">What\'s New in StageNow 5.21</h2><p>Android minimum requirement for profile.</p><h2 id="history">Version History</h2><h3 id="old">Added in StageNow 5.18</h3><p>Android minimum requirement for profile.</p>')
        h=classify(raw,'stagenow','5.21')
        self.assertEqual(h['new']['release_context_lane'],'CURRENT_RELEASE_MARKER_REVIEW_REQUIRED')
        for k in ('old','history'):self.assertEqual(h[k]['release_context_lane'],'HISTORICAL_CONTEXT_REVIEW_REQUIRED')
        self.assertEqual(h['root']['release_context_lane'],'MIXED_RELEASE_CONTEXT_REVIEW_REQUIRED')
        r=search(**self.kw,release_context=True)
        self.assertEqual([x['anchor'] for x in r['ranked']],['new'])
        self.assertEqual({x['anchor'] for x in r['contextual_candidates']},{'root','history','old'})
        self.assertFalse(r['ranked'][0]['section_applicability_verified'])
        self.assertNotEqual(search(**self.kw)['trace_sha256'],r['trace_sha256'])
    def test_hidden_nav_unknown_and_platform_reference(self):
        raw=self.setup('<h2 id="ordinary">Android 13 and MX 5.18</h2><p>Android minimum requirement for profile.</p><nav><h2 id="n">Version History</h2></nav><div hidden><h3 id="h">Added in StageNow 1.0</h3></div><h2 id="after">Profile requirement</h2><p>Minimum requirement.</p>')
        h=classify(raw,'stagenow','5.21')
        self.assertNotIn('n',h);self.assertNotIn('h',h)
        self.assertEqual(h['ordinary']['release_context_lane'],'UNCLASSIFIED_RELEASE_CONTEXT_REVIEW_REQUIRED')
        self.assertEqual(h['after']['release_context_lane'],'UNCLASSIFIED_RELEASE_CONTEXT_REVIEW_REQUIRED')
    def test_unknown_scope_and_false_legacy(self):
        self.setup('<h2 id="simple">Android profile</h2><p>Minimum requirement.</p>')
        self.assertEqual(search(**self.kw),search(**self.kw,release_context=False))
        for v in (None,1,'true'):
            with self.assertRaises(ValueError):search(**self.kw,release_context=v)
    def test_explicit_other_and_current_under_history(self):
        raw=self.setup('<h2 id="other">Added in StageNow 5.18</h2><p>Android minimum.</p><h2 id="hist">Release History</h2><h3 id="same">What\'s New in StageNow 5.21</h3><p>Android minimum.</p>')
        h=classify(raw,'stagenow','5.21')
        self.assertEqual(h['other']['release_context_lane'],'HISTORICAL_CONTEXT_REVIEW_REQUIRED')
        self.assertEqual(h['same']['release_context_lane'],'HISTORICAL_CONTEXT_REVIEW_REQUIRED')
        self.assertEqual(search(**self.kw,release_context=True)['ranked'],[])
    def test_duplicate_and_missing_context(self):
        raw=self.setup('<h2 id="duplicate">Android profile</h2><p>Minimum requirement.</p><h2 id="duplicate">Android profile</h2><p>Minimum requirement.</p>')
        self.assertNotIn('duplicate',classify(raw,'stagenow','5.21'))
        self.assertEqual(search(**self.kw,release_context=True)['ranked'],[])
        self.assertEqual(classify(b'<main id="mainContent"><h2 id="x">Foo</h2>','stagenow','5.21'),{})
    def test_unidentified_history_parent(self):
        raw=self.setup('<h2>Version History</h2><h3 id="old">Android profile requirement</h3><p>Android minimum.</p>')
        self.assertEqual(classify(raw,'stagenow','5.21')['old']['release_context_lane'],'HISTORICAL_CONTEXT_REVIEW_REQUIRED')
    def test_heading_break_punctuation_and_short_marker(self):
        raw=self.setup('<h2 id="new">What\'s New in StageNow 5.21</h2><p>Android minimum.</p><h3 id="short">Added in 5.18</h3><p>Android minimum.</p><h2 id="br">Added in<br>StageNow 5.18</h2><p>Android minimum.</p><h2 id="colon">Version History:</h2><h3 id="nested">Android profile requirement</h3><p>Android minimum.</p>')
        h=classify(raw,'stagenow','5.21')
        self.assertEqual(h['new']['release_context_lane'],'MIXED_RELEASE_CONTEXT_REVIEW_REQUIRED')
        for k in ('short','br','colon','nested'):self.assertEqual(h[k]['release_context_lane'],'HISTORICAL_CONTEXT_REVIEW_REQUIRED')
        self.assertEqual(search(**self.kw,release_context=True)['ranked'],[])
    def test_operation_mode(self):
        self.setup('<h2 id="history">Version History</h2><h3 id="old">Android profile requirement</h3><p>Android minimum.</p>')
        r=expanded_search(**self.kw,operation='configure profile',operation_review='CALLER_ASSERTED',release_context=True)
        self.assertFalse(r['original']['ranked']);self.assertFalse(r['expanded']['ranked'])

class Integration(unittest.TestCase):
    def setUp(self):
        f=fixture_module.SupportSession();f.setUp()
        self.s={k:v for k,v in f.p.items() if k!='evidence'};self.s['review']=f.r
        self.url='https://techdocs.zebra.com/emdk-for-android/14-0/guide/setup/'
        raw=b'<main id="mainContent"><h2 id="edition">Documented edition</h2><p>Example edition details.</p><h2 id="history">Version History</h2><h3 id="past">Documented edition</h3><p>Example edition details.</p></main>'
        self.si={'revision':'r','registry':{'archive_commit':'r','rows':[{'url':self.url,'blob':git_blob(raw)}]},'captures':[{'url':self.url,'raw':raw}],'limit':5,'operation_description':None,'release_context':True}
    def test_selection_same_mode_and_history_rejection(self):
        r=candidates(self.s,self.si);self.assertEqual(len(r['candidate_excerpts']),1)
        self.assertEqual(r['candidate_excerpts'][0]['selection_item']['anchor'],'edition')
        self.assertEqual(r['receipt']['release_context_mode'],'CURRENT_RELEASE_ONLY')
        j=r['selection_template'];j['items']=[dict(r['candidate_excerpts'][0]['selection_item'],review='CALLER_REVIEW_ASSERTED')]
        kw=dict(session=self.s,search_input=self.si,selection=j,preconditions=None,draft_review=None)
        self.assertEqual(run(**kw)['status'],'PRECONDITION_REVIEW_REQUIRED')
        bad=deepcopy(j);c=r['receipt']['contextual_candidates'][0]
        bad['items']=[dict({k:c[k] for k in ('url','anchor','text_sha256','capture_blob')},lane='original',review='CALLER_REVIEW_ASSERTED')]
        with self.assertRaisesRegex(ValueError,'selection not in recomputed ranking'):run(**{**kw,'selection':bad})
        with self.assertRaisesRegex(ValueError,'stale or unbound'):run(**{**kw,'search_input':{**self.si,'release_context':False}})
    def test_view_labels_and_mixed_not_selectable(self):
        html=render(self.s,self.si)
        self.assertIn('Context-only section identities (not selectable)',html)
        self.assertIn('not verified applicability',html)
        self.assertIn('CURRENT_RELEASE_ONLY',html)
    def test_legacy_candidate_shape(self):
        si=deepcopy(self.si);del si['release_context']
        self.assertEqual(candidates(self.s,si),candidates(self.s,{**si,'release_context':False}))

if __name__=='__main__':unittest.main()
