import csv, io, unittest
from batch_review_csv import export, cell, HEADERS
from batch_review import prepare, write
import test_batch_review as fixture_module

class ReviewCSV(unittest.TestCase):
    def setUp(self):
        fixture=fixture_module.BatchReviewTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture=fixture
    def test_preserves_invalid_and_stopped(self):
        f=self.fixture
        batch=f.spec([f.entry,dict(f.entry,judgment='missing.json')])
        files,_=prepare(batch)
        out=f.root/'review'
        write(out,files)
        data,receipt=export(batch,out)
        rows=list(csv.reader(io.StringIO(data.decode('utf-8-sig'))))
        self.assertEqual(tuple(rows[0]),HEADERS)
        self.assertEqual([r[2] for r in rows[1:]],['PRECONDITION_REVIEW_REQUIRED','INVALID_INPUT'])
        self.assertEqual(rows[2][4],'')
        self.assertEqual(receipt['case_count'],2)
        self.assertEqual(sum(receipt['status_counts'].values()),2)
        self.assertFalse(receipt['publication_approved'])
        self.assertEqual(export(batch,out),(data,receipt))
        (out/'summary.json').write_text('tampered')
        with self.assertRaises(ValueError):
            export(batch,out)
    def test_cli_write_verify_and_mismatch(self):
        from batch_review_csv import main
        from unittest.mock import patch
        from contextlib import redirect_stdout
        f=self.fixture
        batch=f.spec([f.entry])
        files,_=prepare(batch)
        review=f.root/'review'
        write(review,files)
        dest=f.root/'queue.csv'
        argv=['batch_review_csv.py',str(batch),'--review',str(review),'--output',str(dest)]
        with patch('sys.argv',argv),redirect_stdout(io.StringIO()):
            main()
            with self.assertRaises(FileExistsError):
                main()
        with patch('sys.argv',argv+['--verify']),redirect_stdout(io.StringIO()):
            main()
            dest.write_bytes(b'x')
            with self.assertRaises(ValueError):
                main()
    def test_spreadsheet_text(self):
        for s in ('=1',' +1','-1','@SUM(1)','\ttext'):
            self.assertEqual(cell(s),"'" + s)
        self.assertEqual(cell('ZF-example'),'ZF-example')
