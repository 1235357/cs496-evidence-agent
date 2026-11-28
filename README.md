# Evidence-oriented documentation agent

A CS496 research prototype for version-sensitive technical support. The goal is to distinguish questions that can be answered from applicable documentation from those that require more evidence, clarification, or review. A separate writer workflow identifies repeated documentation barriers; it never automatically edits vendor documentation.

## Quick start

Python 3.10+ is required for the standard-library policy and tests.

```sh
python -B -m unittest discover -v
```

The optional local-model development experiments require PyTorch and Transformers, a local compatible model checkpoint, and an authorized RTX 3090. No keys or model weights are provided.

```sh
python compare.py --model-dir /path/to/local/checkpoint --case dev-stagenow-mx --max-new-tokens 192 --output dev-comparison.jsonl
python paired_eval.py --model-dir /path/to/local/checkpoint --output paired-dev.jsonl
python replay_paired.py paired-dev.jsonl
```

The second experiment reuses one model draft per context condition and compares its suggested action with a deterministic routing policy. It is not a separate generation per arm. The replay reparses prior outputs and is not a new experiment.

## Components

| Module | Purpose | Current boundary |
|---|---|---|
| `archive_discovery.py` | Discover candidate document links from pinned offline landing captures | No verification of destination pages or publisher authenticity |
| `evidence_intake.py` | Scope caller-reviewed excerpts to product, release, and operation | The digest verifies supplied text integrity, not source truth |
| `context_policy.py`, `decision_policy.py` | Candidate action from explicit context and caller-mapped prerequisites | No automatic prerequisite extraction or full compatibility claim |
| `compare.py`, `paired_eval.py` | Reproducible model comparison on exposed development controls | Not a blinded benchmark; no device test |
| `replay_paired.py` | Diagnose formatting and action handling of saved drafts | Does not establish model accuracy or independent review |
| `agent.py` | Early evidence packet and writer-group prototype | Caller-provided group IDs do not establish case independence |

## Evaluation

The two questions of interest are distinct: (1) can a developer get a supported answer when documentation is available? (2) which review-confirmed repeated barriers should a technical writer improve? Neither should be evaluated by counting candidate links or edits alone.

The current prototype's published authored controls are development cases only. We aim to freeze independent source-disjoint questions and compare matched correct, partial, missing, and incorrect-version evidence with identical model budgets. Separately measure answer risk, missed valid answers, and route decisions. Related research includes [Vera-Life](https://aclanthology.org/2026.groundlm-1.18/) and [GRAB-RAG](https://aclanthology.org/2026.aacl-long.153/). A generic version-aware RAG controller is not claimed as novel.

## Data, privacy, and limitations

No raw forum backup, restricted customer ticket, private transcript, credential, or model checkpoint is included. Public documentation summaries are research inputs only; the original publisher remains authoritative. Outputs are proposals requiring review. No live forum posting, production integration, validated customer benefit, device reproduction, or holdout accuracy has been established.

### Offline candidate gathering

Use the pinned archive registry and a caller-selected input manifest containing
`question`, `product`, `version`, `operation`, `revision`, and `captures`.
Each capture contains `url`, `anchor`, and a relative `path` inside the manifest's
folder; the input is bounded to 32 captures of at most 8 MB each.

```sh
python archive_workflow.py /path/to/registry.json /path/to/manifest.json
```

Unknown version produces a clarification; absent or mismatched capture produces
missing evidence. Exact-version sections are candidates for review, not validated
answers. The registry is supplied by the caller, and the trace binds the resulting
packet, not publisher identity or a confirmed operation mapping. Normalization
may change inline punctuation and adjacency; check the original before quoting.
