import hashlib,json,unittest
from claim_review import review_claims
class ClaimReview(unittest.TestCase):
    def setUp(self):
        text='Use a version placeholder; the numeric example is historical.'
        self.source={'url':'https://example.org/docs','anchor':'sdk','text':text,'text_sha256':hashlib.sha256(text.encode()).hexdigest()}
        self.draft=json.dumps({'answer':'The page version determines the SDK version.','sources':[self.source['url']]})
        self.a={k:self.source[k] for k in ('url','anchor','text_sha256')}
        self.a.update(claim='The page version determines the SDK version.',excerpt='Use a version placeholder',verdict='INSUFFICIENT',reason='No mapping is supplied.')
    def review(self, annotations=None,coverage=False):
        return review_claims(draft=self.draft,sections=[self.source],annotations=[self.a] if annotations is None else annotations,coverage_asserted=coverage)
    def test_insufficient(self):
        self.assertEqual(self.review()['status'],'RETRIEVE_OR_CLARIFY')
    def test_contradiction(self):
        self.a['verdict']='CONTRADICTED'
        self.assertEqual(self.review()['status'],'REJECT_CONTRADICTED_CLAIM')
    def test_supported_never_approved(self):
        self.a['verdict']='SUPPORTED'
        r=self.review(coverage=True)
        self.assertEqual(r['status'],'CALLER_SUPPORT_ASSERTED_REVIEW_REQUIRED')
        self.assertFalse(r['answer_approved']);self.assertFalse(r['semantic_entailment_verified'])
    def test_no_annotations(self):
        self.assertEqual(self.review([],True)['status'],'SEMANTIC_REVIEW_INCOMPLETE')
    def test_bad_excerpt(self):
        self.a['excerpt']='invented'
        with self.assertRaises(ValueError): self.review()
    def test_bad_claim(self):
        self.a['claim']='invented'
        with self.assertRaises(ValueError): self.review()
    def test_bad_hash(self):
        self.source['text']+=' changed'
        with self.assertRaises(ValueError): self.review()
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.review([self.a,self.a])

    def test_string_is_not_citation_list(self):
        self.draft=json.dumps({'answer':self.a['claim'],'sources':'prefix '+self.source['url']+' suffix'})
        with self.assertRaises(ValueError): self.review()
    def test_duplicate_json_answer_rejected(self):
        self.draft='{"answer":"first",'+self.draft[1:]
        with self.assertRaises(ValueError): self.review()
    def test_duplicate_citation_rejected(self):
        self.draft=json.dumps({'answer':self.a['claim'],'sources':[self.source['url']]*2})
        with self.assertRaises(ValueError): self.review()
