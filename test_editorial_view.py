from html.parser import HTMLParser
import unittest
from editorial_view import render, source_link
class Elements(HTMLParser):
    def __init__(self):super().__init__();self.tags=[]
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))
class EditorialView(unittest.TestCase):
    def test_semantic_report(self):
        b={'url':'https://techdocs.zebra.com/example/','anchor':'section','text_sha256':'a'*64,'raw_sha256':'b'*64}
        record=dict(case_id='authored-example',question_sha256='e'*64,category='navigation',product='example',edition='1.0',binding=b,rationale='Review rationale',proposed_text='Suggested wording',family_caller_asserted='thread',review_trace_sha256='c'*64)
        group=dict(product='example',edition='1.0',url=b['url'],anchor=b['anchor'],category='navigation',caller_asserted_family_count=1,cases=['authored-example'])
        h=render(dict(records=[record],no_edit=[dict(case_id='second',rationale='Need details',review_trace_sha256='d'*64)],groups=[group]))
        p=Elements();p.feed(h);ids={a['id'] for _,a in p.tags if 'id' in a};links=[a['href'] for tag,a in p.tags if tag=='a']
        self.assertEqual(len([1 for t,_ in p.tags if t=='h1']),1)
        self.assertEqual(len([1 for t,_ in p.tags if t=='details']),1)
        self.assertEqual([a for a in links if a.startswith('#')],['#candidates','#no-edit','#groups'])
        self.assertTrue(all(x[1:] in ids for x in links if x.startswith('#')))
        self.assertIn('https://techdocs.zebra.com/example/#section',links)
        self.assertIn('Candidate review only',h)
        self.assertIn('d'*64,h);self.assertIn('e'*64,h);self.assertIn('a'*64,h);self.assertIn('b'*64,h)
        self.assertTrue(all(a.get('rel')=='noreferrer' for t,a in p.tags if t=='a' and a['href'].startswith('https:')))
        self.assertTrue(any(t=='meta' and a.get('name')=='referrer' and a.get('content')=='no-referrer' for t,a in p.tags))
        self.assertFalse(any(t in ('form','script','iframe') for t,_ in p.tags))
    def test_source_link_allowlist_and_escaping(self):
        for url in ('javascript:alert(1)','http://techdocs.zebra.com/x','https://techdocs.zebra.com.evil.invalid/x','https://user@techdocs.zebra.com/x','https://techdocs.zebra.com:443/x','https://techdocs.zebra.com/x?q=1','https://techdocs.zebra.com/x#wrong','https://techdocs.zebra.com/\nx','https://techdocs.zebra.com/x y'):
            with self.subTest(url=url):
                p=Elements();p.feed(source_link({'url':url,'anchor':'x" <script>bad</script>'}))
                self.assertFalse(any(t in ('a','script') for t,_ in p.tags))
        p=Elements();p.feed(source_link({'url':'https://techdocs.zebra.com/x','anchor':'a" onclick="bad <script>bad</script>'}))
        self.assertEqual(len(p.tags),1)
        self.assertEqual(p.tags[0][0],'a')
        self.assertEqual(set(p.tags[0][1]),{'rel','href'})
        self.assertIn('onclick="bad',p.tags[0][1]['href'])
    def test_escaped_dynamic_content(self):
        danger='<script>alert(1)</script><img src=x onerror=evil> & "'
        b={'url':'https://techdocs.zebra.com/x','anchor':danger,'text_sha256':'a'*64,'raw_sha256':'b'*64}
        r=dict(case_id=danger,category=danger,product=danger,edition=danger,binding=b,rationale=danger,proposed_text=danger,family_caller_asserted=danger,question_sha256='e'*64,review_trace_sha256='c'*64)
        h=render(dict(records=[r],no_edit=[dict(case_id=danger,rationale=danger,review_trace_sha256='d'*64)],groups=[dict(product=danger,edition=danger,category=danger,url=b['url'],anchor=danger,caller_asserted_family_count=1,cases=[danger])]))
        p=Elements();p.feed(h)
        self.assertFalse(any(t in ('script','img','iframe','form') or any(k.startswith('on') for k in a) for t,a in p.tags))
        self.assertIn('&lt;script&gt;',h)
    def test_empty(self):
        h=render(dict(records=[],no_edit=[],groups=[]))
        self.assertIn('No candidate changes.',h);self.assertIn('No explicit no-edit decisions.',h);self.assertIn('No candidate groups.',h)
if __name__=='__main__':unittest.main()
