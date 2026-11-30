import unittest
from point_of_use import *

A=f'<main id="mainContent"><h4 id="{API_ANCHOR}">getInstance</h4><p>{API_TEXT}</p><pre>{API_CODE}</pre></main>'
G=f'<main id="mainContent"><h3 id="{GUIDE_ANCHOR}">Programmatic Steps</h3><p>Option 2:</p><pre>{GUIDE_TEXT}</pre></main>'
def fixture(a=A,g=G):
    pairs=[(API,API_ANCHOR,a),(GUIDE,GUIDE_ANCHOR,g)]
    return ({"case_id":"fixture","scope":{"product":"emdk-for-android","document_edition":"14.0","intent":"DOCUMENT_FACT","operation":"VersionManager programming practices initialization prerequisite"},"scope_mismatch":False,"status":"DRAFT_REVIEW_REQUIRED","trace_sha256":"a"*64,"selected_passages":[{"binding":{"url":u,"anchor":k,"raw_sha256":sha(r.encode()),"lane":"original","review":"CALLER_REVIEW_ASSERTED"}} for u,k,r in pairs]},
            {"captures":[{"url":u,"raw":r.encode()} for u,k,r in pairs]})
class PointOfUseTests(unittest.TestCase):
    def status(self,a=A,g=G):
        h,i=fixture(a,g)
        out=analyze_handoff(h,i)
        self.assertFalse(out['complete_page_verified'])
        self.assertFalse(out['publication_approved'])
        return out['status']
    def test_positive(self):self.assertEqual(self.status(),"CANDIDATE_LOCAL_PREREQUISITE_REMINDER")
    def test_exact_reminder(self):self.assertEqual(self.status(g=G.replace("</main>",f"<p>{REMINDER}</p></main>")),"EXACT_REMINDER_PRESENT_IN_FRAGMENT")
    def test_changed_api(self):self.assertEqual(self.status(a=A.replace('before','after')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_other_feature(self):self.assertEqual(self.status(a=A.replace('TYPE.VERSION','TYPE.BARCODE')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_extra_div(self):self.assertEqual(self.status(g=G.replace("</main>","<div>Wait for onOpened.</div></main>")),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_other_prose(self):self.assertEqual(self.status(g=G.replace("</main>","<p>Wait for onOpened.</p></main>")),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_duplicate(self):self.assertEqual(self.status(g=G.replace("</main>","<p>Option 2:</p></main>")),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_html_hidden(self):self.assertEqual(self.status(g=G.replace("<pre>","<pre hidden>")),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_truncated(self):self.assertEqual(self.status(g=G[:-7]),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_version(self):
        h,i=fixture();h['scope']['document_edition']='15.0'
        self.assertEqual(analyze_handoff(h,i)['status'],"INSUFFICIENT_OR_AMBIGUOUS")
    def test_stale(self):
        h,i=fixture();i['captures'][0]['raw']+=b' '
        self.assertEqual(analyze_handoff(h,i)['status'],"INSUFFICIENT_OR_AMBIGUOUS")
    def test_duplicate_capture(self):
        h,i=fixture();i['captures'].append(i['captures'][0])
        self.assertEqual(analyze_handoff(h,i)['status'],"INSUFFICIENT_OR_AMBIGUOUS")
    def test_wrong_heading(self):
        for a,g in ((A.replace('>getInstance<','>release<'),G),(A,G.replace('>Programmatic Steps<','>Known Issues<')),(A.replace('h4','h3'),G)):
            self.assertEqual(self.status(a,g),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_valueless_style(self):self.assertEqual(self.status(g=G.replace('<pre>','<pre style>')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_unrecognized_class(self):self.assertEqual(self.status(g=G.replace('<pre>','<pre class="hidden">')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_span(self):
        self.assertEqual(self.status(g=G.replace(GUIDE_TEXT,'<code><span>Use EMDK </span><span>VersionManager'+GUIDE_TEXT.split('VersionManager',1)[1]+'</span></code>')),"CANDIDATE_LOCAL_PREREQUISITE_REMINDER")

if __name__=="__main__":unittest.main()
