import json
import unittest
from copy import deepcopy
from unittest.mock import patch
from combined_review import prepare
from planner_input import build
import test_scope_handoff as fixtures

class CombinedReview(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Handoff();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.s,self.si=self.f.inputs('RUNTIME','14.1.8')
        self.j=self.f.selected(self.s,self.si)
    def test_combined_uses_reviewed_exact_scope(self):
        def fake_replay(inp, _):
            return {'state':'clarification_required','source_urls':inp['source_urls']}
        with patch('combined_review.replay',side_effect=fake_replay) as invoke:
            files,h,out=prepare(self.s,self.si,self.j,None,None)
            self.assertEqual(set(files),{'handoff.json','handoff.html','alignment.json','planner-input.json','planner-output.json'})
            p=json.loads(files['planner-input.json']);a=json.loads(files['alignment.json'])
            self.assertEqual(p['source_urls'],list(dict.fromkeys(x['binding']['url'] for x in h['selected_passages'])))
            self.assertEqual(a['source_urls_from_reviewed_passages'],p['source_urls'])
            self.assertEqual(a['selected_section_bindings'],[x['binding'] for x in h['selected_passages']])
            self.assertFalse(a['answer_approved']);self.assertFalse(a['source_applicability_reviewed'])
            invoke.assert_called_once()
    def test_no_judgment(self):
        with self.assertRaises(ValueError):prepare(self.s,self.si,None,None,None)
    def test_stale_judgment(self):
        j=deepcopy(self.j);j['selection']['trace_sha256']='0'*64
        with patch('combined_review.replay') as invoke:
            with self.assertRaises(ValueError):prepare(self.s,self.si,j,None,None)
            invoke.assert_not_called()
    def test_scope_mismatch(self):
        with patch('combined_review.build_review',return_value={'scope_mismatch':True}),patch('combined_review.replay') as invoke:
            with self.assertRaisesRegex(ValueError,'conflicts'):prepare(self.s,self.si,self.j,None,None)
            invoke.assert_not_called()
    def test_no_silent_omissions(self):
        for n in (0,3):
            h={'scope_mismatch':False,'selected_passages':[{'binding':{'url':str(i)}} for i in range(n)]}
            with patch('combined_review.build_review',return_value=h),patch('combined_review.replay') as invoke:
                with self.assertRaisesRegex(ValueError,'one or two'):prepare(self.s,self.si,self.j,None,None)
                invoke.assert_not_called()
    def test_unsupported_scope(self):
        self.s,self.si=self.f.inputs('DOCUMENT_FACT')
        self.j=self.f.selected(self.s,self.si)
        with patch('combined_review.replay') as invoke:
            with self.assertRaises(ValueError):prepare(self.s,self.si,self.j,None,None)
            invoke.assert_not_called()

if __name__=='__main__':unittest.main()
