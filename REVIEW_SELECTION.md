# Prepare an explicit evidence selection without copying candidate identity JSON

Inspect the current candidate HTML first. After deciding relevance, pass the exact retrieval trace and scope review SHA-256 values displayed on the page and only the inspected lane/rank(s). The helper recomputes the manifest and refuses a different ranking or scope digest, missing scope, duplicate sections, ineligible source URLs, or absent ranks. It outputs a stage-one judgment JSON to stdout; it does not review semantics or approve any action.

```sh
python retrieval_view.py work/manifest.json > work/search.html
# Read search.html, then substitute the complete ranking and scope digests shown there.
python review_selection.py work/manifest.json --trace EXACT_SHA256 --scope-trace EXACT_SCOPE_SHA256 --select original:1 --assert-relevance > work/selection.json
python retrieval_view.py work/manifest.json --judgment work/selection.json > work/review.html
```

Select another lane/rank using another explicit --select argument. The assertion is the caller's responsibility, not a verification by the tool. Only selection is prepared; prerequisite and draft review remain null, so downstream review remains required. No network, model execution, device action, publishing, or independent review is performed.

Use a new output filename, not a redirection that overwrites an existing judgment on error. The expected next step for eligible document evidence is normally PRECONDITION_REVIEW_REQUIRED; do not treat this as semantic approval. If a source appears in both lanes, choose one.
