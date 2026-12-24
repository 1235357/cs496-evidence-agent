# Evidence-oriented documentation agent

A CS496 research prototype for version-sensitive technical support. The goal is to distinguish questions that can be answered from applicable documentation from those that require more evidence, clarification, or review. A separate writer workflow identifies repeated documentation barriers; it never automatically edits vendor documentation.

## Two ways to review a support question

The Python prototype below checks whether the available guide covers the device and version in the question. If the version is missing, the first useful response is a request for that detail. The [case study](https://1235357.github.io/projects/cs496-support-evidence-gate.html) shows how the outcome changes when the caller supplies it.

The [v0.17.0 development archive](cs496-browser-extension-0.17.0-development-CANDIDATE.zip) contains a separate Chrome side panel for collecting evidence. Pick a saved page and the panel suggests related passages from the same product and guide edition. A reviewer still needs to confirm that the guide applies to the installed version. The panel can also compare a downloaded backup with local storage without changing either copy.

This archive is a development snapshot. Its tests run offline with Node.js 22 or later. Extract it into a new directory and run `npm test` there. These checks cover local behavior. Browser integration and live model behavior need separate verification.

## Quick start

Python 3.10+ is required for the standard-library policy and tests.

```sh
python -B -m unittest discover -v
```

### Run the evidence-to-review workflow

Use a trusted local manifest and captured official documentation. The detailed input contract is in [RETRIEVAL_CLI.md](RETRIEVAL_CLI.md). First inspect version-scoped candidate passages, then supply an explicit reviewer judgment; unresolved scope or prerequisites are a valid stopped outcome.

```sh
python case_workbench.py inspect manifest.json --output new-inspection
python case_workbench.py review manifest.json --judgment reviewed-judgment.json --output new-handoff
```

For a multi-case offline triage queue, see [BATCH_REVIEW.md](BATCH_REVIEW.md). The [bounded live draft batch](BATCH_API.md) uses explicit eligible ordinals and an approved provider, with no automatic retry.

Open `new-inspection/review.html` and `new-handoff/handoff.html` locally; keep generated outputs private. Read [CASE_WORKBENCH.md](CASE_WORKBENCH.md) for optional version roles and completion checks. Do not open raw captures as active webpages.

For cases ready for a draft, an explicitly configured OpenAI-compatible provider can be called from its approved network. Run with reviewed inputs only and a fresh output directory:

```sh
python api_workbench.py manifest.json --judgment reviewed-judgment.json --base-url http://127.0.0.1:8000/v1 --model local-model --output new-model-run
```

See [API_WORKBENCH.md](API_WORKBENCH.md) and [API_AGENT.md](API_AGENT.md). Blocked cases make no provider request. [TYPED_PRECONDITIONS.md](TYPED_PRECONDITIONS.md) describes caller-reviewed numeric and hardware prerequisite comparisons that stop before inference when conditions are unmet or unknown. [TYPED_JUDGMENT.md](TYPED_JUDGMENT.md) explains how a reviewer can compose those bindings from compact rules without copying source identities. A completed draft still requires semantic review; if a run is interrupted, inspect its reservation rather than automatically replaying it. For a narrow rule-based check of reviewed result-description conflicts, see [RETURN_CONSISTENCY.md](RETURN_CONSISTENCY.md). For separate writer candidates, use [WRITER_INTAKE.md](WRITER_INTAKE.md); it requires explicit editorial judgments and does not modify vendor pages. After reviewing an exact paragraph operation, [WRITER_PATCH.md](WRITER_PATCH.md) describes a private, reversible three-mode source revision and independent verification workflow. It does not publish vendor documents.

### Reproduce local model diagnostics

The optional local-model development experiments require PyTorch and Transformers, a local compatible model checkpoint, and an authorized RTX 3090. No keys or model weights are provided. An optional synthetic frozen-base adapter training-runtime check is documented in [LORA_SMOKE.md](LORA_SMOKE.md); it is not domain-training evidence.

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
