# Private batch case triage

Review up to 16 cases in a single offline run. A local batch manifest lists explicit case manifests and previously prepared evidence judgments; optional version-role judgment paths can be null. Paths must be relative to the trusted batch manifest directory and remain within it. For example:

```json
{
  "cases": [
    {"manifest":"case-a/manifest.json","judgment":"case-a/judgment.json","role_judgment":null},
    {"manifest":"case-b/manifest.json","judgment":"case-b/judgment.json","role_judgment":"case-b/role.json"}
  ]
}
```

```sh
python batch_review.py batch.json --output new-run
python batch_review.py batch.json --output new-run --verify
```

Open the private offline `index.html` to see all entries in order and navigate to each valid case's exact reviewer handoff. The summary records manifest bytes, parsed judgment digests, capture digests, handoff trace, and whether an API payload could be planned. A draft plan is not a provider attempt, answer, verified device result or publication approval. There is no provider configuration and no model request.

Invalid case inputs remain visible by ordinal and stop that entry (no handoff is generated). Malformed batch structures, duplicate valid case IDs and output limits stop the batch. The new output directory is exclusive; COMPLETE.json is written last. On interruption, do not retry using that directory. Verification recomputes the output against original inputs and rejects extra, missing or changed members. This is byte consistency, not source authenticity or semantic verification. Keep output private; use a trusted directory and do not concurrently alter its inputs or files.

If the reviewed return-description lint finds a scoped contradiction, the row is marked `EDITORIAL_CONSISTENCY_REVIEW_REQUIRED` with no model plan, and its handoff includes the source-bound candidate. Rebuild a new queue after updating workflow code; do not reuse old receipts for new provider dispatch.

A newly matched point-of-use prerequisite candidate (see [scope and limitations](POINT_OF_USE.md)) is stopped before inference; a prior plan allowing it is stale under the new workflow.
