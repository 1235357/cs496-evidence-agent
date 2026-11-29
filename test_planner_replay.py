import hashlib
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from planner_replay import replay, verify_output
from case_workbench import write_bundle

INPUT={'case_id':'fixture-case','question':'How can I use a versioned feature?', 'product':'datawedge','version':'15.0',
       'version_context':{'kind':'runtime','reported_installed_version':'15.0.9','target_configuration_state':'not_applicable','target_configuration':None,'installed_version_relevant':True},
       'source_urls':['https://techdocs.zebra.com/datawedge/15-0/guide/api/overview/'],
       'source_applicability_reviewed':False,'action':'plan'}
OUT={k:v for k,v in INPUT.items() if k!='source_applicability_reviewed'} | {
     'schema':'zebra-answer-plan/v1','state':'clarification_required','source_selection':'user_selected',
     'source_applicability':'unreviewed','installed_version_verified':False,'global_pattern_validated':False,
     'clarification':['Confirm that the selected TechDocs articles apply to the reported setup or intended task.']}

class PlannerReplayTests(unittest.TestCase):
    def test_expected_output(self):
        verify_output(INPUT, OUT)
    def test_identity_mismatch(self):
        for key,new in [('case_id','different'),('version','15.1'),('source_urls',[]),('action','answer'),('version_context',{})]:
            out=deepcopy(OUT);out[key]=new
            with self.subTest(key=key),self.assertRaises(ValueError): verify_output(INPUT,out)
    def test_review_state(self):
        for key,new in [('state','ready_for_source_retrieval'),('source_applicability','operator_confirmed'),('source_selection','limited_topic_router'),('installed_version_verified',True),('global_pattern_validated',True),('clarification',[])]:
            out=deepcopy(OUT);out[key]=new
            with self.subTest(key=key),self.assertRaises(ValueError): verify_output(INPUT,out)
    def test_unknown_runtime_requires_version_question(self):
        inp=deepcopy(INPUT);out=deepcopy(OUT)
        inp['version_context']['reported_installed_version']=None
        out['version_context']=deepcopy(inp['version_context'])
        with self.assertRaises(ValueError):verify_output(inp,out)
        out['clarification'].insert(0,'What exact software version or build is installed?')
        verify_output(inp,out)
    def test_planning_requires_target_question(self):
        inp=deepcopy(INPUT);out=deepcopy(OUT)
        inp['version_context']={'kind':'planning','reported_installed_version':None,'target_configuration_state':'undecided','target_configuration':None,'installed_version_relevant':False}
        out['version_context']=deepcopy(inp['version_context'])
        with self.assertRaises(ValueError):verify_output(inp,out)
        out['clarification'].insert(0,'Which target devices, Android versions, and software configurations are you considering?')
        verify_output(inp,out)
    def test_source_digest_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for filename in ('guidance-planner.js','answer-strategies.js'):
                (root/filename).write_text('// fixture')
            with patch('planner_replay.subprocess.run') as invoke:
                with self.assertRaisesRegex(ValueError,'digest mismatch'): replay(INPUT,root)
                invoke.assert_not_called()
    def test_bundle_is_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/'result'
            r=write_bundle(directory,{'planner-input.json':b'{}'},stage='offline-planner-replay',status='clarification_required',input_identity={})
            self.assertFalse(r['answer_approved'])
            self.assertEqual(r['files']['planner-input.json']['sha256'],hashlib.sha256(b'{}').hexdigest())
            self.assertEqual(json.loads((directory/'COMPLETE.json').read_text()),r)
            with self.assertRaises(FileExistsError):write_bundle(directory,{'other.json':b'{}'},stage='offline-planner-replay',status='clarification_required',input_identity={})

if __name__=='__main__':unittest.main()
