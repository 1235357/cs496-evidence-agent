import hashlib,json,tempfile,unittest
from pathlib import Path
from archive_discovery import git_blob
from retrieval_cli import load_manifest,candidates
from return_consistency import run,meaning,DirectNodes,analyze_nodes
from case_workbench import json_bytes

URL='https://techdocs.zebra.com/datawedge/15-0/guide/api/getscannerstatus/'
OLD='Returns a String of the name of the active DataWedge Profile'
NEW='Returns a string representing the current state of the selected default scanner.'
OV='Returns the status of the scanner currently selected by DataWedge as the default.'
KEY='EXTRA NAME: "com.symbol.datawedge.api.RESULT_SCANNER_STATUS"'
CODE='String scannerStatus = intent.getStringExtra("com.symbol.datawedge.api.RESULT_SCANNER_STATUS");'
HEADS=('get_scanner_status','returnvalues','receivequeryresults')

def capture(ov=OV,ret=OLD,key=KEY,code=CODE,additional='',after_return=''):
    return ('<main id="mainContent"><h2 id="get_scanner_status">GET_SCANNER_STATUS</h2><p>'+ov+'</p>'
        '<h3 id="returnvalues">Return Values</h3><p>'+ret+'</p><p>'+key+'</p><p>EXTRA TYPE [String]: [ ]</p>'+after_return+
        '<h2 id="receivequeryresults">Receive Query Results</h2><pre>'+code+'</pre>'+additional+'</main>').encode()

class ReturnLint(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def case(self,raw,anchors=HEADS,operation='GET_SCANNER_STATUS return description',url=URL):
        case_id='dev-test';q='GET_SCANNER_STATUS return value overview result description and receive query results'
        revision='synthetic:' + hashlib.sha256(raw).hexdigest()
        m={'session':{'case_id':case_id,'question':q,'prediction':None,'review':{'case_id':case_id,'question_sha256':hashlib.sha256(q.encode()).hexdigest(),'task':{'product':'datawedge','operation':operation,'intent':'DOCUMENT_FACT','document_edition':'15.0','installed_release':None,'target_release':None,'scope_review':'CALLER_ASSERTED','release_mapping':None}},'conflict':False},'search':{'revision':revision,'registry_path':'registry.json','captures':[{'url':url,'path':'capture.source.txt'}],'limit':10,'operation_description':None}}
        (self.root/'capture.source.txt').write_bytes(raw)
        (self.root/'registry.json').write_bytes(json_bytes({'archive_commit':revision,'rows':[{'url':url,'blob':git_blob(raw)}]}))
        (self.root/'manifest.json').write_bytes(json_bytes(m))
        s,i=load_manifest(self.root/'manifest.json');c=candidates(s,i)
        selections=[dict(x['selection_item'],review='CALLER_REVIEW_ASSERTED') for x in c['candidate_excerpts'] if x['selection_item']['anchor'] in anchors]
        j={'selection':dict(c['selection_template'],items=selections),'preconditions':{'mode':'DOCUMENT_FACT_NOT_APPLICABLE','review':'CALLER_ASSERTED','requirements':[],'state':{}},'draft_review':None}
        return s,i,j
    def eval(self,raw,**kwargs):
        s,i,j=self.case(raw,**kwargs);return run(s,i,j)
    def test_true_candidate(self):
        x=self.eval(capture())
        self.assertEqual(x['status'],'CANDIDATE_INTERNAL_RETURN_DESCRIPTION_CONTRADICTION')
        self.assertEqual(x['classes']['overview'],'SCANNER_STATUS')
        self.assertEqual(x['classes']['return_description'],'ACTIVE_PROFILE_NAME')
        self.assertFalse(x['automatic_patch']);self.assertFalse(x['runtime_verified'])
    def test_consistent(self):
        self.assertEqual(self.eval(capture(ret=NEW))['status'],'NO_CONTRADICTION_DETECTED')
    def test_other_qualifier_or_negation(self):
        for text in ('Does not return the active DataWedge Profile',OLD+' or scanner status',OLD+' when enabled',OLD+' may change'):
            with self.subTest(text=text):self.assertEqual(self.eval(capture(ret=text))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_missing_role(self):
        self.assertEqual(self.eval(capture(),anchors=('get_scanner_status','returnvalues'))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_comment_only(self):
        self.assertEqual(self.eval(capture(code='//'+CODE))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_unterminated_comment(self):
        self.assertEqual(self.eval(capture(code='/*'+CODE))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_only_mention(self):
        self.assertEqual(self.eval(capture(code='if (intent.hasExtra("com.symbol.datawedge.api.RESULT_SCANNER_STATUS")) {}'))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_other_key_read(self):
        self.assertEqual(self.eval(capture(code=CODE+' String another = intent.getStringExtra("com.symbol.datawedge.api.RESULT_OTHER");'))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_duplicate_key(self):
        self.assertEqual(self.eval(capture(after_return='<p>'+KEY+'</p>'))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_additional_return_assertion(self):
        self.assertEqual(self.eval(capture(after_return='<p>The value also represents another object.</p>'))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_wrong_operation(self):
        self.assertEqual(self.eval(capture(),operation='GET_ACTIVE_PROFILE result') ['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_hidden_remainder(self):
        self.assertEqual(self.eval(capture(ret=OLD+'<span hidden> but with caveat </span>'))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_marked_ancestor(self):
        raw=capture().replace(b'<main id="mainContent">',b'<main id="mainContent"><ins>').replace(b'</main>',b'</ins></main>')
        self.assertEqual(self.eval(raw)['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_quoted_assignment_not_a_cue(self):
        fake='String text = "'+CODE.replace('"',chr(92)+'"')+'";'
        self.assertEqual(self.eval(capture(code=fake))['status'],'INSUFFICIENT_OR_AMBIGUOUS')
    def test_stale_judgment(self):
        s,i,j=self.case(capture());j['selection']['trace_sha256']='0'*64
        with self.assertRaises(ValueError):run(s,i,j)
    def test_ambiguous_extra_heading(self):
        # Low-level parser still detects duplicate ids, even when one is hidden.
        raw=capture(additional='<h2 hidden id="returnvalues">Return Values</h2>').decode()
        p=DirectNodes(raw,HEADS);p.feed(raw);p.close()
        self.assertEqual(p.counts['returnvalues'],2)
if __name__=='__main__':unittest.main()
