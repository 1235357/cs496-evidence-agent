import unittest
from review_version_roles import compose
from version_role_review import inspect, bind

class ComposeTests(unittest.TestCase):
    def setUp(self):
        self.q = "受影响 DataWedge 13.0.325; compare DataWedge 11.4.505."
        self.cid = "example"
        i = inspect(self.q,self.cid)
        self.kw = dict(question_trace=i["question_sha256"],mentions_trace=i["mentions_sha256"],
                       assignments=["1:AFFECTED_REPORTED","2:COMPARISON_REPORTED"],assert_roles=True)
    def make(self, **changed):
        return compose(self.q,self.cid,**(self.kw | changed))
    def test_exact_roles(self):
        j=self.make()
        r=bind(self.q,j,self.cid)
        self.assertEqual(r["affected_reported_release_candidate"],"13.0.325")
        self.assertFalse(r["scope_modified"])
        self.assertFalse(r["answer_approved"])
        for a in j["assignments"]:
            self.assertEqual(self.q[a["start"]:a["end"]],a["literal"])
    def test_partial_and_conflict(self):
        for specs,status in [(["1:AFFECTED_REPORTED"],"MENTION_REVIEW_INCOMPLETE"),
                             (["1:AFFECTED_REPORTED","2:AFFECTED_REPORTED"],"CONFLICTING_AFFECTED_REPORTS"),
                             (["1:AFFECTED_REPORTED","2:OTHER_OR_UNCERTAIN"],"ROLE_UNCERTAINTY_REMAINS")]:
            with self.subTest(specs=specs):
                r=bind(self.q,self.make(assignments=specs),self.cid)
                self.assertEqual(r["status"],status)
                self.assertIsNone(r["affected_reported_release_candidate"])
    def test_review_required(self):
        with self.assertRaises(ValueError):
            self.make(assert_roles=False)
    def test_invalid(self):
        for specs in ([],["0:AFFECTED_REPORTED"],["01:AFFECTED_REPORTED"],["3:AFFECTED_REPORTED"],["1:UNKNOWN"],["1:AFFECTED_REPORTED","1:COMPARISON_REPORTED"],[None]):
            with self.subTest(specs=specs),self.assertRaises(ValueError):
                self.make(assignments=specs)
    def test_stale(self):
        for fields in (dict(question_trace="0"*64),dict(mentions_trace="0"*64),dict(question_trace=None)):
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                self.make(**fields)
        for q,c in ((self.q,"other"),("prefix "+self.q,self.cid)):
            with self.assertRaises(ValueError):
                compose(q,c,**self.kw)
    def test_repeat_literal_distinct(self):
        q="DataWedge 13.0 then DataWedge 13.0"
        i=inspect(q,self.cid)
        j=compose(q,self.cid,question_trace=i["question_sha256"],mentions_trace=i["mentions_sha256"],
                  assignments=self.kw["assignments"],assert_roles=True)
        self.assertNotEqual(j["assignments"][0]["start"],j["assignments"][1]["start"])
        self.assertEqual(bind(q,j,self.cid)["affected_reported_release_candidate"],"13.0")
    def test_no_mention(self):
        q="unknown"
        i=inspect(q,self.cid)
        with self.assertRaises(ValueError):
            compose(q,self.cid,question_trace=i["question_sha256"],mentions_trace=i["mentions_sha256"],
                    assignments=["1:AFFECTED_REPORTED"],assert_roles=True)

if __name__=="__main__": unittest.main()
