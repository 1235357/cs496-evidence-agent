import hashlib
import unittest
from copy import deepcopy
from planner_input import build, exact_text
from retrieval_cli import candidates
from review_selection import compose
import test_scope_handoff as fixtures

class InputAdapter(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Handoff()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.s,self.si=self.f.inputs('RUNTIME','14.1.8')
        self.url=self.f.f.url
    def invoke(self,urls=None,judgment=None):
        return build(self.s,self.si,[self.url] if urls is None else urls,judgment)
    def test_runtime(self):
        got=self.invoke()
        self.assertEqual(got['version'],'14.0')
        self.assertEqual(got['version_context']['reported_installed_version'],'14.1.8')
        self.assertEqual(got['source_urls'],[self.url])
        self.assertFalse(got['source_applicability_reviewed'])
        self.assertEqual(got['action'],'plan')
    def test_unknown_runtime(self):
        self.s['review']['task']['installed_release']=None
        self.assertIsNone(self.invoke()['version_context']['reported_installed_version'])
    def test_planning(self):
        self.s,self.si=self.f.inputs('PLANNING',None,'14.1.8')
        v=self.invoke()['version_context']
        self.assertEqual(v,{'kind':'planning','reported_installed_version':None,'target_configuration_state':'undecided','target_configuration':None,'installed_version_relevant':False})
    def test_reject_intent(self):
        for purpose in ('DOCUMENT_FACT','UNCERTAIN'):
            self.s,self.si=self.f.inputs(purpose)
            with self.assertRaises(ValueError):self.invoke()
    def test_no_review_and_conflict(self):
        self.s['conflict']=True
        with self.assertRaises(ValueError):self.invoke()
        self.s['conflict']=False
        self.s['review']=None
        with self.assertRaises(ValueError):self.invoke()
    def test_url_counts(self):
        self.assertEqual(len(self.invoke([self.url,self.url+'#edition'])['source_urls']),2)
        for urls in ([],[self.url,self.url],[self.url,self.url+'#a',self.url+'#b']):
            with self.assertRaises(ValueError):self.invoke(urls)
    def test_url_validation(self):
        for url in (self.url.replace('14-0','14-00'),self.url.replace('14-0','14-01'),self.url+'../a',self.url+'?x=1',self.url+'?',self.url+'#',self.url+'#a%20b',self.url.replace('https','http'),self.url.replace('techdocs.zebra.com','techdocs.zebra.com:443'),self.url.replace('techdocs.zebra.com','user@techdocs.zebra.com'),self.url.replace('/14-0/','/14-01/')):
            with self.subTest(url=url),self.assertRaises(ValueError):self.invoke([url])
    def test_url_length(self):
        u=self.url+'a'*(1200-len(self.url))
        self.assertEqual(self.invoke([u])['source_urls'],[u])
        with self.assertRaises(ValueError):self.invoke([u+'a'])
    def test_edition(self):
        self.s['review']['task']['document_edition']='014.0'
        with self.assertRaises(ValueError):self.invoke()
    def test_js_text(self):
        self.assertEqual(exact_text('😀'*6,12,1800,'q'),'😀'*6)
        self.assertEqual(exact_text('😀'*900,12,1800,'q'),'😀'*900)
        for value in ('😀'*901,'\ufeffabcdefabcdef','abcdefabcdef\u2029','abcdefabcdef ','\ud800abcdefabcdef'):
            with self.assertRaises(ValueError):exact_text(value,12,1800,'q')
        self.s['review']['task']['installed_release']='14.1.8\ufeff'
        with self.assertRaises(ValueError):self.invoke()
    def test_stale_judgment(self):
        j=self.f.selected(self.s,self.si)
        j['selection']['items'][0]['anchor']='stale'
        with self.assertRaises(ValueError):self.invoke(judgment=j)

if __name__=='__main__':unittest.main()
