# Review-bound paragraph revision

This offline workflow turns one explicitly reviewed writer candidate into exact, reversible paragraph revisions. It supports plain-text paragraph replacement or insertion after a unique plain-text paragraph within a visible, reviewed article section, plus an optional narrowly scoped inline identifier operation described below. It stops at the next visible heading; this is intentionally narrower than retrieval. It does not publish, execute document content, or establish semantic correctness.

Use an operator-controlled directory containing the original manifest, original source captures, evidence and editorial judgments, and unchanged writer bundle from `writer_intake.py`. Do not use an untrusted shared directory or concurrently alter inputs. A hash verifies consistency, not reviewer identity or publisher authenticity.

1. Create a separate candidate patch judgment template.
   ```sh
   python candidate_patch.py template manifest.json --evidence-judgment evidence.json --editorial-judgment editorial.json --writer-directory writer --operation REPLACE_PARAGRAPH --expected-text 'The exact original paragraph.' --output patch-judgment.json
   ```
2. Inspect the source, version, anchor, paragraph and change type. Only the operator sets the template's review field to `CALLER_REVIEW_ASSERTED`. The template itself has no review, and is not a publication approval. If an original role judgment exists, pass `--role-judgment` consistently for all commands.
3. Produce a new private output directory using the reviewed patch judgment.
   ```sh
   python candidate_patch.py write manifest.json --evidence-judgment evidence.json --editorial-judgment editorial.json --writer-directory writer --patch-judgment patch-judgment.json --output patch-output
   ```
4. Independently recompute and verify all files and completion receipt against the retained inputs.
   ```sh
   python candidate_patch.py verify manifest.json --evidence-judgment evidence.json --editorial-judgment editorial.json --writer-directory writer --patch-judgment patch-judgment.json --output patch-output
   ```

Open only the escaped offline `review.html` for a summary. The three source captures are inert `.source.txt` files; do not render them as active HTML. The completion receipt is written last. Candidate status remains EDITORIAL_REVIEW_REQUIRED, and publication, answer and device verification are false. The low-level byte transform is not an authoritative entry point. This prototype's target matching recognizes HTML hidden/excluded markup but not computed CSS visibility, and cannot guarantee complete browser rendering or publisher site fidelity.

## Optional inline identifier revision

Use `--operation REPLACE_INLINE_CODE_TOKEN --expected-text OLD_IDENTIFIER` only when the explicit writer proposed text is a single uppercase replacement identifier. The exact old `<code>OLD_IDENTIFIER</code>` must be unique in the entire captured source and directly inside one eligible paragraph in the reviewed heading's parent container. The new mode rejects malformed structure, additional heading scopes, unsupported inline markup, visible-markup ambiguities and duplicate anchors. It changes only the token element and retains sibling markup and preformatted code.
In the existing receipt schema, the historical `paragraph_sha256` field is the SHA-256 of the exact old code element for this operation; it remains the paragraph hash for both legacy operations. Original/marked/clean source files remain inert, and the escaped preview labels the inline token. Existing paragraph operations and their output format are unchanged.
