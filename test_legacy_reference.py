import unittest
from legacy_reference import *
S=f'<main id="mainContent"><h4 id="notes">Notes:</h4><ul><li><strong>Replace the x values with <a href="{OLD}">{LINK_LABEL}</a>.</strong></li></ul></main>'
T=f'<main id="mainContent"><h2 id="buildconfiguration">Build Configuration</h2><p>{TRANSITION}</p><p>{DEPENDENCY_PREFIX}</p></main>'
def fixture(a=S,b=T):
    pairs=[(BASE+'14-0/guide/programming_practices/','notes',a),(BASE+'14-0/guide/setup/','buildconfiguration',b)]
    h={"case_id":"fixture","trace_sha256":"0"*64,"scope":{"product":"emdk-for-android","intent":"DOCUMENT_FACT","document_edition":"14.0","operation":OPERATION},"status":"DRAFT_REVIEW_REQUIRED","scope_mismatch":False,"selected_passages":[{"binding":{"url":u,"anchor":an,"raw_sha256":sha(s.encode()),"lane":"original","review":"CALLER_REVIEW_ASSERTED"}} for u,an,s in pairs]}
    i={"captures":[{"url":u,"raw":s.encode()} for u,an,s in pairs]}
    return h,i
class LegacyTests(unittest.TestCase):
    def status(self,a=S,b=T):return analyze_handoff(*fixture(a,b))["status"]
    def test_positive(self):self.assertEqual(self.status(),"CANDIDATE_LEGACY_REFERENCE_REVIEW")
    def test_comment(self):self.assertEqual(self.status(S.replace('<a','<!--<a').replace('</a>','</a>-->')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_hidden(self):self.assertEqual(self.status(S.replace('<a href','<a hidden href')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_duplicate(self):self.assertEqual(self.status(S.replace('</ul>',f'<li><a href="{OLD}">{LINK_LABEL}</a></li></ul>')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_wrong_heading(self):self.assertEqual(self.status(S.replace('Notes:','Other')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_other_target(self):self.assertEqual(self.status(b=T.replace('Maven','Other')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_scope_version(self):
        h,i=fixture();h['scope']['document_edition']='15.0'
        self.assertEqual(analyze_handoff(h,i)['status'],"INSUFFICIENT_OR_AMBIGUOUS")
    def test_corrected_destination(self):self.assertEqual(self.status(S.replace(OLD,BASE+'14-0/guide/setup/#buildconfiguration')),"INSUFFICIENT_OR_AMBIGUOUS")
    def test_approval(self):
        r=analyze_handoff(*fixture());self.assertFalse(r['old_http_tested']);self.assertFalse(r['publication_approved']);self.assertFalse(r['automatic_patch'])
if __name__=='__main__':unittest.main()
