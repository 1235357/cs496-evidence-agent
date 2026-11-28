import unittest
from archive_discovery import discover,git_blob
class ArchiveDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.root='https://techdocs.zebra.com/datawedge/15-0'
        self.raw=b'<a title="Source: https://techdocs.zebra.com/datawedge/15-0/guide/api">API</a><a title="Source: https://techdocs.zebra.com/datawedge/14-0/guide/api">Wrong version</a><a title="Source: https://techdocs.zebra.com.example.org/datawedge/15-0/api">Wrong host</a>'
        self.registry={'archive_commit':'synthetic','rows':[{'url':self.root,'blob':git_blob(self.raw),'review':'ALIGNED_LANDING_EDITION_NOT_EVIDENCE_APPROVAL'}]}
    def test_same_version(self):
        r=discover(self.registry,'synthetic',self.root,self.raw,['api'])
        self.assertEqual(len(r['links']),1)
        self.assertEqual(r['links'][0]['status'],'TARGET_CONTENT_NOT_VERIFIED')
        self.assertFalse(r['answer_approved'])
    def test_other_terms(self):
        self.assertEqual(discover(self.registry,'synthetic',self.root,self.raw,['ocr'])['status'],'NO_MATCHING_LINKS')
    def test_unverified(self):
        self.assertEqual(discover(self.registry,'wrong',self.root,self.raw)['status'],'UNVERIFIED_CAPTURE')
        self.assertEqual(discover(self.registry,'synthetic',self.root,self.raw+b' ')['status'],'UNVERIFIED_CAPTURE')
    def test_quarantine(self):
        self.registry['rows'][0]['review']='QUARANTINE_FOR_VERSION_EVIDENCE'
        self.assertEqual(discover(self.registry,'synthetic',self.root,self.raw)['status'],'QUARANTINED_CAPTURE')
