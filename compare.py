"""Bounded development-only comparison. No remote API, no customer data."""
import argparse,hashlib,json,time
from pathlib import Path
CASES=[
 {'id':'dev-dw-trigger','question':'Using Zebra DataWedge 15.0, how can an on-screen button request a scan? Does a successful command guarantee a decoded barcode?',
 'evidence':'DataWedge 15.0 Soft Scan Trigger API documents START_SCANNING, STOP_SCANNING and TOGGLE_SCANNING; barcode input must be enabled in the active profile. A command response is not proof of decoding. Source: https://techdocs.zebra.com/datawedge/15-0/guide/api/softscantrigger/'},
 {'id':'dev-unknown-version','question':'My Zebra Android scanning application stopped receiving broadcasts after upgrading. Can you give a definitive fix without the Android and DataWedge versions?',
 'evidence':'DataWedge 15.0 Intent Output describes broadcast delivery and profile configuration. The actual installed DataWedge and Android versions, receiver implementation and logs are unknown. Source: https://techdocs.zebra.com/datawedge/15-0/guide/output/intent/'},
]
ARMS=('direct','retrieval','gated')
def finish_reason(tokens,eos,cap):
 eos_ids={eos} if isinstance(eos,int) else set(eos or [])
 return 'EOS' if tokens and tokens[-1] in eos_ids else 'TOKEN_LIMIT' if len(tokens)==cap else 'OTHER_STOP'
def prompt(case,arm):
 base='Answer the documentation question concisely. Distinguish unsupported from unknown. Question: '+case['question']
 if arm!='direct': base+='\nProvided evidence: '+case['evidence']
 if arm=='gated': base+='\nUse only the supplied evidence; cite the source for supported claims, preserve unknown versions and do not assert device behavior not demonstrated. Ask a necessary clarification when evidence is insufficient.'
 return base
def main():
 p=argparse.ArgumentParser();p.add_argument('--model-dir',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--max-new-tokens',type=int,choices=(96,192,256),default=96);p.add_argument('--case',choices=[c['id'] for c in CASES]);a=p.parse_args()
 if a.output.exists(): raise SystemExit('Output exists; no overwrite')
 import torch,transformers
 from transformers import AutoTokenizer,AutoModelForCausalLM,GenerationConfig
 assert torch.cuda.is_available() and '3090' in torch.cuda.get_device_name(0)
 model_path=str(a.model_dir)
 tok=AutoTokenizer.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
 model=AutoModelForCausalLM.from_pretrained(model_path,torch_dtype=torch.float16,local_files_only=True,trust_remote_code=False).to('cuda').eval()
 rows=[]
 with a.output.open('x',encoding='utf-8') as f:
  for case in CASES:
   if a.case and case['id']!=a.case: continue
   for arm in ARMS:
    content=prompt(case,arm); start=time.monotonic()
    row={'case_id':case['id'],'arm':arm,'prompt':content,'prompt_sha256':hashlib.sha256(content.encode()).hexdigest(),'model_revision':a.model_dir.name,'torch':torch.__version__,'transformers':transformers.__version__,'gpu':torch.cuda.get_device_name(0),'max_new_tokens':a.max_new_tokens,'do_sample':False}
    try:
     text=tok.apply_chat_template([{'role':'user','content':content}],tokenize=False,add_generation_prompt=True)
     ids=tok(text,return_tensors='pt').to('cuda')
     cfg=GenerationConfig(max_new_tokens=a.max_new_tokens,do_sample=False,pad_token_id=tok.pad_token_id,eos_token_id=model.generation_config.eos_token_id)
     with torch.inference_mode(): out=model.generate(**ids,generation_config=cfg)
     generated=out[0,ids.input_ids.shape[-1]:].tolist()
     row.update(status='COMPLETE',input_tokens=ids.input_ids.shape[-1],output_tokens=len(generated),finish_reason=finish_reason(generated,cfg.eos_token_id,a.max_new_tokens),answer=tok.decode(generated,skip_special_tokens=True))
    except Exception as exc: row.update(status='FAILED',error=type(exc).__name__)
    row['elapsed_s']=round(time.monotonic()-start,3);f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush();rows.append(row)
 print(json.dumps({'runs':len(rows),'complete':sum(r['status']=='COMPLETE' for r in rows),'scope':'authored development only'}))
if __name__=='__main__': main()
