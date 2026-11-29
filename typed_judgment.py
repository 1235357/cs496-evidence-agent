"""Compose private caller-reviewed typed rules without copying evidence identities."""
import argparse
from pathlib import Path
from case_workbench import json_bytes
from retrieval_cli import load_manifest, read_json
from review_selection import compose as select
from reviewer_handoff import build

def compose(session, search_input, *, trace, scope_trace, selectors, rule_spec,
            assert_relevance=False, assert_prerequisites=False):
    if assert_prerequisites is not True:
        raise ValueError("explicit prerequisite review assertion required")
    if not isinstance(rule_spec,dict) or set(rule_spec)!={'rules','state'}:
        raise ValueError("expected rules and state only")
    rules=rule_spec['rules']
    supplied=rule_spec['state']
    if not isinstance(rules,list) or not 1<=len(rules)<=32 or not isinstance(supplied,dict) or len(supplied)>32:
        raise ValueError("one to thirty-two rules and bounded state required")
    judgment=select(session,search_input,trace=trace,scope_trace=scope_trace,
                    selectors=selectors,assert_relevance=assert_relevance)
    selected=dict(zip(selectors,judgment['selection']['items'],strict=True))
    task=session['review']['task']
    requirements=[]
    state=dict(supplied)
    for entry in rules:
        if not isinstance(entry,dict) or set(entry)!={'source','state_key','kind','expected'}:
            raise ValueError("exact compact rule fields required")
        source=entry['source']
        if not isinstance(source,str) or source not in selected:
            raise ValueError("rule must select an explicitly reviewed ranking entry")
        item=selected[source]
        key=entry['state_key']
        if not isinstance(key,str) or not key.strip():
            raise ValueError("nonempty state key required")
        if key in ('installed_release','target_release'):
            if key in supplied and supplied[key]!=task.get(key):
                raise ValueError("reported release disagrees with reviewed scope")
            state[key]=task.get(key)
        requirements.append({'product':task['product'],'version':task['document_edition'],
          'operation':task['operation'],'url':item['url'],'excerpt_sha256':item['text_sha256'],
          'review':'CALLER_REVIEW_ASSERTED','state_key':key,'kind':entry['kind'],'expected':entry['expected']})
    judgment['preconditions']={'mode':'CHECK_TYPED_RULES','review':'CALLER_ASSERTED',
                               'requirements':requirements,'state':state}
    # Existing authority validates all keys, limits, value types, uniqueness,
    # capture identity, applicability, and reported scope before any output.
    handoff=build(session,search_input,judgment=judgment)
    return judgment,handoff

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--trace',required=True)
    parser.add_argument('--scope-trace',required=True)
    parser.add_argument('--select',action='append',required=True)
    parser.add_argument('--rules',type=Path,required=True)
    parser.add_argument('--assert-relevance',action='store_true')
    parser.add_argument('--assert-prerequisites',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    try:
        session,search_input=load_manifest(args.manifest)
        judgment,_=compose(session,search_input,trace=args.trace,scope_trace=args.scope_trace,
            selectors=args.select,rule_spec=read_json(args.rules),
            assert_relevance=args.assert_relevance,assert_prerequisites=args.assert_prerequisites)
        payload=json_bytes(judgment)
        if len(payload)>512000:raise ValueError("judgment exceeds output limit")
        with args.output.open('xb') as output:output.write(payload)
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:
        raise SystemExit("typed judgment not completed: "+str(e)) from None

if __name__=='__main__':main()
