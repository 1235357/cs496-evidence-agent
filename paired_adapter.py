"""Compare two independently recorded adapter-ablation inference runs, not domain accuracy."""
import json,hashlib,math,re
from pathlib import Path

def sha(data):return hashlib.sha256(data).hexdigest()
FIELDS={'schema','run_id','arm','checkpoint_sha256','prompt_sha256','config_sha256','adapter_sha256','output_sha256','elapsed_seconds','peak_vram_bytes','finish_reason','process_independent_asserted','training_base_verified'}
def valid(r):
    if not isinstance(r,dict) or set(r)!=FIELDS or r['schema']!='adapter-ablation-arm/v1':raise ValueError('invalid receipt')
    if r['arm'] not in ('base','adapter') or not isinstance(r['run_id'],str) or not r['run_id']:raise ValueError('invalid arm')
    if r['training_base_verified'] is not False:raise ValueError('training provenance not verified in this diagnostic')
    if r['process_independent_asserted'] is not True:raise ValueError('independent run assertion required')
    for k in ('checkpoint_sha256','prompt_sha256','config_sha256','output_sha256'):
        if not isinstance(r[k],str) or not re.fullmatch('[0-9a-f]{64}',r[k]):raise ValueError('invalid digest')
    a=r['adapter_sha256']
    if (r['arm']=='base' and a is not None) or (r['arm']=='adapter' and (not isinstance(a,str) or not re.fullmatch('[0-9a-f]{64}',a))):raise ValueError('adapter identity mismatch')
    t=r['elapsed_seconds']
    if type(t) not in (int,float) or not math.isfinite(t) or t<=0 or type(r['peak_vram_bytes']) is not int or r['peak_vram_bytes']<=0:raise ValueError('missing resource measurement')
    if r['finish_reason'] not in ('STOP','LENGTH','ERROR','OTHER_STOP','EMPTY'):raise ValueError('invalid finish reason')

def compare(base,adapted,base_output,adapted_output):
    valid(base);valid(adapted)
    if base['arm']!='base' or adapted['arm']!='adapter' or base['run_id']==adapted['run_id']:raise ValueError('distinct paired arms required')
    if any(base[k]!=adapted[k] for k in ('checkpoint_sha256','prompt_sha256','config_sha256')):raise ValueError('unmatched base/prompt/config')
    if any(not isinstance(b,bytes) or len(b)>1_000_000 or sha(b)!=r['output_sha256'] for b,r in ((base_output,base),(adapted_output,adapted))):raise ValueError('output binding mismatch')
    completed=base['finish_reason']=='STOP' and adapted['finish_reason']=='STOP' and bool(base_output.strip()) and bool(adapted_output.strip())
    return {'schema':'adapter-ablation-comparison/v1','status':'PAIRED_DEVELOPMENT_OUTPUTS' if completed else 'INCOMPLETE_RUN','base':base,'adapter':adapted,'resource_delta':{'elapsed_seconds':adapted['elapsed_seconds']-base['elapsed_seconds'],'peak_vram_bytes':adapted['peak_vram_bytes']-base['peak_vram_bytes']},'output_equal':base_output==adapted_output,'semantic_score':None,'domain_improvement_verified':False,'independent_process_verified':False}

def read_arm(directory):
    def read(name,limit):
        p=directory/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>limit:raise ValueError('invalid or oversized arm member')
        return p.read_bytes()
    if directory.is_symlink() or not directory.is_dir() or {p.name for p in directory.iterdir()}!={'COMPLETE.json','config.json','output.txt'}:raise ValueError('exact completed arm directory required')
    r=json.loads(read('COMPLETE.json',32_000));valid(r)
    config=read('config.json',512_000)
    if sha(config)!=r['config_sha256']:raise ValueError('runtime configuration differs')
    return r,read('output.txt',1_000_000),config
def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--adapter',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    b,bout,bc=read_arm(a.base);t,tout,tc=read_arm(a.adapter)
    if bc!=tc:raise ValueError('effective config differs')
    r=compare(b,t,bout,tout)
    with a.output.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
