import unittest
from direction_review import review,sha

def e(version,operation,direction,rule="SOURCE"):
    return dict(edition=version,url="https://techdocs.zebra.com/stagenow/"+version.replace(".","-")+"/csp/file/#target-uri",operation=operation,direction=direction,input_rule_role=rule)

OLD=e("2.5","Transfer/Copy","REMOTE_TO_DEVICE")
NEW=e("5.4","Upload File(s)","DEVICE_TO_REMOTE")
class Review(unittest.TestCase):
    def test_old_preserve(self):
        r=review(requested_version="2.5",evidence=OLD)
        self.assertEqual(r["candidate_editorial_action"],"NO_EDIT")
    def test_new_review_edit(self):
        r=review(requested_version="5.4",evidence=NEW,draft={"uri_role":"DESTINATION","edit_decision":"NO_EDIT"})
        self.assertEqual(r["candidate_editorial_action"],"REVIEW_EDIT")
        self.assertEqual(r["draft_agreement"],{"uri_role":"MATCH","edit_decision":"CONFLICT"})
        self.assertFalse(r["publication_approved"])
    def test_new_fixed_is_not_again_flagged(self):
        self.assertEqual(review(requested_version="5.4",evidence=dict(NEW,input_rule_role="DESTINATION"))["candidate_editorial_action"],"NO_EDIT")
    def test_version_mismatch(self):
        self.assertEqual(review(requested_version="2.5",evidence=NEW)["status"],"RETRIEVE_APPLICABLE_VERSION")
    def test_unknown_version(self):
        self.assertEqual(review(requested_version=None,evidence=NEW)["status"],"CLARIFY_VERSION")
    def test_out_of_scope(self):
        self.assertEqual(review(requested_version="5.3",evidence=e("5.3","Upload File(s)","DEVICE_TO_REMOTE"))["status"],"REVIEW_UNRECOGNIZED_SCOPE")
    def test_url_mismatch(self):
        self.assertEqual(review(requested_version="5.4",evidence=dict(NEW,url=OLD["url"]))["status"],"REVIEW_UNRECOGNIZED_SCOPE")
    def test_wrong_direction(self):
        self.assertIsNone(review(requested_version="5.4",evidence=dict(NEW,direction="REMOTE_TO_DEVICE"))["candidate_editorial_action"])
    def test_new_later(self):
        self.assertEqual(review(requested_version="5.22",evidence=e("5.22","Upload File(s)","DEVICE_TO_REMOTE"))["candidate_editorial_action"],"REVIEW_EDIT")
    def test_unknown_is_not_conflict(self):
        r=review(requested_version="2.5",evidence=OLD,draft={"uri_role":"UNKNOWN","edit_decision":"UNKNOWN"})
        self.assertEqual(r["draft_agreement"],{"uri_role":"UNKNOWN","edit_decision":"UNKNOWN"})
    def test_explicit_matches(self):
        r=review(requested_version="2.5",evidence=OLD,draft={"uri_role":"SOURCE","edit_decision":"NO_EDIT"})
        self.assertEqual(r["draft_agreement"],{"uri_role":"MATCH","edit_decision":"MATCH"})
    def test_trace_and_no_approval(self):
        r=review(requested_version="5.4",evidence=NEW)
        self.assertEqual(r["trace_sha256"],sha({k:v for k,v in r.items() if k!="trace_sha256"}))
        for k in ("source_authenticity_verified","annotation_semantics_verified","device_behavior_verified","publication_approved"):self.assertFalse(r[k])
