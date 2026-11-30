"""Run one bounded local development inference arm. Run base and adapter in separate invocations."""
import argparse,hashlib,json,math,time,uuid
from pathlib import Path
from paired_adapter import sha,valid
PROMPT="A fictional manual requires component version 2.4.10. Reported version is 2.4.2. Compare numeric components and do not assert device behavior."
CONFIG={"dtype":"float16","max_new_tokens":64,"do_sample":False,"rank":4,"alpha":8,"target":"last self-attention q_proj and v_proj"}

def file_sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()

def checkpoint_identity(root):
    allowed={".json",".safetensors",".txt",".model",".tiktoken",".jinja"}
    if root.is_symlink():raise ValueError('local immutable checkpoint directory required')
    entries=list(root.iterdir())
    if any(p.is_symlink() or p.is_dir() for p in entries):raise ValueError("flat immutable checkpoint required")
    files=sorted(p for p in entries if p.is_file() and p.suffix in allowed)
    if not 1<=len(files)<=128 or not any(p.suffix==".safetensors" for p in files) or not (root/"config.json").is_file():raise ValueError("bounded safetensors checkpoint required")
    if sum(p.stat().st_size for p in files)>30_000_000_000:raise ValueError("checkpoint exceeds limit")
    return sha(json.dumps([(p.name,file_sha(p)) for p in files],separators=(",",":")).encode())

def prompt_ids(tokenizer, text):
    """Normalize the chat template across tokenizer return-type changes."""
    rendered=tokenizer.apply_chat_template([{"role":"user","content":text}],tokenize=False,add_generation_prompt=True)
    if not isinstance(rendered,str) or not rendered:raise RuntimeError("invalid rendered prompt")
    ids=tokenizer(rendered,add_special_tokens=False)["input_ids"]
    if not isinstance(ids,list) or not 0<len(ids)<=256 or any(type(x) is not int or x<0 for x in ids):raise RuntimeError("prompt length or token IDs")
    return ids

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--model-dir",type=Path,required=True);p.add_argument("--checkpoint-sha256",required=True);p.add_argument("--arm",choices=("base","adapter"),required=True);p.add_argument("--adapter",type=Path);p.add_argument("--adapter-sha256");p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.output.exists() or not a.model_dir.is_dir():raise SystemExit("new output and existing local checkpoint required")
    if (a.arm=="adapter") != (a.adapter is not None and a.adapter_sha256 is not None) or (a.arm=="base" and (a.adapter is not None or a.adapter_sha256 is not None)):raise SystemExit("arm/adapter mismatch")
    if checkpoint_identity(a.model_dir)!=a.checkpoint_sha256:raise SystemExit("checkpoint mismatch")
    if a.adapter and (a.adapter.is_symlink() or not a.adapter.is_file() or a.adapter.stat().st_size>2_000_000 or file_sha(a.adapter)!=a.adapter_sha256):raise SystemExit("adapter mismatch")
    import torch,transformers,safetensors
    from torch import nn
    from transformers import AutoTokenizer,AutoModelForCausalLM
    from safetensors.torch import load_file
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or torch.cuda.mem_get_info()[0]<20*1024**3:raise SystemExit("exactly one selected CUDA device, >=20GiB available required")
    if "3090" not in torch.cuda.get_device_name(0):raise SystemExit("selected device is not RTX 3090")
    tok=AutoTokenizer.from_pretrained(a.model_dir,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(a.model_dir,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float16).to("cuda:0")
    if model.config.model_type!="qwen2" or not 7_000_000_000<=sum(p.numel() for p in model.parameters())<=8_500_000_000:raise RuntimeError("expected Qwen2-family 7B checkpoint")
    model.requires_grad_(False)
    if a.adapter:
        class LowRank(nn.Module):
            def __init__(self,base):
                super().__init__();self.base=base;self.scale=2
                self.a=nn.Parameter(torch.zeros(4,base.in_features,device=base.weight.device,dtype=torch.float32),requires_grad=False)
                self.b=nn.Parameter(torch.zeros(base.out_features,4,device=base.weight.device,dtype=torch.float32),requires_grad=False)
            def forward(self,x):return self.base(x)+(torch.nn.functional.linear(torch.nn.functional.linear(x.float(),self.a),self.b)*self.scale).to(x.dtype)
        layer=model.model.layers[-1].self_attn;layer.q_proj=LowRank(layer.q_proj);layer.v_proj=LowRank(layer.v_proj)
        target={k:v for k,v in model.named_parameters() if k.endswith((".q_proj.a",".q_proj.b",".v_proj.a",".v_proj.b"))}
        loaded=load_file(str(a.adapter))
        if set(loaded)!=set(target) or len(target)!=4:raise RuntimeError("adapter keys mismatch")
        with torch.no_grad():
            for k,t in target.items():
                if loaded[k].shape!=t.shape or loaded[k].dtype!=t.dtype or not torch.isfinite(loaded[k]).all():raise RuntimeError("adapter tensor mismatch")
                t.copy_(loaded[k].to(t.device))
    model.eval()
    prompt=prompt_ids(tok,PROMPT)
    ids=torch.tensor([prompt],device="cuda")
    torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.monotonic()
    with torch.inference_mode():
        output=model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),max_new_tokens=CONFIG["max_new_tokens"],do_sample=False,pad_token_id=tok.eos_token_id)
    torch.cuda.synchronize();elapsed=time.monotonic()-start
    new=output[0,len(prompt):].tolist();decoded=tok.decode(new,skip_special_tokens=True).encode()
    eos=model.generation_config.eos_token_id
    eos_ids={eos} if isinstance(eos,int) else set(eos or [])
    reason="EMPTY" if not decoded.strip() else "STOP" if new[-1] in eos_ids else "LENGTH" if len(new)==CONFIG["max_new_tokens"] else "OTHER_STOP"
    if checkpoint_identity(a.model_dir)!=a.checkpoint_sha256 or (a.adapter and file_sha(a.adapter)!=a.adapter_sha256):raise RuntimeError("input identity drift")
    config=dict(CONFIG,runtime={"gpu":torch.cuda.get_device_name(0),"torch":torch.__version__,"transformers":transformers.__version__,"safetensors":safetensors.__version__,"cuda":torch.version.cuda,"runner_sha256":file_sha(Path(__file__)),"pad_token_id":tok.eos_token_id},model_config=model.config.to_dict(),generation_config=model.generation_config.to_dict())
    # Include actual token IDs and generation/environment configuration, without storing private paths.
    config["model_config"].pop("_name_or_path",None)
    config_bytes=json.dumps(config,sort_keys=True,default=str).encode()
    receipt=dict(schema="adapter-ablation-arm/v1",run_id=uuid.uuid4().hex,arm=a.arm,checkpoint_sha256=a.checkpoint_sha256,prompt_sha256=sha(json.dumps(prompt,separators=(",",":")).encode()),config_sha256=sha(config_bytes),adapter_sha256=a.adapter_sha256,output_sha256=sha(decoded),elapsed_seconds=elapsed,peak_vram_bytes=torch.cuda.max_memory_allocated(),finish_reason=reason,process_independent_asserted=True,training_base_verified=False)
    valid(receipt)
    a.output.mkdir(exist_ok=False)
    with (a.output/"output.txt").open("xb") as f:f.write(decoded)
    with (a.output/"config.json").open("xb") as f:f.write(config_bytes)
    with (a.output/"COMPLETE.json").open("x") as f:json.dump(receipt,f,indent=2,allow_nan=False)
if __name__=="__main__":main()
