# Question-part coverage
A public compound-question case showed that a scoped paraphrase can silently omit another requested deliverable. This is distinct from unsupported claims and from model refusal. The caller should preserve and explicitly review every original requested part before reasoning. The local coverage module binds the exact question and draft and distinguishes addressed, clarification, and omitted excerpts. It cannot prove decomposition completeness or semantic support. All results are unapproved and require further review; no automatic publishing.

Verified in development: ten tests, including exact retained API receipt digest, input/projection binding, and route mismatch. On a real compound public question's saved API result (not a new model run), explicit caller review marked the layout part clarification and normal settings interface part addressed. The original model selected ANSWER; bound review returned ACTION_REVIEW_REQUIRED, approval false. This is caller review, not independent semantic evaluation. Do not publish the private execution receipt.

## Usage
Keep the original input and saved API result in an authorized private workspace. Provide a separate JSON judgment with exactly `parts` and `coverage_asserted`; each part has an exact `question_excerpt`, `status` (ADDRESSED, CLARIFICATION, or OMITTED), `draft_excerpt` (exact answer text, unknown text, or empty for OMITTED), and `reason`. A coverage assertion is not an independent completeness verification. Run:

```sh
python question_coverage.py input.json result.json judgment.json --output new-coverage.json
```

An omission takes precedence. A caller-identified clarification with model action ANSWER triggers ACTION_REVIEW_REQUIRED. No network, execution, publication or automatic answer approval follows; it is a separate review receipt.
