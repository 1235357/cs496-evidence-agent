import hashlib,json,unittest
from archive_discovery import git_blob
from archive_workflow import gather
from evidence_review_workflow import review_candidate
class EvidenceReview(unittest.TestCase):
    def setUp(self):
        self.url='https://techdocs.zebra.com/example/1-0/page'
        raw=b'<main id="mainContent"><h2 id="a">Title</h2><p>Details</p></main>'
        self.result=gather(question='Question',product='example',version='1.0',operation='lookup',revision='r',registry={'archive_commit':'r','rows':[{'url':self.url,'blob':git_blob(raw)}]},captures=[{'url':self.url,'anchor':'a','raw':raw}])
        self.mapping={'url':self.url,'anchor':'a','text_sha256':self.result['sections'][0]['text_sha256'],'role':'guide','statement':'Caller interpretation','conflict_group':None,'value':None}
        self.attempt={'draft':json.dumps({'answer':'Candidate','unknown':'Runtime','sources':[self.url],'action':'CLARIFY'}),'finish_reason':'EOS'}
    def test_trace_and_mapping(self):
        out=review_candidate(self.result,[self.mapping],[self.attempt])
        self.assertEqual(out['status'],'REVIEW_CANDIDATE');self.assertFalse(out['answer_approved'])
    def test_reject_tampering(self):
        self.result['question']='changed'
        with self.assertRaises(ValueError): review_candidate(self.result,[self.mapping],[self.attempt])
    def test_reject_unbound_mapping(self):
        self.mapping['anchor']='other'
        with self.assertRaises(ValueError): review_candidate(self.result,[self.mapping],[self.attempt])
    def test_reject_multiple_role_mapping_for_same_section(self):
        with self.assertRaises(ValueError): review_candidate(self.result,[self.mapping,self.mapping],[self.attempt])

    def test_binding_kept(self):
        out=review_candidate(self.result,[self.mapping],[self.attempt])
        self.assertEqual(out['mapping_bindings'][0]['text_sha256'],self.mapping['text_sha256'])
        self.assertEqual(out['mapping_bindings'][0]['anchor'],'a')
        self.assertNotIn('statement',out['mapping_bindings'][0])
