import hashlib,unittest
from precondition_policy import run
class PreconditionTests(unittest.TestCase):
 def setUp(self):
  self.scope={'product':'example','version':'1.0','operation':'retrieve manager feature'}
  url='https://techdocs.zebra.com/example/1-0/api/manager'
  text='The instance is unavailable until the manager is initialized.'
  bind={'url':url,'excerpt_sha256':hashlib.sha256(text.encode()).hexdigest(),'review':'CALLER_REVIEW_ASSERTED'}
  self.p={**self.scope,'evidence':[{**self.scope,**bind,'excerpt':text}],'requirements':[{**self.scope,**bind,'state_key':'manager_open','expected':True}],'state':{'manager_open':False}}
 def test_unmet(self):self.assertEqual(run(self.p)['status'],'DOCUMENTED_PRECONDITION_NOT_MET')
 def test_unknown(self):
  self.p['state']={}
  self.assertEqual(run(self.p)['status'],'CLARIFY_PRECONDITION_STATE')
 def test_met_not_approved(self):
  self.p['state']['manager_open']=True
  r=run(self.p)
  self.assertEqual(r['status'],'REVIEW_CANDIDATE_PRECONDITIONS_MET')
  self.assertFalse(r['execution_approved']);self.assertFalse(r['answer_approved'])
 def test_conflict(self):
  r=dict(self.p['requirements'][0],expected=False); self.p['requirements'].append(r)
  self.assertEqual(run(self.p)['status'],'ESCALATE_RULE_CONFLICT')
 def test_wrong_scope(self):
  self.p['requirements'][0]['version']='2.0'
  with self.assertRaises(ValueError):run(self.p)
 def test_wrong_hash(self):
  self.p['evidence'][0]['excerpt']='changed'
  with self.assertRaises(ValueError):run(self.p)
 def test_unknown_rule(self):
  self.p['requirements']=[];self.p['state']={}
  self.assertEqual(run(self.p)['status'],'RETRIEVE_REVIEWED_RULE')
 def test_bad_observation(self):
  self.p['state']['manager_open']=1
  with self.assertRaises(ValueError):run(self.p)
 def test_unrecognized(self):
  self.p['state']['other']=False
  with self.assertRaises(ValueError):run(self.p)
 def test_wrong_operation(self):
  self.p['requirements'][0]['operation']='unrelated'
  with self.assertRaises(ValueError):run(self.p)

 def test_unhashable_rule_url(self):
  self.p['requirements'][0]['url']=[]
  with self.assertRaises(ValueError):run(self.p)
 def test_unhashable_rule_hash(self):
  self.p['requirements'][0]['excerpt_sha256']={}
  with self.assertRaises(ValueError):run(self.p)
