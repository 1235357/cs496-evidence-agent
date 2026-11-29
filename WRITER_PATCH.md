# Review-bound paragraph revision

This offline workflow turns one explicitly reviewed writer candidate into exact, reversible paragraph revisions. It supports only plain-text paragraph replacement or insertion after a unique plain-text paragraph within a visible, reviewed article section. It stops at the next visible heading; this is intentionally narrower than retrieval. It does not publish, execute document content, or establish semantic correctness.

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
