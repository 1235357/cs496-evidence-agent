"""Bounded synthetic FP16 LoRA training-runtime smoke; not domain training."""
import argparse,hashlib,json,math,time
from pathlib import Path

MESSAGES=[{'role':'user','content':'A fictional manual requires component version 2.4.10. Reported version is 2.4.2. Compare numeric components and do not assert device behavior.'},{'role':'assistant','content':'The reported version is below the documented minimum. Device behavior has not been verified.'}]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not a.model_dir.is_dir() or a.output.exists():raise SystemExit('existing local checkpoint and new output required')
    import torch
    from torch import nn
    from transformers import AutoTokenizer,AutoModelForCausalLM
    from safetensors.torch import save_file,load_file
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:raise SystemExit('exactly one operator-selected CUDA device required')
    if torch.cuda.mem_get_info()[0]<20*1024**3:raise SystemExit('insufficient available GPU memory')
    torch.manual_seed(496)
    a.output.mkdir(exist_ok=False)
    start=time.monotonic()
    tok=AutoTokenizer.from_pretrained(a.model_dir,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(a.model_dir,local_files_only=True,trust_remote_code=False,dtype=torch.float16,device_map={'':0})
    if model.config.model_type!='qwen2' or not 7_000_000_000<=sum(p.numel() for p in model.parameters())<=8_500_000_000:raise RuntimeError('expected Qwen2-family 7B checkpoint')
    model.requires_grad_(False);model.config.use_cache=False
    class LowRank(nn.Module):
        def __init__(self,base,rank=4,alpha=8):
            super().__init__();self.base=base;self.scale=alpha/rank
            self.a=nn.Parameter(torch.empty(rank,base.in_features,device=base.weight.device,dtype=torch.float32))
            self.b=nn.Parameter(torch.zeros(base.out_features,rank,device=base.weight.device,dtype=torch.float32))
            nn.init.kaiming_uniform_(self.a,a=math.sqrt(5))
        def forward(self,x):
            return self.base(x)+(torch.nn.functional.linear(torch.nn.functional.linear(x.float(),self.a),self.b)*self.scale).to(x.dtype)
    layer=model.model.layers[-1].self_attn
    layer.q_proj=LowRank(layer.q_proj);layer.v_proj=LowRank(layer.v_proj)
    trainable={k:p for k,p in model.named_parameters() if p.requires_grad}
    if len(trainable)!=4:raise RuntimeError('unexpected trainable parameter set')
    prefix=tok.apply_chat_template(MESSAGES[:1],tokenize=True,add_generation_prompt=True)
    full=tok.apply_chat_template(MESSAGES,tokenize=True,add_generation_prompt=False)
    if full[:len(prefix)]!=prefix or not len(prefix)<len(full)<=256:raise RuntimeError('unexpected token boundary')
    ids=torch.tensor([full],device='cuda');labels=ids.clone();labels[:,:len(prefix)]=-100;mask=torch.ones_like(ids)
    opt=torch.optim.AdamW(trainable.values(),lr=2e-4)
    model.train();losses=[];grads=[]
    for step in range(3):
        opt.zero_grad(set_to_none=True)
        loss=model(input_ids=ids,attention_mask=mask,labels=labels).loss
        if not torch.isfinite(loss):raise RuntimeError('nonfinite loss')
        loss.backward()
        norm=sum(float(p.grad.detach().float().square().sum()) for p in trainable.values() if p.grad is not None)**.5
        if not (math.isfinite(norm) and norm>0):raise RuntimeError('missing or nonfinite gradient')
        torch.nn.utils.clip_grad_norm_(trainable.values(),1.0);opt.step()
        losses.append(float(loss.detach()));grads.append(norm)
        if any(p.grad is not None for p in model.parameters() if not p.requires_grad):raise RuntimeError('base gradient found')
    model.eval()
    with torch.no_grad():after=float(model(input_ids=ids,attention_mask=mask,labels=labels).loss)
    weights={k:v.detach().cpu().contiguous() for k,v in trainable.items()}
    adapter=a.output/'adapter.safetensors';save_file(weights,str(adapter))
    with torch.no_grad():
        for p in trainable.values():p.zero_()
        loaded=load_file(str(adapter))
        for k,p in trainable.items():p.copy_(loaded[k].to(p.device))
        reread=float(model(input_ids=ids,attention_mask=mask,labels=labels).loss)
    if not math.isfinite(after) or abs(reread-after)>1e-5:raise RuntimeError('reload mismatch')
    r={'schema':'lora-smoke/v1','study':'SYNTHETIC_TRAINING_RUNTIME_SMOKE_NOT_DOMAIN_TRAINING','type':'FP16_BASE_MANUAL_LORA_NOT_QLORA','model_type':model.config.model_type,'checkpoint_label':a.model_dir.name,'config_sha256':sha(a.model_dir/'config.json'),'script_sha256':sha(Path(__file__)),'fixture_sha256':hashlib.sha256(json.dumps(MESSAGES,sort_keys=True).encode()).hexdigest(),'rank':4,'alpha':8,'target':'last self-attention q_proj and v_proj','trainable_parameters':sum(x.numel() for x in trainable.values()),'full_tokens':len(full),'assistant_tokens':len(full)-len(prefix),'steps':3,'losses':losses,'gradient_norms':grads,'after_loss':after,'reloaded_loss':reread,'peak_vram_bytes':torch.cuda.max_memory_allocated(),'adapter_sha256':sha(adapter),'elapsed_seconds':round(time.monotonic()-start,3),'base_frozen':True,'domain_improvement_verified':False}
    with (a.output/'COMPLETE.json').open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,allow_nan=False))
if __name__=='__main__':main()
