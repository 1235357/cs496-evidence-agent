import hashlib,json,unittest
from catalog_discovery import discover,path_identity

def rec(path,title='Scanner Status',status='CAPTURED_UNCLASSIFIED',file='1'*24,final=None):
    url='https://techdocs.zebra.com'+path
    if status!='CAPTURED_UNCLASSIFIED':return {'url':url,'status':status,'error':'not available'}
    return {'url':url,'finalUrl':final or url,'file':'raw/'+file+'.html','title':title,'status':status,'chars':100,'resources':[]}

def query(rows,**kw):
    raw=('\n'.join(json.dumps(r) for r in rows)+'\n').encode()
    return discover(raw,hashlib.sha256(raw).hexdigest(),'Scanner Status',**kw)

class Catalog(unittest.TestCase):
    def test_scope_and_alias(self):
        r=query([rec('/datawedge/11-4/status'),rec('/datawedge/latest/status',file='2'*24),rec('/datawedge/15-0/status',file='3'*24),rec('/other/11-4/status',file='4'*24)],product='datawedge',version='11.4',target_url='https://techdocs.zebra.com/datawedge/11-4/unknown')
        self.assertEqual([len(x) for x in r['candidates'].values()],[1,1,1])
        self.assertEqual(r['scope_filtered_count'],1)
        self.assertEqual(r['input_row_count'],r['scope_candidate_count']+r['scope_filtered_count']+sum(r['excluded_counts'].values()))
        self.assertEqual(r['target_lookup']['status'],'NO_EXACT_URL_INDEX_MATCH')
        self.assertTrue(all(not e['source_eligible'] for lane in r['candidates'].values() for e in lane));self.assertFalse(r['source_body_read'])
    def test_unknown_version_is_not_assumed(self):
        r=query([rec('/datawedge/11-4/status')],product='datawedge')
        self.assertEqual(r['exact_version_status'],'VERSION_NOT_ASSERTED')
        self.assertEqual(len(r['candidates']['EXACT_VERSION_DISCOVERY']),0)
    def test_latest_not_exact(self):
        r=query([rec('/datawedge/latest/status')],product='datawedge',version='15.0')
        self.assertEqual(r['exact_version_status'],'NO_LEXICAL_EXACT_EDITION_CANDIDATE')
    def test_redirection_quarantined(self):
        r=query([rec('/datawedge/11-4/status',final='https://techdocs.zebra.com/datawedge/latest/status')],product='datawedge',version='11.4')
        self.assertEqual(r['excluded_counts'],{'REDIRECT_OR_DIFFERENT_PATH':1})
    def test_trailing_slash_canonical(self):
        r=query([rec('/datawedge/11-4/status/',final='https://techdocs.zebra.com/datawedge/11-4/status')],product='datawedge',version='11.4',target_url='https://techdocs.zebra.com/datawedge/11-4/status')
        self.assertEqual(len(r['candidates']['EXACT_VERSION_DISCOVERY']),1)
        self.assertEqual(r['target_lookup']['index_matches'][0]['line_id'],1)
    def test_policy_refusal_precedence(self):
        r=query([rec('/datawedge/11-4/status'),rec('/datawedge/11-4/status/',status='POLICY_REFUSAL_STOP')],product='datawedge',version='11.4',target_url='https://techdocs.zebra.com/datawedge/11-4/status')
        self.assertEqual(r['target_lookup']['status'],'TARGET_POLICY_REFUSAL_STOP')
        self.assertTrue(all(x['exclusion_reason'] for x in r['target_lookup']['index_matches']))
        self.assertEqual(r['excluded_counts'],{'POLICY_REFUSAL_STOP':1,'QUARANTINED_PATH':1})
        self.assertFalse(r['candidates']['EXACT_VERSION_DISCOVERY'])
    def test_failure_conflict_and_duplicate(self):
        r=query([rec('/datawedge/11-4/status'),rec('/datawedge/11-4/status/',status='NAVIGATION_OR_CAPTURE_FAILED')],product='datawedge',version='11.4')
        self.assertIn('AMBIGUOUS_IDENTITY',r['excluded_counts'])
        with self.assertRaises(ValueError):query([rec('/datawedge/11-4/status'),rec('/datawedge/11-4/status')])
    def test_file_collision(self):
        r=query([rec('/datawedge/11-4/status'),rec('/datawedge/11-4/status2')])
        self.assertEqual(r['excluded_counts'],{'AMBIGUOUS_IDENTITY':2})
    def test_invalid_url(self):
        for u in ('http://techdocs.zebra.com/a','https://user@techdocs.zebra.com/a','https://techdocs.zebra.com:443/a','https://techdocs.zebra.com/a?','https://techdocs.zebra.com/a#','https://techdocs.zebra.com/a/%2e','https://techdocs.zebra.com/a/../b','https://techdocs.zebra.com//a','https://techdocs.zebra.com.evil.test/a'):
            self.assertIsNone(path_identity(u))
    def test_bad_schema(self):
        for k,v in [('status','UNKNOWN'),('file','../../private.txt'),('chars',True),('extra','bad')]:
            r=rec('/datawedge/11-4/status');r[k]=v
            with self.assertRaises(ValueError):query([r])
    def test_digest_and_duplicates(self):
        with self.assertRaises(ValueError):discover(b'{}','0'*64,'x')
        raw=b'{"url":"x","url":"y","status":"POLICY_REFUSAL_STOP"}'
        with self.assertRaises(ValueError):discover(raw,hashlib.sha256(raw).hexdigest(),'x')
    def test_deterministic_limit(self):
        rows=[rec('/datawedge/11-4/status',file='1'*24),rec('/datawedge/11-4/status2',file='2'*24)]
        a=query(rows,product='datawedge',version='11.4',limit=1)
        self.assertEqual(a,query(rows,product='datawedge',version='11.4',limit=1))
        self.assertEqual(a['lane_totals_before_limit']['EXACT_VERSION_DISCOVERY'],2)
        self.assertEqual(len(a['candidates']['EXACT_VERSION_DISCOVERY']),1)
        with self.assertRaises(ValueError):query(rows,version='11.4')

if __name__=='__main__':unittest.main()
