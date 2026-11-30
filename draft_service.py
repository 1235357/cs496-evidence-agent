"""Transport-neutral, stateless adapter for a *preconfigured* draft provider.

No listener, authentication system, or external endpoint is implemented here.
Host integration must authenticate and authorize the caller and enforce quotas
before invoking the adapter. It accepts only the explicit source-bound input.
"""
from dataclasses import dataclass,field
import json
from api_agent import Provider,run,endpoint,check_token,digest,checked_strings
from structured_intake import run as bind
from response_contract import _unique

MAX_REQUEST_BYTES=160_000
MAX_RESULT_BYTES=512_000

@dataclass(frozen=True)
class DraftService:
    provider: Provider
    token: str|None = field(default=None,repr=False)

    def __post_init__(self):
        endpoint(self.provider)
        check_token(self.token)

    def handle(self, raw:bytes, *, caller_authorized:bool):
        if caller_authorized is not True:
            return 403,{'error':'AUTHORIZATION_REQUIRED'}
        if type(raw) is not bytes or not 1<=len(raw)<=MAX_REQUEST_BYTES:
            return 400,{'error':'INVALID_INPUT_SIZE'}
        try:
            body=json.loads(raw.decode('utf-8'),object_pairs_hook=_unique)
            if type(body) is not dict or set(body)!={'question','evidence','bindings'}:
                raise ValueError('invalid envelope')
            if type(body['question']) is not str or type(body['evidence']) is not str or type(body['bindings']) is not dict:
                raise ValueError('invalid field type')
            if len(body['question'].encode('utf-8'))>32768 or len(body['evidence'].encode('utf-8'))>128000 or not 1<=len(body['bindings'])<=8:
                raise ValueError('bounds')
            if checked_strings((body,self.provider.model,self.provider.base_url),self.token):
                raise ValueError('credential in request')
            bind({'question_sha256':digest(body['question']),'evidence_sha256':digest(body['evidence']),'draft':'PRECHECK_ONLY','finish_reason':'OTHER','answer_approved':False},**body)
        except (TypeError,KeyError,ValueError,UnicodeError,RecursionError):
            return 400,{'error':'INVALID_DRAFT_INPUT'}
        try:
            receipt=run(self.provider,**body,token=self.token)
            # Reduce the receipt to data required by the browser's existing inspector.
            # The source trace is a backend assertion, not a signature of this reduced receipt.
            keys=('schema','attempts','automatic_replay','question_sha256','evidence_sha256','provider_outcome','status','review','answer_approved','publication_approved','execution_approved','semantic_entailment_verified')
            receipt={**{key:receipt[key] for key in keys},'receipt_projection':'BROWSER_REDUCED_V1','origin_trace_sha256':receipt['trace_sha256']}
            if len(json.dumps(receipt,ensure_ascii=False).encode('utf-8'))>MAX_RESULT_BYTES:
                return 502,{'error':'RESULT_LIMIT_EXCEEDED','automatic_replay':False}
            return 200,receipt
        except (TypeError,KeyError,ValueError,UnicodeError,RecursionError,OSError):
            return 502,{'error':'UNKNOWN_PROCESSING_OUTCOME','automatic_replay':False}
