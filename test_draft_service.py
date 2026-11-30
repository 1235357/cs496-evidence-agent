import json,unittest
from unittest.mock import patch
from draft_service import DraftService,MAX_REQUEST_BYTES
import test_api_agent as fixtures
from test_api_agent import P,Q,E,B

def payload(**extra):return json.dumps(dict(question=Q,evidence=E,bindings=B,**extra)).encode()
class DraftServiceTest(unittest.TestCase):
 def setUp(self):self.service=DraftService(P)
 def test_authorization_and_exact_envelope(self):
  with patch('draft_service.run') as model:
   for raw,auth,expected in [(payload(),False,403),(payload(provider='arbitrary'),True,400),(b'{"question":"a","question":"b"}',True,400),(b'x'*(MAX_REQUEST_BYTES+1),True,400)]:
    self.assertEqual(self.service.handle(raw,caller_authorized=auth)[0],expected)
   model.assert_not_called()
 def test_existing_api_receipt_returned(self):
  c=fixtures.API().fake()
  with patch('api_agent.http.client.HTTPConnection',return_value=c):
   status,receipt=self.service.handle(payload(),caller_authorized=True)
  self.assertEqual(status,200);self.assertEqual(receipt['schema'],'api-agent-draft/v1')
  self.assertEqual(receipt['status'],'URL_BOUND_REVIEW_REQUIRED');self.assertNotIn('provider_response',receipt);self.assertNotIn('provider_config_sha256',receipt);self.assertEqual(receipt['receipt_projection'],'BROWSER_REDUCED_V1');self.assertFalse(receipt['answer_approved']);c.request.assert_called_once()
 def test_no_automatic_retry_on_transport_unknown(self):
  c=fixtures.API().fake();c.request.side_effect=OSError('private transport diagnostic')
  with patch('api_agent.http.client.HTTPConnection',return_value=c):
   status,r=self.service.handle(payload(),caller_authorized=True)
  self.assertEqual(status,200);self.assertEqual(r['provider_outcome'],'UNKNOWN_TRANSPORT_OUTCOME');self.assertFalse(r['automatic_replay']);self.assertNotIn('private transport diagnostic',str(r));c.request.assert_called_once()
 def test_scope_gate_stops_malformed_binding_before_request(self):
  invalid=json.dumps({'question':Q,'evidence':E,'bindings':{'S2':B['S1']}}).encode()
  with patch('api_agent.http.client.HTTPConnection') as model:
   self.assertEqual(self.service.handle(invalid,caller_authorized=True),(400,{'error':'INVALID_DRAFT_INPUT'}))
   model.assert_not_called()
 def test_after_precheck_failure_is_unknown_not_input_error(self):
  with patch('draft_service.run',side_effect=ValueError('private error')) as model:
   self.assertEqual(self.service.handle(payload(),caller_authorized=True),(502,{'error':'UNKNOWN_PROCESSING_OUTCOME','automatic_replay':False}))
   model.assert_called_once()
 def test_refusals_never_produce_reviewable_draft(self):
  missing_content=json.dumps({'model':P.model,'choices':[{'message':{'role':'assistant','refusal':'provider declined'},'finish_reason':'stop'}]}).encode()
  for raw in (fixtures.response(finish='content_filter'),fixtures.response(extra={'refusal':'provider declined'}),missing_content):
   c=fixtures.API().fake(raw)
   with self.subTest(raw=raw),patch('api_agent.http.client.HTTPConnection',return_value=c):
    status,result=self.service.handle(payload(),caller_authorized=True)
    self.assertEqual(status,200);self.assertEqual(result['provider_outcome'],'PROVIDER_REFUSAL_OR_FILTER')
    self.assertEqual(result['status'],'ESCALATE_PROVIDER_FAILURE');self.assertIsNone(result['review']);self.assertFalse(result['answer_approved']);c.request.assert_called_once()
 def test_service_repr_omits_credential(self):
  self.assertNotIn('synthetic-token',repr(DraftService(P,'synthetic-token')))
if __name__=='__main__':unittest.main()
