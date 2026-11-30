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
    def inline(self,raw,expected='RECEIVE_RESULT',new='SEND_RESULT'):
        self.r['binding']['raw_sha256']=sha(raw);self.r['proposed_text']=new
        return apply(raw,self.r,operation='REPLACE_INLINE_CODE_TOKEN',expected_text=expected)
    def test_inline_preserves_rich_markup(self):
        raw=b'<main id="mainContent"><h2 id="first">Overview</h2><p><strong>Intro</strong> <code>RECEIVE_RESULT</code> and <code>COMMAND_IDENTIFIER</code>. See <a href="#next">Example</a>.</p><h2 id="next">Prototype</h2><pre><code>SEND_RESULT</code></pre></main>'
        r=self.inline(raw)
        self.assertEqual(r['clean'],raw.replace(b'<code>RECEIVE_RESULT</code>',b'<code>SEND_RESULT</code>'))
        self.assertEqual(r['marked'],raw.replace(b'<code>RECEIVE_RESULT</code>',b'<del><code>RECEIVE_RESULT</code></del> <ins><code>SEND_RESULT</code></ins>'))
    def test_inline_ambiguous_or_nonvisible(self):
        cases=(
            '<p><code>RECEIVE_RESULT</code> <code>RECEIVE_RESULT</code></p>',
            '<p><span hidden><code>RECEIVE_RESULT</code></span></p>',
            '<p><code hidden>RECEIVE_RESULT</code></p>',
            '<div style="display:none"><p><code>RECEIVE_RESULT</code></p></div>',
            '<p><a href="#"><code>RECEIVE_RESULT</code></a></p>',
            '<p><code><em>RECEIVE_RESULT</em></code></p>',
            '<p><!-- <code>RECEIVE_RESULT</code> --></p>',
            '<pre><code>RECEIVE_RESULT</code></pre>',
            '<p><code>RECEIVE_RESULT</code></p><h3 hidden id="first">Duplicate</h3>',
            '<p><code>RECEIVE_RESULT</code></p><h3>Other</h3><p><code>RECEIVE_RESULT</code></p>',
            '<p><code>RECEIVE_RESULT</code></p><script><code>RECEIVE_RESULT</code></script>',
        )
        for body in cases:
            with self.subTest(body=body):
                raw=('<main id="mainContent"><h2 id="first">Title</h2>'+body+'</main>').encode()
                with self.assertRaises(ValueError):self.inline(raw)
    def test_inline_heading_scope_boundary(self):
        for raw in (
            b'<main id="mainContent"><section><h2 id="first">Overview</h2><p>First section.</p></section><section><p><code>RECEIVE_RESULT</code></p></section></main>',
            b'<main id="mainContent"><h2 id="first">Overview<p><code>RECEIVE_RESULT</code></p></h2></main>',
            b'<main id="mainContent"><h2 id="first">Overview</h2><div><p><code>RECEIVE_RESULT</code></p></div></main>',
        ):
            with self.subTest(raw=raw),self.assertRaises(ValueError):self.inline(raw)
    def test_inline_no_arbitrary_text(self):
        raw=b'<main id="mainContent"><h2 id="first">Title</h2><p><code>RECEIVE_RESULT</code></p></main>'
        with self.assertRaises(ValueError):self.inline(raw,new='<script>')
if __name__=='__main__':unittest.main()
