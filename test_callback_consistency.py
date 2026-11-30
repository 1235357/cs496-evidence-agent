import unittest
from callback_consistency import analyze
K='"com.symbol.datawedge.api.RESULT_EXAMPLE"'
def callback(body):
 return 'public void onReceive(Context context, Intent intent) { '+body+' }'
def bundle(expr):
 return callback('Bundle extras = '+expr+'; if (intent.hasExtra('+K+')) { String value = extras.getString('+K+'); }')
def direct():
 return callback('if (intent.hasExtra('+K+')) { String value = intent.getStringExtra('+K+'); }')
class CallbackCheck(unittest.TestCase):
 def status(self,code):return analyze(code)['status']
 def test_source_conflict(self):
  r=analyze(bundle('getIntent().getExtras()'));self.assertEqual(r['status'],'CANDIDATE_SOURCE_MISMATCH');self.assertFalse(r['publication_approved']);self.assertFalse(r['automatic_patch'])
 def test_same_source_bundle(self):self.assertEqual(self.status(bundle('intent.getExtras()')),'NO_MISMATCH_DETECTED')
 def test_direct(self):self.assertEqual(self.status(direct()),'NO_MISMATCH_DETECTED')
 def test_direct_with_readback_log(self):
  source=direct().replace('; }','; Log.d(TAG,"Result:"+value); }')
  self.assertEqual(self.status(source),'NO_MISMATCH_DETECTED')
  self.assertEqual(self.status(source.replace('+value','+another')),'REVIEW_REQUIRED')
 def test_activity_or_partial(self):
  for code in ('void onCreate() { Bundle extras = getIntent().getExtras(); }','Bundle extras = getIntent().getExtras();',direct()[:-1]):
   with self.subTest(code=code):self.assertEqual(self.status(code),'REVIEW_REQUIRED')
 def test_alias_or_extra_statements(self):
  for code in (bundle('another.getExtras()'),direct().replace('String value','doSomething(); String value'),direct()+direct()):
   with self.subTest(code=code):self.assertEqual(self.status(code),'REVIEW_REQUIRED')
 def test_mismatched_result_key(self):
  self.assertEqual(self.status(direct().replace('getStringExtra('+K,'getStringExtra("com.symbol.datawedge.api.RESULT_OTHER"')),'REVIEW_REQUIRED')
 def test_custom_getter_binding_not_resolved(self):
  r=analyze('class Ordinary { '+bundle('getIntent().getExtras()')+' Intent getIntent() { return callbackIntent; } }')
  self.assertEqual(r['status'],'CANDIDATE_SOURCE_MISMATCH')
  self.assertIn('verify the enclosing binding',r['reason'])
  self.assertFalse(r['automatic_patch'])
 def test_comment_not_code(self):
  self.assertEqual(self.status('// '+bundle('getIntent().getExtras()')),'REVIEW_REQUIRED')
  self.assertEqual(self.status(direct().replace('String value','/* getIntent() */ String value')),'NO_MISMATCH_DETECTED')
if __name__=='__main__':unittest.main()
