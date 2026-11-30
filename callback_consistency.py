"""Conservative editorial check of a reviewed, ordinary Android callback excerpt.

Not a Java parser, compiler, runtime test, security assessment, or automatic patch.
"""
import hashlib,re

RULE='CALLBACK_RESULT_SOURCE_CONSISTENCY_V1'
TOKEN=re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_$][A-Za-z0-9_$]*|[^\s]',re.S)
IDENT=r'[A-Za-z_$][A-Za-z0-9_$]*'
KEY=r'"com\.symbol\.datawedge\.api\.RESULT_[A-Z_]+"'
SIGNATURE=['public','void','onReceive','(','Context','context',',','Intent','intent',')','{']

def analyze(code):
    if not isinstance(code,str) or len(code.encode('utf-8'))>128_000:
        raise ValueError('bounded reviewed excerpt required')
    result={'schema':'callback-source-consistency/v1','rule':RULE,
            'source_sha256':hashlib.sha256(code.encode()).hexdigest(),
            'status':'REVIEW_REQUIRED','result_key':None,'reason':'Callback source roles not established within the supported excerpt shape.',
            'compiler_run':False,'device_verified':False,'publication_approved':False,'automatic_patch':False}
    tokens=[t for t in TOKEN.findall(code) if not t.startswith(('//','/*'))]
    if any(t in ('"',"\'") for t in tokens) or any(tokens[i:i+2] in (['/','*'],['*','/']) for i in range(len(tokens)-1)):
        return result
    starts=[i for i in range(len(tokens)-len(SIGNATURE)+1) if tokens[i:i+len(SIGNATURE)]==SIGNATURE]
    if len(starts)!=1:return result
    i=starts[0]+len(SIGNATURE);depth=1;end=None
    for j in range(i,len(tokens)):
        if tokens[j]=='{':depth+=1
        elif tokens[j]=='}':
            depth-=1
            if depth==0:end=j;break
    if end is None:return result
    body=tokens[i:end]
    # Match the complete callback body, not arbitrary substrings. No alias/dataflow guessing.
    def key(t):return bool(re.fullmatch(KEY,t))
    def variable(t):return bool(re.fullmatch(IDENT,t)) and t not in ('intent','context','extras')
    prefix=['Bundle','extras','=']
    source=None
    if body[:len(prefix)]==prefix:
        if body[3:10]==['getIntent','(',')','.','getExtras','(',')'] and body[10:11]==[';']:
            source='UNQUALIFIED_GETTER';body=body[11:]
        elif body[3:8]==['intent','.','getExtras','(',')'] and body[8:9]==[';']:
            source='CALLBACK_PARAMETER';body=body[9:]
        else:return result
    if len(body)<12 or body[:5]!=['if','(','intent','.','hasExtra'] or body[5]!='(' or not key(body[6]) or body[7:10]!=[')',')','{']:
        return result
    k=body[6]; tail=body[10:]
    if len(tail)<10 or tail[0]!='String' or not variable(tail[1]) or tail[2]!='=':
        return result
    rest=tail[3:]
    # Allow only the observed benign publication of the local result to a debug log.
    # The label must be a string literal and the appended variable the exact assignment.
    def final_rest(expected):
        if rest==expected:return True
        suffix=rest[len(expected)-1:]
        return (rest[:len(expected)-1]==expected[:-1] and len(suffix)==12
                and suffix[:6]==['Log','.','d','(','TAG',',']
                and re.fullmatch(r'"(?:\\.|[^"\\])*"',suffix[6])
                and suffix[7:]==['+',tail[1],')',';','}'])
    if source is not None:
        expected=['extras','.','getString','(',k,')',';','}']
        if not final_rest(expected):return result
        result['status']='CANDIDATE_SOURCE_MISMATCH' if source=='UNQUALIFIED_GETTER' else 'NO_MISMATCH_DETECTED'
        result['reason']='Result presence is checked on the received callback, but its value bundle is initialized by an unqualified getIntent() call; verify the enclosing binding.' if source=='UNQUALIFIED_GETTER' else 'The checked callback also supplies the result bundle.'
    else:
        if not final_rest(['intent','.','getStringExtra','(',k,')',';','}']):return result
        result['status']='NO_MISMATCH_DETECTED'
        result['reason']='Presence and value retrieval use the same callback argument.'
    result['result_key']=k[1:-1]
    return result

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reviewed_excerpt',type=Path,help='locally reviewed source text (not an active webpage)')
    args=p.parse_args()
    with args.reviewed_excerpt.open('rb') as f:
        raw=f.read(128_001)
    if len(raw)>128_000:raise ValueError('bounded reviewed excerpt required')
    print(json.dumps(analyze(raw.decode('utf-8')),indent=2,ensure_ascii=False))

if __name__=='__main__':main()
