import unittest
from archive_sections import candidate_section
from archive_discovery import git_blob
class SectionTests(unittest.TestCase):
    def get(self,raw,anchor='a',blob=None):
        url='https://techdocs.zebra.com/fixture/1-0/'
        registry={'archive_commit':'r','rows':[{'url':url,'blob':blob or git_blob(raw)}]}
        return candidate_section(raw,url=url,anchor=anchor,registry=registry,revision='r')
    def test_section(self):
        raw=b'<main id="mainContent"><h2 id="a">Title</h2><p>Details</p><script>noise</script><h3>Sub</h3>More<h2>Other</h2>Outside</main>'
        self.assertEqual(self.get(raw)['text'],'Title Details Sub More')
    def test_invalid(self):
        self.assertEqual(self.get(b'<h2 id="x">Other</h2>')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
        self.assertEqual(self.get(b'<main id="mainContent"><h2 id="a">One</h2><div id="a">Two</div></main>')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
        self.assertEqual(self.get(b'<h2 id="a">One</h2>',blob='wrong')['status'],'UNVERIFIED_CAPTURE')
    def test_terminal_boundary_hidden(self):
        raw=b'<main id="mainContent"><h2 id="a">Title</h2>Body<div hidden>Secret</div><nav>Navigation</nav></main><footer>Outside</footer>'
        self.assertEqual(self.get(raw)['text'],'Title Body')
        self.assertEqual(self.get(b'<main id="mainContent"><div aria-hidden="true"><h2 id="a">Hidden</h2></div></main>')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
    def test_malformed_and_quarantine(self):
        self.assertEqual(self.get(b'<main id="mainContent"><h2 id="a">Title</h2>Unclosed')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
        raw=b'<main id="mainContent"><h2 id="a">Title</h2><p aria-hidden>Text</p></main>'
        self.assertEqual(self.get(raw)['text'],'Title Text')
        url='https://techdocs.zebra.com/fixture/1-0/'
        registry={'archive_commit':'r','rows':[{'url':url,'blob':git_blob(raw),'review':'QUARANTINE_FOR_VERSION_EVIDENCE'}]}
        self.assertEqual(candidate_section(raw,url=url,anchor='a',registry=registry,revision='r')['status'],'UNVERIFIED_CAPTURE')
        self.assertEqual(candidate_section(raw,url=url,anchor='a',registry=registry,revision='other')['status'],'UNVERIFIED_CAPTURE')
    def test_duplicate_id_and_implicit_container_end(self):
        self.assertEqual(self.get(b'<main id="mainContent"><h2 id="a" id="a">Title</h2></main>')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
        self.assertEqual(self.get(b'<body><main id="mainContent"><h2 id="a">Title</h2></body>')['status'],'ANCHOR_OR_CONTAINER_MISSING_OR_AMBIGUOUS')
    def test_conflicting_registry_and_invalid_shape(self):
        raw=b'<main id="mainContent"><h2 id="a">Title</h2></main>'
        url='https://techdocs.zebra.com/fixture/1-0/'
        registry={'archive_commit':'r','rows':[{'url':url,'blob':git_blob(raw)},{'url':url,'blob':'other'}]}
        self.assertEqual(candidate_section(raw,url=url,anchor='a',registry=registry,revision='r')['status'],'UNVERIFIED_CAPTURE')
        self.assertEqual(candidate_section(raw,url=url,anchor='a',registry={'archive_commit':'r','rows':[None]},revision='r')['status'],'UNVERIFIED_CAPTURE')
