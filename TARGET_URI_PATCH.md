# Bound editorial candidate

Run against a reviewed case manifest and its evidence judgment:

```sh
python3 target_uri_patch.py manifest.json --judgment judgment.json --output candidate.zip
python3 target_uri_patch.py manifest.json --judgment judgment.json --output candidate.zip --verify
```

The command recomputes the handoff and only accepts the recognized StageNow 5.4 TargetURI role conflict. It generates original, marked and clean source text plus an escaped editorial review and a receipt. It rejects duplicate or hidden targets and never renders the capture as executable HTML. It does not contact a provider, change source files, publish, verify a device, or certify full-page capture completeness. The older reviewed 2.5 direction is not editable by this command. Results are candidates, not customer approvals.

The known pair is a development regression, not a held-out benchmark. Evaluation should independently freeze issue families, version/operation labels, applicable evidence and action labels before testing. Report false-edit and missed-edit rates, joint action/version/anchor success, citation validity, abstention, provider failures, and latency. Compare direct model, version-RAG, and identical-evidence harness; optional same-base adapter only after a repeatable residual error is demonstrated.

For a verified offline batch, select a single explicit eligible ordinal:

```sh
python3 batch_writer_export.py batch.json --review verified-review --ordinal 2 --output candidate.zip
python3 batch_writer_export.py batch.json --review verified-review --ordinal 2 --output candidate.zip --verify
```

The ordinal is an example, not an automatic selection. The exporter recomputes the entire batch and rejects drift in the manifest, judgment, capture, or handoff identity. Existing legacy-reference exports retain their receipt format. Ineligible or model-planned cases cannot be exported by this writer.
