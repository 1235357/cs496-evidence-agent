# Local paired adapter-loader development diagnostic
This compares two separately invoked runs of a fixed fictional version-ordering prompt with the same local Qwen2-family 7B checkpoint, greedy generation, and recorded runtime. Historical adapter training-base identity was not captured; it remains unverified. This is not a Zebra-domain training experiment.

Prerequisites: trusted flat immutable local safetensors checkpoint, independently verified SHA-256 manifest, trusted saved historical manual rank-4 q/v adapter, one authorized RTX 3090 with at least 20 GiB free. No downloads or external endpoint. Use a short operator-controlled wall-time limit.

Run base and adapter in separate processes using the same checkpoint pin and independently recorded adapter digest. Each run writes COMPLETE.json, config.json and output.txt to a new directory. paired_adapter.py validates and compares the two directories. Matching receipts bind observed outputs and resources, not process independence or semantic improvement. LENGTH, EMPTY and errors are not completed answers. No actual GPU inference has been performed.
