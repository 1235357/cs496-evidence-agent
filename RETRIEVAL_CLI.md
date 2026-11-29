# Local reviewed retrieval workflow

The entry point works offline with previously captured, pinned documentation. It does not browse, call a model, check a real device, or approve an answer. It shows candidates for a reviewer to select, then reconstructs the selected evidence before passing it to the support decision workflow.

## 1. Prepare an input directory

Place the manifest, registry JSON, and approved-access local capture files in one directory. Capture paths and the registry path must be manifest-relative, inside that directory. The registry uses the same archive revision and URL/Git blob identity as `section_search.py`.

The manifest contains two objects:

- `session`: `case_id`, `question`, advisory `prediction` (the existing `intent-candidate/v1` format), explicit `review` (same case/question hash and task object as `support_session.py`), and boolean `conflict`. Do not add evidence text; evidence is derived later. If scope review is absent, search returns a scope-review state rather than candidates.
- `search`: `revision`, `registry_path`, `captures` (list of objects with `url` and relative `path`), `limit` (1–20), and `operation_description` (null or an object with `operation` and `operation_review: "CALLER_ASSERTED"`). An operation description is the caller's assertion, not verified model recognition.

## 2. Search and inspect candidates

```sh
python retrieval_cli.py search work/manifest.json > work/search.json
```

Read the normalized candidate excerpts, URL, anchor, rank and source-kind metadata. When an operation description is supplied, both original and expanded rankings are preserved. A source kind is caller metadata, not proof of completeness or authenticity.

If no candidate is returned, clarify version or retrieve more evidence; do not reuse another edition. If a conflict is asserted, route to escalation. Search does not authorize any candidate.

## 3. Explicitly review selected evidence

Create a separate `judgment.json` with exactly:

- `selection`: copy the `selection_template` from search.json. Its items are deliberately empty. Only after reading a specific excerpt, copy its `selection_item` into items and, if the reviewer actually accepts its relevance, set that item's `review` to `CALLER_REVIEW_ASSERTED`. Do not change its lane, URL, anchor or digests.
- `preconditions`: null if not yet reviewed, or an explicit applicability/rule/state object as accepted by `support_entry.py`.
- `draft_review`: null if no draft is being reviewed, or `mappings`, `attempts`, `annotations`, `coverage_asserted` as accepted by `support_entry.py`. Omit the archive; the CLI reconstructs it from the selected captures.

```sh
python retrieval_cli.py review work/manifest.json --judgment work/judgment.json > work/review.json
```

Review recomputes both retrieval and selected section identities from the local files. Changing the question, reviewed scope, registry, capture contents, selection lane, or anchor invalidates stale judgments. Even a successful call produces a traceable candidate decision, not an approved answer or a publication.

## Limits

Use only captures you are authorized to handle. This is a trusted local work-directory tool, not a sandbox for hostile concurrent filesystem changes. Keep genuine customer materials, credentials, raw forum data, and model weights outside the public repository. No deployment or customer acceptance is implied by a local CLI run.

### Candidate extension: explicit model NOT_RUN
A manifest may contain `"prediction": null` when inference has not run. Missing field or invalid non-null predictions remain rejected. No inferred intent or model identity is synthesized; scope remains separately caller asserted. The support-session, private reviewer handoff and scope handoff use v2 for this mode with explicit `model_inference_status: NOT_RUN`. Historical non-null model receipts retain v1. The retrieval view labels model inference NOT_RUN and agreement not applicable. This isolated candidate requires independent review and consumer compatibility checks before release.
