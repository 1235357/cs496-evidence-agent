import hashlib,json,tempfile,unittest
from pathlib import Path
from archive_discovery import git_blob
from retrieval_cli import load_manifest,candidates
from result_identifier_consistency import run,assess_native_draft
from case_workbench import json_bytes

def capture(token='RECEIVE_RESULT',code_token='SEND_RESULT',value='true',add='',extra='',prose=None):
    if prose is None:prose=f'Result codes are accessed using the RESULT_INFO intent mechanism, which returns error codes if the app includes the intent extras {token} and COMMAND_IDENTIFIER as shown in the prototype below.'
    code=f'Intent i = new Intent(); i.setAction(ACTION); i.putExtra("com.symbol.datawedge.api.CREATE_PROFILE","Profile1"); i.putExtra("{code_token}","{value}");\ni.putExtra("COMMAND_IDENTIFIER","123456789"); this.sendBroadcast(i);'
    return ('<main id="mainContent"><div><h2 id="overview">Overview</h2><p>'+prose+'</p>'+extra+'<h3 id="functionprototype">Function Prototype</h3><pre>'+code+add+'</pre></div></main>').encode()

class IdentifierReview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def evaluate(self,raw,edition='6.9',selected=('overview','functionprototype'),op='Intent Result Codes request-extra identifier',draft=None):
        url='https://techdocs.zebra.com/datawedge/'+edition.replace('.','-')+'/guide/api/resultinfo/'
        q='Intent Result Codes request-extra identifier SEND_RESULT RECEIVE_RESULT Overview Function Prototype'
        revision='fixture:'+hashlib.sha256(raw).hexdigest()
        case='dev-result-id'
        manifest={'session':{'case_id':case,'question':q,'prediction':None,'review':{'case_id':case,'question_sha256':hashlib.sha256(q.encode()).hexdigest(),'task':{'product':'datawedge','operation':op,'intent':'DOCUMENT_FACT','document_edition':edition,'installed_release':None,'target_release':None,'scope_review':'CALLER_ASSERTED','release_mapping':None}},'conflict':False},'search':{'revision':revision,'registry_path':'registry.json','captures':[{'url':url,'path':'capture.html'}],'limit':10,'operation_description':None}}
        (self.root/'capture.html').write_bytes(raw)
        (self.root/'registry.json').write_bytes(json_bytes({'archive_commit':revision,'rows':[{'url':url,'blob':git_blob(raw)}]}))
        (self.root/'manifest.json').write_bytes(json_bytes(manifest))
        s,i=load_manifest(self.root/'manifest.json');c=candidates(s,i)
        sel=[dict(x['selection_item'],review='CALLER_REVIEW_ASSERTED') for x in c['candidate_excerpts'] if x['selection_item']['anchor'] in selected]
        j={'selection':dict(c['selection_template'],items=sel),'preconditions':{'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}},'draft_review':None}
        return run(s,i,j) if draft is None else assess_native_draft(draft,s,i,j)
    def test_older(self):
        for version in ('6.8','6.9'):
            with self.subTest(version=version):
                r=self.evaluate(capture(),edition=version)
                self.assertEqual(r['status'],'CANDIDATE_REQUEST_IDENTIFIER_DISAGREEMENT')
                self.assertEqual(r['evidence']['prototype']['token'],'SEND_RESULT')
                self.assertFalse(r['automatic_patch']);self.assertFalse(r['device_verified'])
    def test_71_agrees(self):
        r=self.evaluate(capture(token='SEND_RESULT',value='LAST_RESULT'),edition='7.1')
        self.assertEqual(r['status'],'NO_IDENTIFIER_DISAGREEMENT_DETECTED')
    def test_same_token_different_value(self):
        self.assertEqual(self.evaluate(capture(token='SEND_RESULT',value='COMPLETE_RESULT'))['status'],'NO_IDENTIFIER_DISAGREEMENT_DETECTED')
    def test_missing(self):
        self.assertEqual(self.evaluate(capture(),selected=('overview',))['status'],'REVIEW_REQUIRED')
    def test_other_operation(self):
        self.assertEqual(self.evaluate(capture(),op='GET_ACTIVE_PROFILE') ['status'],'REVIEW_REQUIRED')
    def test_other_edition(self):
        self.assertEqual(self.evaluate(capture(),edition='15.0')['status'],'REVIEW_REQUIRED')
    def test_other_role(self):
        self.assertEqual(self.evaluate(capture(prose='The receiver reads RECEIVE_RESULT.'))['status'],'REVIEW_REQUIRED')
    def test_duplicate_prose(self):
        self.assertEqual(self.evaluate(capture(extra='<p>SEND_RESULT varies.</p>'))['status'],'REVIEW_REQUIRED')
    def test_duplicate_cue(self):
        self.assertEqual(self.evaluate(capture(add='\ni.putExtra("RECEIVE_RESULT","true");'))['status'],'REVIEW_REQUIRED')
    def test_comment_not_cue(self):
        raw=capture().replace(b'i.putExtra("SEND_RESULT","true");',b'//i.putExtra("SEND_RESULT","true");')
        self.assertEqual(self.evaluate(raw)['status'],'REVIEW_REQUIRED')
    def test_marker_other_receiver(self):
        self.assertEqual(self.evaluate(capture().replace(b'i.putExtra("COMMAND_IDENTIFIER"',b'j.putExtra("COMMAND_IDENTIFIER"'))['status'],'REVIEW_REQUIRED')
    def test_member_receiver(self):
        raw=capture().replace(b'i.putExtra("SEND_RESULT"',b'first.i.putExtra("SEND_RESULT"').replace(b'i.putExtra("COMMAND_IDENTIFIER"',b'second.i.putExtra("COMMAND_IDENTIFIER"')
        self.assertEqual(self.evaluate(raw)['status'],'REVIEW_REQUIRED')
    def test_reassigned_receiver(self):
        self.assertEqual(self.evaluate(capture().replace(b'i.putExtra("COMMAND_IDENTIFIER"',b'i = new Intent(); i.putExtra("COMMAND_IDENTIFIER"'))['status'],'REVIEW_REQUIRED')
    def test_hidden(self):
        self.assertEqual(self.evaluate(capture().replace(b'<pre>',b'<pre hidden>'))['status'],'REVIEW_REQUIRED')
    def test_native_drafts(self):
        correct={'action':'REVIEW_EDIT','replacement_token':'SEND_RESULT','evidence_ids':['O','P'],'explanation':'The prototype and prose disagree.'}
        r=self.evaluate(capture(),draft=json.dumps(correct))
        self.assertEqual(r['status'],'DRAFT_CONSISTENT_REVIEW_REQUIRED')
        self.assertFalse(r['answer_approved'])
        for bad in (json.dumps(correct).encode(), ' '*16385, chr(0xd800)):
            self.assertIn('INVALID_NATIVE_JSON_OR_SCHEMA',self.evaluate(capture(),draft=bad)['reasons'])
        for changes,key in (({'replacement_token':'RECEIVE_RESULT'},'REPLACEMENT_CONFLICT'),({'evidence_ids':['O']},'MISSING_SAME_EDITION_ROLE'),({'evidence_ids':['O','P','E']},'INVALID_NATIVE_FIELDS')):
            with self.subTest(changes=changes):
                r=self.evaluate(capture(),draft=json.dumps(correct|changes))
                self.assertIn(key,r['reasons'])
        r=self.evaluate(capture(),draft='```json\n'+json.dumps(correct)+'\n```')
        self.assertIn('INVALID_NATIVE_JSON_OR_SCHEMA',r['reasons'])
        r=self.evaluate(capture(token='SEND_RESULT',value='LAST_RESULT'),edition='7.1',draft=json.dumps(correct))
        self.assertIn('FALSE_EDIT',r['reasons'])
        r=self.evaluate(capture(token='SEND_RESULT',value='LAST_RESULT'),edition='7.1',draft=json.dumps(correct|{'action':'NO_EDIT','replacement_token':None}))
        self.assertEqual(r['status'],'DRAFT_CONSISTENT_REVIEW_REQUIRED')
if __name__=='__main__':unittest.main()
