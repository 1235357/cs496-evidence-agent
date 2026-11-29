"""Caller-reviewed typed prerequisite comparisons, never a device verification.

Version strings are compared only when exact component counts match. Numeric
minimum rules are explicit reviewer interpretations bound to reviewed evidence.
"""
import re,hashlib
from run_agent import canonical
from precondition_policy import run as boolean_route

def version_tuple(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){1,4}',value):
        raise ValueError('bounded numeric dotted version required')
    return tuple(map(int,value.split('.')))

def compare(kind,expected,observed):
    if kind=='VERSION_AT_LEAST':
        minimum=version_tuple(expected)
        if observed is None:return None
        current=version_tuple(observed)
        return None if len(current)!=len(minimum) else current>=minimum
    if kind=='INTEGER_AT_LEAST':
        if type(expected) is not int or not 1<=expected<=1000000:raise ValueError('invalid integer threshold')
        if observed is None:return None
        if type(observed) is not int or not 1<=observed<=1000000:raise ValueError('invalid integer observation')
        return observed>=expected
    if kind=='EXACT_LABEL':
        if not isinstance(expected,str) or not expected.strip() or len(expected)>128:raise ValueError('invalid expected label')
        if observed is None:return None
        if not isinstance(observed,str) or not observed.strip() or len(observed)>128:raise ValueError('invalid observed label')
        return observed==expected
    raise ValueError('unsupported typed requirement')

def run(payload):
    fields={'product','version','operation','evidence','requirements','state'}
    if not isinstance(payload,dict) or set(payload)!=fields:raise ValueError('invalid typed payload')
    rules=payload['requirements'];state=payload['state']
    if not isinstance(rules,list) or len(rules)>32 or not isinstance(state,dict) or len(state)>32:raise ValueError('bounded rules/state required')
    converted=[];observations={};details=[]
    for r in rules:
        if not isinstance(r,dict) or set(r)!={'product','version','operation','state_key','kind','expected','url','excerpt_sha256','review'}:raise ValueError('invalid typed rule')
        k=r['state_key']
        if not isinstance(k,str) or not k.strip() or len(k)>128 or k in observations:raise ValueError('one reviewed typed requirement per key')
        found=state.get(k)
        val=compare(r['kind'],r['expected'],found)
        converted.append({key:r[key] for key in ('product','version','operation','state_key','url','excerpt_sha256','review')}|{'expected':True})
        observations[k]=val
        details.append({'state_key':k,'kind':r['kind'],'expected':r['expected'],'reported':found,'comparison':val,'url':r['url'],'excerpt_sha256':r['excerpt_sha256']})
    if set(state)-set(observations):raise ValueError('unrecognized observation')
    base=boolean_route({**payload,'requirements':converted,'state':observations})
    result={'schema':'typed-document-precondition/v1','input_sha256':hashlib.sha256(canonical(payload)).hexdigest(),'status':base['status'],'product':base['product'],'version':base['version'],'operation':base['operation'],'execution_approved':False,'typed_comparisons':details,'bindings':base['bindings'],'boolean_route':base,'provider_request_allowed_by_this_gate':base['status']=='REVIEW_CANDIDATE_PRECONDITIONS_MET','device_observation_verified':False,'semantic_rule_extraction_verified':False,'answer_approved':False,'publication_approved':False}
    result['trace_sha256']=hashlib.sha256(canonical(result)).hexdigest()
    return result
