import unittest
from candidate_patch import apply,sha
class Patch(unittest.TestCase):
    def setUp(self):
        self.raw=b'<main id="mainContent"><h2 id="first">Title</h2><p>Original</p><pre><code>example</code></pre><h2 id="other">Another</h2><p>Other</p></main>'
        self.r={'status':'EDITORIAL_REVIEW_REQUIRED','publication_approved':False,'binding':{'anchor':'first','raw_sha256':sha(self.raw)},'proposed_text':'New & improved'}
    def test_replacement(self):
        a=apply(self.raw,self.r,operation='REPLACE_PARAGRAPH',expected_text='Original');self.assertEqual(a['original'],self.raw);self.assertIn(b'<p>New &amp; improved</p>',a['clean']);self.assertIn(b'<del>Original</del> <ins>New &amp; improved</ins>',a['marked']);self.assertIn(b'<pre><code>example</code></pre>',a['marked'])
    def test_insertion(self):
        a=apply(self.raw,self.r,operation='INSERT_AFTER_PARAGRAPH',expected_text='Original');self.assertIn(b'<p>Original</p><p>New &amp; improved</p>',a['clean']);self.assertIn(b'<p>Original</p><p><ins>New &amp; improved</ins></p>',a['marked'])
    def test_wrong_section(self):
        with self.assertRaises(ValueError):apply(self.raw,self.r,operation='REPLACE_PARAGRAPH',expected_text='Other')
    def test_stale_capture(self):
        with self.assertRaises(ValueError):apply(self.raw+b'\n',self.r,operation='REPLACE_PARAGRAPH',expected_text='Original')
    def test_no_edit(self):
        self.r['status']='NO_EDIT_CANDIDATE_AT_THIS_REVIEW'
        with self.assertRaises(ValueError):apply(self.raw,self.r,operation='REPLACE_PARAGRAPH',expected_text='Original')
    def test_excluded_paragraph(self):
        raw=b'<main id="mainContent"><h2 id="first">Title</h2><aside><p>Original</p></aside><p>Visible</p></main>'
        self.r['binding']['raw_sha256']=sha(raw)
        with self.assertRaises(ValueError):apply(raw,self.r,operation='REPLACE_PARAGRAPH',expected_text='Original')
    def test_outside_article(self):
        raw=b'<main id="mainContent"><h2 id="first">Title</h2><p>Visible</p></main><p>Original</p>'
        self.r['binding']['raw_sha256']=sha(raw)
        with self.assertRaises(ValueError):apply(raw,self.r,operation='REPLACE_PARAGRAPH',expected_text='Original')
    def test_subheading_scope(self):
        raw=b'<main id="mainContent"><h2 id="first">Title</h2><h3>Other topic</h3><p>Original</p></main>'
        self.r['binding']['raw_sha256']=sha(raw)
        with self.assertRaises(ValueError):apply(raw,self.r,operation='REPLACE_PARAGRAPH',expected_text='Original')
if __name__=='__main__':unittest.main()
