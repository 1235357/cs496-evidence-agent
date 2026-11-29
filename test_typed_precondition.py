import unittest,hashlib
from typed_precondition import run,compare
class Typed(unittest.TestCase):
    def setUp(self):
        scope={'product':'example','version':'15.0','operation':'feature'}
        text='Authored test: requires 15.0.90 and Android 15, imager X.'
        b={**scope,'url':'https://techdocs.zebra.com/example/15-0/guide/feature/','excerpt_sha256':hashlib.sha256(text.encode()).hexdigest(),'review':'CALLER_REVIEW_ASSERTED'}
        self.p={**scope,'evidence':[{**b,'excerpt':text}],'requirements':[{**b,'state_key':'installed_version','kind':'VERSION_AT_LEAST','expected':'15.0.90'},{**b,'state_key':'platform','kind':'INTEGER_AT_LEAST','expected':15},{**b,'state_key':'imager','kind':'EXACT_LABEL','expected':'X'}],'state':{'installed_version':'15.0.9','platform':15,'imager':'X'}}
    def test_numeric_patch(self):
        self.assertEqual(run(self.p)['status'],'DOCUMENTED_PRECONDITION_NOT_MET')
        self.assertFalse(run(self.p)['provider_request_allowed_by_this_gate'])
    def test_minimum(self):
        self.p['state']['installed_version']='15.0.90'
        r=run(self.p);self.assertTrue(r['provider_request_allowed_by_this_gate']);self.assertFalse(r['device_observation_verified'])
    def test_ambiguous_width(self):
        self.p['state']['installed_version']='15.0'
        self.assertEqual(run(self.p)['status'],'CLARIFY_PRECONDITION_STATE')
    def test_unknown(self):
        self.p['state']={}
        self.assertEqual(run(self.p)['status'],'CLARIFY_PRECONDITION_STATE')
    def test_known_failure_precedes_unknown(self):
        del self.p['state']['imager'];self.assertEqual(run(self.p)['status'],'DOCUMENTED_PRECONDITION_NOT_MET')
    def test_wrong_scope(self):
        self.p['requirements'][0]['operation']='different'
        with self.assertRaises(ValueError):run(self.p)
    def test_missing_review(self):
        self.p['requirements'][0]['review']='UNREVIEWED'
        with self.assertRaises(ValueError):run(self.p)
    def test_wrong_hash(self):
        self.p['requirements'][0]['excerpt_sha256']='0'*64
        with self.assertRaises(ValueError):run(self.p)
    def test_duplicate(self):
        self.p['requirements'].append(self.p['requirements'][0])
        with self.assertRaises(ValueError):run(self.p)
    def test_versions(self):
        self.assertTrue(compare('VERSION_AT_LEAST','43.63.44.0','43.63.44.1'))
        self.assertFalse(compare('VERSION_AT_LEAST','15.0.90','15.0.9'))
        self.assertIsNone(compare('VERSION_AT_LEAST','15.0.90','15.0'))
        with self.assertRaises(ValueError):compare('VERSION_AT_LEAST','15.0.90','15.0.90-beta')
    def test_boolean_not_integer(self):
        with self.assertRaises(ValueError):compare('INTEGER_AT_LEAST',15,True)
if __name__=='__main__':unittest.main()
