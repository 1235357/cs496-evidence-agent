import unittest
from test_legacy_route import LegacyRoute
from legacy_patch import build,archive,verify,OLD_ITEM,locate,main
from legacy_reference import OLD

class PatchTests(LegacyRoute):
    source_fixture='<main id="mainContent"><h4 id="notes">Notes:</h4><ul>'+OLD_ITEM+'</ul></main>'
    def test_patch(self):
        f,r=build(self.s,self.i,self.j)
        self.assertIn(OLD.encode(),f['original.source.txt'])
        self.assertIn(b'<del>',f['marked.source.txt'])
        self.assertNotIn(OLD.encode(),f['clean.source.txt'])
        self.assertIn(b'#buildconfiguration',f['clean.source.txt'])
        self.assertFalse(r['publication_approved'])
        z=archive(f);verify(z,build(self.s,self.i,self.j)[0])
        with self.assertRaises(ValueError):verify(z+b'!',f)
    def test_cli(self):
        from contextlib import redirect_stdout
        import io
        output=self.d/"candidate.zip"
        args=[str(self.d/"manifest.json"), "--judgment",str(self.d/"judgment.json"),"--output",str(output)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(args),0)
            before=output.read_bytes()
            self.assertEqual(main(args),1)
            self.assertEqual(output.read_bytes(),before)
            self.assertEqual(main(args+["--verify"]),0)
            output.write_bytes(before+b'x')
            self.assertEqual(main(args+["--verify"]),1)
    def test_hidden_and_comment(self):
        old=OLD_ITEM
        changed=old.replace("The x's in the sample above MUST be replaced with","Use")
        for wrong in ("<!--"+old+"-->", '<div hidden>'+old+'</div>', '<h4 id="other">Other</h4>'+old):
            raw=('<main id="mainContent"><h4 id="notes">Notes:</h4><ul>'+changed+wrong+'</ul></main>').encode()
            self.assertRaises(ValueError,locate,raw)
    def test_drift(self):
        self.i['captures'][0]['raw']+=b' '
        with self.assertRaises(ValueError):build(self.s,self.i,self.j)
if __name__=='__main__':unittest.main()
