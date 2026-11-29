import unittest
from version_mentions import mentions
class Tests(unittest.TestCase):
 def test_explicit(self):
  s='A tablet has Android 14 and DataWedge version 15.0.9.';o=mentions(s);self.assertEqual([x['literal'] for x in o['mentions']],['15.0.9']);self.assertEqual(s[o['mentions'][0]['start']:o['mentions'][0]['end']],'15.0.9');self.assertIsNone(o['installed_release'])
 def test_compare(self):
  o=mentions('DataWedge 8.2.60 works while DataWedge 13+ does not; docs DataWedge 15.0.');self.assertEqual([x['literal'] for x in o['mentions']],['8.2.60','13+','15.0']);self.assertTrue(all(x['role']=='UNREVIEWED_MENTION' for x in o['mentions']));self.assertIsNone(o['document_edition'])
 def test_no_guess(self):
  self.assertFalse(mentions('TC26, Android 14, 42.7.35.0, DataCapture1, DataWedge latest')['mentions'])
 def test_no_partial(self):
  self.assertFalse(mentions('DataWedge 1.2.3.4.5; DataWedge 15.0-beta')['mentions'])
 def test_repeated(self):
  self.assertEqual(len(mentions('DataWedge 8.1.39 and DataWedge 8.1.39')['mentions']),2)
 def test_bounds(self):
  for x in ['',None,'x'*16001,'DataWedge 1.2 '*33]:
   with self.assertRaises(ValueError):mentions(x)
if __name__=='__main__':unittest.main()
