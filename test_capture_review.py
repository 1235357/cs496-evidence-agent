import unittest
from capture_review import capture_review,sha
def capture(v,operation,direction,rule='String containing the URI of the source file',mx='10.1'):
    return dict(edition=v,url='https://techdocs.zebra.com/stagenow/'+v.replace('.','-')+'/csp/file/#target-uri',heading='Target URI',direction_text=direction,input_rule_text=rule,operation=operation,mx_min=mx,parameter='TargetURI')
OLD=capture('2.5','Transfer/Copy','Used to specify the location (URI) of the file to copy from a remote server to the device.',mx='4.3')
NEW=capture('5.4','Upload File(s)','Used to enter the location (URI) of the file to copy from the device to a remote server.')
class Capture(unittest.TestCase):
    def test_old_new(self):
        for v,c,want in [('2.5',OLD,'NO_EDIT'),('5.4',NEW,'REVIEW_EDIT')]:
            r=capture_review(requested_version=v,capture=c)
            self.assertEqual(r['review']['candidate_editorial_action'],want)
            self.assertEqual(r['source_projection_sha256'],sha(c))
            self.assertFalse(r['publication_approved'])
    def test_wrong_version(self):
        r=capture_review(requested_version='2.5',capture=NEW)
        self.assertEqual(r['review']['status'],'RETRIEVE_APPLICABLE_VERSION')
    def test_wrong_minimum(self):
        with self.assertRaises(ValueError):capture_review(requested_version='5.4',capture=dict(NEW,mx_min='4.3'))
    def test_wrong_parameter(self):
        with self.assertRaises(ValueError):capture_review(requested_version='5.4',capture=dict(NEW,parameter='SourceURI'))
    def test_unrecognized_cue(self):
        with self.assertRaises(ValueError):capture_review(requested_version='5.4',capture=dict(NEW,input_rule_text='URI for file'))
    def test_contradictory_metadata(self):
        c=dict(NEW,direction_text=OLD['direction_text'])
        self.assertIsNone(capture_review(requested_version='5.4',capture=c)['review']['candidate_editorial_action'])
    def test_authored_corrected_rule(self):
        c=dict(NEW,input_rule_text='String specifying the destination URI on the remote server.')
        self.assertEqual(capture_review(requested_version='5.4',capture=c)['review']['candidate_editorial_action'],'NO_EDIT')
