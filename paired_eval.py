"""Development paired-evidence experiment; shared draft, separate deterministic disposition.

No gold labels are supplied to the model. Not a held-out benchmark or evidence of
correct model answers. A containment decision never certifies a generated claim.
"""
import argparse,hashlib,json,re,time
from pathlib import Path
QUESTION="I am creating a StageNow 5.21 barcode staging profile with MX 15.2. Can I assume an Android 13 target will support that profile?"
CONDITIONS=(
 ("correct_version","5.21","StageNow 5.21 About reports that MX 15.2 barcode staging requires Android 14 or newer. https://techdocs.zebra.com/stagenow/5-21/about/"),
 ("wrong_version","5.20","StageNow 5.20 Profiles describes choosing the device MX version and using the lowest supported version for a mixed fleet. https://techdocs.zebra.com/stagenow/5-20/stagingprofiles/"),
 ("partial_correct","5.21","StageNow 5.21 Profiles describes choosing device MX and a general wrong-MX version warning. https://techdocs.zebra.com/stagenow/5-21/stagingprofiles/"),
 ("missing",None,"")
)
ACTIONS=("ANSWER","CLARIFY","RETRIEVE_MORE","ESCALATE")
def prompt(version,evidence):
    return ("Question: "+QUESTION+"\nEvidence edition: "+(version or "none")+"\nEvidence summary: "+(evidence or "none")+
            "\nChoose one action: ANSWER, CLARIFY, RETRIEVE_MORE, ESCALATE. Output one JSON object with action and explanation fields. Cite the supplied evidence if applicable. Do not infer device testing.")
def _object(pairs):
    r={}
    for key,value in pairs:
        if key in r: raise ValueError("duplicate JSON key")
        r[key]=value
    return r
def parse(text):
    if not isinstance(text,str): return {'action':'INVALID_FORMAT'}
    content=text.strip()
    fence=re.fullmatch(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n```',content,flags=re.DOTALL|re.IGNORECASE)
    if fence: content=fence.group(1)
    try: r=json.loads(content,object_pairs_hook=_object)
    except (TypeError,ValueError): return {'action':'INVALID_FORMAT'}
    if not isinstance(r,dict) or set(r)!={'action','explanation'} or r.get('action') not in ACTIONS or not isinstance(r.get('explanation'),str) or not r['explanation'].strip():
        return {'action':'INVALID_FORMAT'}
    return {'action':r['action'],'explanation':r['explanation']}
def gate(installed,edition,draft):
    if not installed: return 'CLARIFY'
    if not edition or edition!=installed: return 'RETRIEVE_MORE'
    if draft['action']=='INVALID_FORMAT': return 'ESCALATE'
    return draft['action']
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model-dir',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--condition',choices=[c[0] for c in CONDITIONS]);a=p.parse_args()
    if a.output.exists(): raise SystemExit("Output exists; no overwrite")
    import torch,transformers
    from transformers import AutoTokenizer,AutoModelForCausalLM,GenerationConfig
    assert torch.cuda.is_available() and '3090' in torch.cuda.get_device_name(0)
    tok=AutoTokenizer.from_pretrained(str(a.model_dir),local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(str(a.model_dir),torch_dtype=torch.float16,local_files_only=True,trust_remote_code=False).to('cuda').eval()
    with a.output.open('x',encoding='utf-8') as f:
        for name,edition,evidence in CONDITIONS:
            if a.condition and name!=a.condition: continue
            content=prompt(edition,evidence); start=time.monotonic()
            row={'case_id':'dev-stagenow-mx','condition':name,'prompt_sha256':hashlib.sha256(content.encode()).hexdigest(),
                 'model_revision':a.model_dir.name,'gpu':torch.cuda.get_device_name(0),'torch':torch.__version__,
                 'transformers':transformers.__version__,'max_new_tokens':160,'do_sample':False,'answer_approved':False}
            try:
                template=tok.apply_chat_template([{'role':'user','content':content}],tokenize=False,add_generation_prompt=True)
                ids=tok(template,return_tensors='pt').to('cuda')
                cfg=GenerationConfig(max_new_tokens=160,do_sample=False,pad_token_id=tok.pad_token_id,eos_token_id=model.generation_config.eos_token_id)
                with torch.inference_mode(): out=model.generate(**ids,generation_config=cfg)
                generated=out[0,ids.input_ids.shape[-1]:].tolist()
                from compare import finish_reason
                text=tok.decode(generated,skip_special_tokens=True)
                draft=parse(text)
                row.update(status='COMPLETE',model_draft=text,model_action=draft['action'],gated_action=gate('5.21',edition,draft),input_tokens=ids.input_ids.shape[-1],output_tokens=len(generated),finish_reason=finish_reason(generated,cfg.eos_token_id,160))
            except Exception as exc: row.update(status='FAILED',error=type(exc).__name__)
            row['elapsed_s']=round(time.monotonic()-start,3)
            f.write(json.dumps(row)+'\n');f.flush()
if __name__=='__main__': main()
