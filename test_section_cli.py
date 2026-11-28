import json,tempfile,unittest
from pathlib import Path
from archive_discovery import git_blob
from section_cli import run
class SectionCLI(unittest.TestCase):
    def test_bound_capture_and_wrong_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); capture=root/'page.html'; registry=root/'registry.json'
            raw=b'<main id="mainContent"><h2 id="a">Example</h2><p>Candidate.</p></main>'
            capture.write_bytes(raw)
            url='https://techdocs.zebra.com/example/1-0/page'
            registry.write_text(json.dumps({'archive_commit':'r','rows':[{'url':url,'blob':git_blob(raw)}]}))
            actual=run(registry,capture,revision='r',url=url,anchor='a')
            self.assertEqual(actual['status'],'CANDIDATE_SECTION')
            self.assertFalse(actual['answer_approved'])
            self.assertEqual(run(registry,capture,revision='r',url=url.replace('1-0','2-0'),anchor='a')['status'],'UNVERIFIED_CAPTURE')
            self.assertEqual(run(registry,capture,revision='wrong',url=url,anchor='a')['status'],'UNVERIFIED_CAPTURE')
    def test_invalid_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'data';p.write_text('{"rows":[null]}')
            with self.assertRaises(ValueError):
                run(p,p,revision='r',url='https://techdocs.zebra.com/example/1-0',anchor='a')
