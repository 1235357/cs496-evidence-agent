import copy,unittest
from evaluation_admission import admit, _binding_key

def identity(n,p='dw'):
    b={'url':'https://techdocs.zebra.com/example/'+str(n),'anchor':'example'}
    return dict(author_capture_sha256='%064x'%(100+n),source_binding_sha256s=[_binding_key(b)],passage_sha256s=['%064x'%(200+n)],case_id='case-'+str(n),source_url='https://developer.zebra.com/content/case-'+str(n),question_sha256=('%064x'%n),families=['family-'+str(n)],document_lineages=['doc-'+str(n)],product=p)
def candidate(n,p='dw'):
    return dict(identity(n,p),curation_exposure='AUTHOR_ONLY_ATTESTED',annotation_status='CALLER_ADJUDICATED_PRE_OUTPUT',annotation_receipt_sha256='d'*64,curation_receipt_sha256='e'*64,
                evidence=[dict(url='https://techdocs.zebra.com/example/'+str(n),anchor='example',capture_sha256='%064x'%(300+n),passage_sha256='%064x'%(200+n),edition='1.0',review_status='CALLER_ADJUDICATED',document_lineage='doc-'+str(n))])
class Admission(unittest.TestCase):
    def test_candidate_not_approval(self):
        r=admit([identity(1)],[candidate(2),candidate(3,'printer')])
        self.assertEqual([x['cohort'] for x in r['rows']],['WITHIN_PRODUCT_NEW_FAMILY','NEW_PRODUCT_TRANSFER_CANDIDATE'])
        self.assertTrue(all(x['status']=='ELIGIBLE_FOR_INDEPENDENT_REVIEW' for x in r['rows']))
        self.assertFalse(r['certified_holdout']);self.assertFalse(r['source_family_independence_verified']);self.assertFalse(r['pretraining_clean_verified'])
    def test_overlap_each_dimension(self):
        for field in ('case_id','source_url','question_sha256','families','document_lineages','author_capture_sha256','source_binding_sha256s','passage_sha256s'):
            c=candidate(2);c[field]=identity(1)[field];r=admit([identity(1)],[c]);self.assertIn('EXPOSED_'+field.upper(),r['rows'][0]['reasons'])
    def test_duplicate_rejects_both(self):
        for field in ('case_id','source_url','question_sha256','families','document_lineages','author_capture_sha256','source_binding_sha256s','passage_sha256s'):
            a,b=candidate(2),candidate(3);b[field]=a[field];r=admit([identity(1)],[a,b]);self.assertTrue(all('DUPLICATE_'+field.upper() in x['reasons'] for x in r['rows']))
    def test_no_replies_no_missing_review(self):
        c=candidate(2);c['curation_exposure']='REPLIES_SEEN';c['annotation_status']='PENDING';c['evidence']=[]
        r=admit([identity(1)],[c])['rows'][0]
        self.assertEqual(r['status'],'REJECTED');self.assertEqual(len(r['reasons']),4)
    def test_official_source_and_hash(self):
        for url in ('https://techdocs.zebra.com.evil.invalid/example','http://techdocs.zebra.com/example','https://user@techdocs.zebra.com/example','https://techdocs.zebra.com/example?','https://techdocs.zebra.com/example#x'):
            c=candidate(2);c['evidence'][0]['url']=url;self.assertIn('OFFICIAL_EVIDENCE_BINDING_MISSING',admit([identity(1)],[c])['rows'][0]['reasons'])
    def test_lineage_and_batch_fail_closed(self):
        c=candidate(2);c['evidence'][0]['document_lineage']='different';self.assertIn('OFFICIAL_EVIDENCE_BINDING_MISSING',admit([identity(1)],[c])['rows'][0]['reasons'])
        invalid=candidate(3);invalid['unknown']=True
        self.assertIn('BATCH_HAS_INVALID_IDENTITY',admit([identity(1)],[candidate(2),invalid])['rows'][0]['reasons'])
    def test_url_canonical_and_receipts(self):
        c=candidate(2);c['source_url']+='/title';self.assertEqual(admit([identity(1)],[c])['rows'][0]['reasons'],['INVALID_CANDIDATE_IDENTITY'])
        c=candidate(2);c['annotation_receipt_sha256']='unknown';self.assertIn('PRE_OUTPUT_REVIEW_MISSING',admit([identity(1)],[c])['rows'][0]['reasons'])
    def test_identical_capture_or_passage_conflict_and_placeholder(self):
        a,b=candidate(2),candidate(3)
        b['evidence'][0]=copy.deepcopy(a['evidence'][0]);b['evidence'][0]['document_lineage']='doc-3'
        b['source_binding_sha256s']=a['source_binding_sha256s'];b['passage_sha256s']=a['passage_sha256s']
        r=admit([identity(1)],[a,b]);self.assertTrue(all(x['status']=='REJECTED' for x in r['rows']))
        c=candidate(2);c['families']=['unknown'];self.assertEqual(admit([identity(1)],[c])['rows'][0]['reasons'],['INVALID_CANDIDATE_IDENTITY'])
        self.assertEqual(len(admit([identity(1)],[candidate(2)])['candidate_set_sha256']),64)
    def test_forged_evidence_identity_fails_batch(self):
        a,b=candidate(2),candidate(3)
        b['evidence'][0]=copy.deepcopy(a['evidence'][0]);b['evidence'][0]['document_lineage']='doc-3'
        r=admit([identity(1)],[a,b]);self.assertTrue(all('BATCH_HAS_INCOMPLETE_EVIDENCE_IDENTITY' in x['reasons'] for x in r['rows']))
    def test_excluded_source_is_history_only(self):
        old=identity(1);old['source_url']='https://stackoverflow.com/questions/1'
        c=candidate(2);c['source_url']='https://stackoverflow.com/questions/2'
        r=admit([old],[c,candidate(3)])
        self.assertEqual(r['rows'][0]['status'],'REJECTED')
        self.assertIn('CANDIDATE_SOURCE_NOT_ZEBRA_FORUM',r['rows'][0]['reasons'])
        self.assertEqual(r['rows'][1]['status'],'ELIGIBLE_FOR_INDEPENDENT_REVIEW')
        c['source_url']=old['source_url']
        self.assertIn('EXPOSED_SOURCE_URL',admit([old],[c])['rows'][0]['reasons'])
    def test_official_legacy_thread_canonical(self):
        c=candidate(2);c['source_url']='https://developer.zebra.com/thread/33347'
        self.assertEqual(admit([identity(1)],[c])['rows'][0]['status'],'ELIGIBLE_FOR_INDEPENDENT_REVIEW')
        c['source_url']+='?x=1'
        self.assertEqual(admit([identity(1)],[c])['rows'][0]['reasons'],['INVALID_CANDIDATE_IDENTITY'])
    def test_invalid_index_and_schema(self):
        with self.assertRaises(ValueError):admit([], [candidate(2)])
        c=candidate(2);c['unknown']=True;self.assertEqual(admit([identity(1)],[c])['rows'][0]['reasons'],['INVALID_CANDIDATE_IDENTITY'])
if __name__=='__main__':unittest.main()
