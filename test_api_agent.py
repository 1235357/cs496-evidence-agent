import json, unittest
from unittest.mock import patch, MagicMock
from api_agent import Provider, endpoint, run, request_once, MAX_RESPONSE

P=Provider('http://127.0.0.1:8080/v1','local-model')
Q='What does the example document?'
E='[S1] This official example documents a request and a result.'
B={'S1':'https://techdocs.zebra.com/datawedge/15-0/guide/api/getscannerstatus/'}
D=json.dumps(dict(answer='Version 15.0 documents request and result examples.',unknown='Installed version is unknown.',sources=['S1'],action='CLARIFY'))
def response(model='local-model',draft=D,finish='stop',extra=None):
    m=dict(role='assistant',content=draft)
    if extra:m.update(extra)
    return json.dumps(dict(model=model,choices=[dict(message=m,finish_reason=finish)])).encode()
class API(unittest.TestCase):
    def fake(self,raw=None,status=200):
        c=MagicMock(); r=c.getresponse.return_value; r.status=status
        r.read.return_value=response() if raw is None else raw
        return c
    def test_model_candidate_bound(self):
        c=self.fake()
        with patch('api_agent.http.client.HTTPConnection',return_value=c):
            x=run(P,Q,E,B)
        self.assertEqual(x['status'],'URL_BOUND_REVIEW_REQUIRED')
        self.assertFalse(x['answer_approved']);self.assertFalse(x['publication_approved'])
        self.assertEqual(x['review']['binding_map'],B)
        c.request.assert_called_once();self.assertEqual(c.request.call_args.args[:2],('POST','/v1/chat/completions'))
        payload=json.loads(c.request.call_args.kwargs['body'])
        self.assertEqual(json.loads(payload['messages'][1]['content']),dict(question=Q,evidence=E))
        self.assertNotIn('tools',payload);c.close.assert_called_once()
    def test_explicit_qwen_thinking_option(self):
        c=self.fake(); configured=Provider(P.base_url,P.model,disable_thinking=True)
        with patch("api_agent.http.client.HTTPConnection",return_value=c):
            x=run(configured,Q,E,B)
        self.assertEqual(json.loads(c.request.call_args.kwargs["body"])["chat_template_kwargs"],{"enable_thinking":False})
        self.assertFalse(x["answer_approved"])
    def test_preflight_no_network(self):
        with patch('api_agent.http.client.HTTPConnection') as c:
            with self.assertRaises(ValueError):run(P,Q,E,{'S2':B['S1']})
            c.assert_not_called()
    def test_config(self):
        for u in ('http://example.com/v1','https://user:pass@example.com/v1','http://127.0.0.1/v1?x=1','https://example.com/v1%2f','https://example.com/other'):
            with self.assertRaises(ValueError):endpoint(Provider(u,'model'))
        endpoint(Provider('http://approved.example/v1','model',True))
        with self.assertRaises(ValueError):request_once(Provider('http://approved.example/v1','model',True),{},'secret')
    def test_http_failure_no_redirect(self):
        c=self.fake(status=302)
        with patch('api_agent.http.client.HTTPConnection',return_value=c):x=run(P,Q,E,B)
        self.assertEqual(x['provider_outcome'],'HTTP_REJECTED');self.assertFalse(x['automatic_replay']);c.request.assert_called_once()
    def test_truncation_and_malformed_draft(self):
        for raw,expected in [(response(finish='length'),'GENERATION_INCOMPLETE'),(response(draft='not json'),'INVALID_RESPONSE_CONTRACT')]:
            with patch('api_agent.http.client.HTTPConnection',return_value=self.fake(raw)):
                self.assertEqual(run(P,Q,E,B)['status'],expected)
    def test_wrong_model_toolcall_and_bad_json(self):
        for raw,expected in [(response('wrong'),'MODEL_IDENTITY_MISMATCH'),(response(extra={'tool_calls':[{}]}),'INVALID_PROVIDER_RESPONSE'),(b'{"model":"x","model":"y"}','INVALID_PROVIDER_JSON'),(b'x'*(MAX_RESPONSE+1),'RESPONSE_TOO_LARGE')]:
            with patch('api_agent.http.client.HTTPConnection',return_value=self.fake(raw)):
                self.assertEqual(run(P,Q,E,B)['provider_outcome'],expected)
    def test_secret_echo_and_payload(self):
        secret='bounded-test-credential'
        provider=Provider('https://approved.example/v1','local-model')
        c=self.fake(response(draft=D+secret))
        with patch('api_agent.http.client.HTTPSConnection',return_value=c):
            x=run(provider,Q,E,B,secret)
        self.assertEqual(x['provider_outcome'],'SECRET_ECHO_REJECTED')
        self.assertNotIn(secret,json.dumps(x))
        with patch('api_agent.http.client.HTTPSConnection') as c:
            with self.assertRaises(ValueError):run(provider,Q+secret,E,B,secret)
            c.assert_not_called()
    def test_invalid_unicode_provider(self):
        c=self.fake(response(draft='\ud800'))
        with patch('api_agent.http.client.HTTPConnection',return_value=c):
            x=run(P,Q,E,B)
        self.assertEqual(x['provider_outcome'],'INVALID_PROVIDER_RESPONSE')
        self.assertFalse(x['answer_approved'])
    def test_secret_escaped_inner_and_binding(self):
        provider=Provider('https://approved.example/v1','local-model')
        secret='test"token'
        inner=json.dumps(dict(answer='test"token',unknown='unknown',sources=['S1'],action='CLARIFY'))
        with patch('api_agent.http.client.HTTPSConnection',return_value=self.fake(response(draft=inner))):
            x=run(provider,Q,E,B,secret)
        self.assertEqual(x['provider_outcome'],'SECRET_ECHO_REJECTED')
        self.assertNotIn(secret,str(x))
        with patch('api_agent.http.client.HTTPSConnection') as c:
            with self.assertRaises(ValueError):run(provider,Q,E,{'S1':B['S1']+'#secret-test'},'secret-test')
            c.assert_not_called()
    def test_inner_invalid_unicode(self):
        inner=json.dumps(dict(answer='\ud800',unknown='unknown',sources=['S1'],action='CLARIFY'))
        with patch('api_agent.http.client.HTTPConnection',return_value=self.fake(response(draft=inner))):
            x=run(P,Q,E,B)
        self.assertEqual(x['provider_outcome'],'INVALID_PROVIDER_RESPONSE')
    def test_structural_diagnostics_are_bounded(self):
        for raw,expected in [(response(draft=None),'NULL_CONTENT'),(response(draft=''),'EMPTY_CONTENT'),(response(draft={'unexpected':'marker'}),'CONTENT_TYPE'),(response(finish='sensitive-unknown'),'FINISH_REASON_UNRECOGNIZED'),(response(extra={'tool_calls':[{'private':'marker'}]}),'TOOL_CALL_NOT_ALLOWED')]:
            with patch('api_agent.http.client.HTTPConnection',return_value=self.fake(raw)):
                x=run(P,Q,E,B)
            self.assertEqual(x['provider_response'],{'outcome':'INVALID_PROVIDER_RESPONSE','diagnostic':expected})
            self.assertFalse(x['answer_approved'])
            self.assertNotIn('marker',json.dumps(x));self.assertNotIn('sensitive-unknown',json.dumps(x))
    def test_unknown_no_replay(self):
        c=self.fake();c.getresponse.side_effect=TimeoutError()
        with patch('api_agent.http.client.HTTPConnection',return_value=c):
            x=run(P,Q,E,B)
        self.assertEqual(x['provider_outcome'],'UNKNOWN_TRANSPORT_OUTCOME');self.assertFalse(x['automatic_replay']);self.assertEqual(x['attempts'],1);c.request.assert_called_once()
if __name__=='__main__':unittest.main()
