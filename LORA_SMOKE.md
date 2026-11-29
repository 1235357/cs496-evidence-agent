# Optional synthetic adapter training-runtime smoke

This is a minimal offline training-runtime check, not a Zebra domain-training run or a QLoRA experiment. A single fictional manual example and three optimizer steps test whether the installed runtime supports frozen-base gradient flow, adapter updating, serialization and same-instance reload. No external data is needed.

Use a separately authorized CUDA device with at least 20 GiB free and a compatible, already downloaded Qwen2-family 7B checkpoint. The reference runtime used Qwen2.5-7B-Instruct with PyTorch 2.8.0, Transformers 4.56.1, Accelerate 1.10.1, safetensors 0.6.2. The model is loaded locally with remote model code disabled. The script creates a new output directory; it does not download a model or overwrite an existing output.

```sh
CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python lora_smoke.py --model-dir /path/to/local/checkpoint --output new-smoke-run
```

The FP16 base is frozen. Only Rank-4, alpha-8 manually implemented FP32 low-rank adapters on the final self-attention query/value projections are trainable. The loss excludes the user/generation prompt and supervises the assistant-side response and template terminator tokens. `COMPLETE.json` records scope, script/config/fixture hashes, finite nonzero gradients, loss history, allocated VRAM peak and the saved adapter hash; it is written after the same-instance serialization round-trip.

Two controlled reference runs produced identical adapter bytes, with three training losses 7.1862, 7.1835 and 7.1752, then post-step/reloaded loss 7.1632. This is an observed repeatability result, not guaranteed determinism. The peak allocated memory was approximately 15.4 GB on one RTX 3090 (not total GPU system memory). The config hash is not a weight manifest; the checkpoint label is not proof of model authenticity. Same-instance reload does not prove restart or independent deployment compatibility.

Formal adaptation still requires reviewed, permitted, family-disjoint training/validation/test examples; a matched frozen-base comparator; independent semantic scoring; and an explicitly reviewed evaluation protocol. No improvement in domain accuracy, writer usefulness or device operations has been demonstrated. This script is not PEFT, bitsandbytes or four-bit QLoRA, and must not be represented as such. Keep adapters and outputs private.
