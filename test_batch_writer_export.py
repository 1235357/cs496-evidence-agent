import unittest
import test_legacy_patch
from batch_review import prepare,write,verify
from batch_writer_export import export,main
from unittest.mock import patch
from case_workbench import json_bytes
from legacy_patch import build,archive

class BatchWriterTests(unittest.TestCase):
    def setUp(self):
        fixture=test_legacy_patch.PatchTests()
        fixture.setUp();self.addCleanup(fixture.doCleanups)
        self.d,self.s,self.i,self.j=fixture.d,fixture.s,fixture.i,fixture.j
    def test_batch_export(self):
        batch=self.d/'batch.json'
        batch.write_bytes(json_bytes({'cases':[{'manifest':'manifest.json','judgment':'judgment.json','role_judgment':None}]}))
        files,_=prepare(batch);out=self.d/'reviewed';write(out,files)
        blob,r=export(batch,out,1)
        self.assertEqual(blob,archive(build(self.s,self.i,self.j)[0]))
        self.assertFalse(r['publication_approved'])
        self.assertEqual(r['ordinal'],1)
        with patch('batch_writer_export.MAX_ZIP',len(blob)-1),self.assertRaisesRegex(ValueError,'exceeds limit'):export(batch,out,1)
        for bad in (0,2,True):
            with self.assertRaises(ValueError):export(batch,out,bad)
        import io
        from contextlib import redirect_stdout
        dest=self.d/'export.zip'
        args=['batch_writer_export.py',str(batch),'--review',str(out),'--ordinal','1','--output',str(dest)]
        with patch('sys.argv',args),redirect_stdout(io.StringIO()):
            main()
            with self.assertRaises(FileExistsError):main()
        with patch('sys.argv',args+['--verify']),redirect_stdout(io.StringIO()):main()
        self.assertEqual(dest.read_bytes(),blob)
        def changed(directory,source):
            result=verify(directory,source)
            f=self.d/'manifest.json';f.write_bytes(f.read_bytes()+b' ')
            return result
        with patch('batch_writer_export.verify_batch',side_effect=changed),self.assertRaisesRegex(ValueError,'case input drift'):export(batch,out,1)
        f=self.d/'manifest.json';f.write_bytes(f.read_bytes()[:-1])
        p=out/'index.html';p.write_bytes(p.read_bytes()+b'x')
        with self.assertRaises(ValueError):export(batch,out,1)
if __name__=='__main__':unittest.main()
