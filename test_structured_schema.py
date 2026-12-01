import json,unittest
from unittest.mock import patch,MagicMock
from api_agent import Provider,run,endpoint
from test_api_agent import P,Q,E,B,D,response

class Structured(unittest.TestCase):
 def fake(self,raw=None,status=200):
  c=MagicMock();r=c.getresponse.return_value;r.status=status;r.read.return_value=response() if raw is None else raw;return c
 def test_default_no_schema(self):
  c=self.fake()
  with patch('api_agent.http.client.HTTPConnection',return_value=c):x=run(P,Q,E,B)
  self.assertNotIn('response_format',json.loads(c.request.call_args.kwargs['body']))
  self.assertFalse(x['answer_approved'])
 def test_opt_in_schema_and_hash(self):
  c=self.fake();p=Provider(P.base_url,P.model,structured_json_schema=True)
  with patch('api_agent.http.client.HTTPConnection',return_value=c):x=run(p,Q,E,B)
  body=json.loads(c.request.call_args.kwargs['body']);schema=body['response_format']['json_schema']['schema']
  self.assertEqual(schema['properties']['unknown']['minLength'],1)
  self.assertEqual(schema['properties']['sources']['items']['enum'],['S1'])
  self.assertNotIn('uniqueItems',schema['properties']['sources'])
  self.assertFalse(schema['additionalProperties']);self.assertEqual(x['status'],'URL_BOUND_REVIEW_REQUIRED')
  self.assertFalse(x['answer_approved'])
  baseline=self.fake()
  with patch('api_agent.http.client.HTTPConnection',return_value=baseline):base=run(P,Q,E,B)
  self.assertNotEqual(x['provider_config_sha256'],base['provider_config_sha256']);self.assertNotEqual(x['request_sha256'],base['request_sha256'])
  base_body=json.loads(baseline.request.call_args.kwargs['body']);self.assertEqual({k:v for k,v in body.items() if k!='response_format'},base_body)
 def test_provider_ignores_schema_local_gate_still_rejects(self):
  p=Provider(P.base_url,P.model,structured_json_schema=True)
  d=json.loads(D);d['unknown']='';c=self.fake(response(draft=json.dumps(d)))
  with patch('api_agent.http.client.HTTPConnection',return_value=c):x=run(p,Q,E,B)
  self.assertEqual(x['status'],'INVALID_RESPONSE_CONTRACT');self.assertFalse(x['answer_approved']);c.request.assert_called_once()
 def test_duplicate_source_labels_rejected_locally_without_provider_uniqueness(self):
  p=Provider(P.base_url,P.model,structured_json_schema=True)
  d=json.loads(D);d['sources']=['S1','S1'];c=self.fake(response(draft=json.dumps(d)))
  with patch('api_agent.http.client.HTTPConnection',return_value=c):x=run(p,Q,E,B)
  self.assertEqual(x['status'],'INVALID_RESPONSE_CONTRACT');self.assertFalse(x['answer_approved']);c.request.assert_called_once()
 def test_schema_unsupported_no_fallback_or_replay(self):
  c=self.fake(status=400);p=Provider(P.base_url,P.model,structured_json_schema=True)
  with patch('api_agent.http.client.HTTPConnection',return_value=c):x=run(p,Q,E,B)
  self.assertEqual(x['provider_outcome'],'HTTP_REJECTED');self.assertFalse(x['automatic_replay']);c.request.assert_called_once()
 def test_invalid_option_rejected(self):
  with self.assertRaises(ValueError):endpoint(Provider(P.base_url,P.model,structured_json_schema='yes'))
if __name__=='__main__':unittest.main()
