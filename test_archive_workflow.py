import unittest
from archive_workflow import gather
from archive_discovery import git_blob

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.raw=b'<main id="mainContent"><h2 id="a">Title</h2><p>Detail</p></main>'
        self.url='https://techdocs.zebra.com/example/1-0/page'
        self.reg={'archive_commit':'r','rows':[{'url':self.url,'blob':git_blob(self.raw)}]}
    def gather(self,version,captures):
        return gather(question='Question',product='example',version=version,operation='lookup',revision='r',registry=self.reg,captures=captures)
    def test_versioned_candidate_never_reviewed(self):
        rows=[{'url':self.url,'anchor':'a','raw':self.raw}]
        result=self.gather('1.0',rows)
        self.assertEqual(result['status'],'CANDIDATE_REVIEW_REQUIRED')
        self.assertFalse(result['answer_approved'])
        self.assertFalse(result['operation_mapping_verified'])
        self.assertEqual(result,self.gather('1.0',rows))
    def test_wrong_and_unknown_version(self):
        rows=[{'url':self.url,'anchor':'a','raw':self.raw}]
        self.assertEqual(self.gather(None,rows)['sections'],[])
        actual=self.gather('2.0',rows)
        self.assertEqual(actual['status'],'MISSING_VERSIONED_EVIDENCE')
        self.assertEqual(actual['sections'][0]['status'],'VERSION_OR_PRODUCT_MISMATCH')
    def test_missing_anchor_and_bound(self):
        rows=[{'url':self.url,'anchor':'absent','raw':self.raw}]
        self.assertEqual(self.gather('1.0',rows)['status'],'MISSING_VERSIONED_EVIDENCE')
        with self.assertRaises(ValueError): self.gather('1.0',rows*33)
