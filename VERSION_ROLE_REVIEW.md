# Version mention and explicit role review
This local candidate workflow preserves uncertainty before scope/evidence decisions. It is deliberately narrow: DataWedge immediately followed by spaces/tabs, optional version/release/build keyword and one simple numeric token (up to four dot-separated parts, optional +). A bare count can match. Colons, parentheses, line breaks, implicit second mentions and other product names may not match. This is neither a version grammar certification nor a complete extraction algorithm. The span uses zero-based Python Unicode codepoint offsets, end exclusive.

`inspect(question, case_id)` generates the exact question SHA and candidate-list SHA. The reviewer explicitly records the case ID, those digests, `review: CALLER_ASSERTED`, and a list of assignments with `start,end,literal,role`. Supported roles are AFFECTED_REPORTED, PREVIOUS_REPORTED, COMPARISON_REPORTED, DOCUMENT_REFERENCE, PLANNED_TARGET, OTHER_OR_UNCERTAIN. `bind(question, judgment, case_id)` recomputes and requires exact span/literal and digest matches. Duplicate or stale selections and cross-case reuse fail. Unreviewed or uncertain mentions, affected ranges, and competing affected releases block the single affected-release candidate. No projection changes, source applicability, device verification or approvals are performed. The resulting release is only a caller-asserted candidate; do not use it as an automatically selected document edition or confirmed runtime. The normal scope and evidence workflow is separate.

Development observations: a source-repaired case retained the affected release literal, which the same model repeated in its rationale but did not populate in the installed-release field. Candidate retrieval is useful for reviewer inspection, not proof of model improvement. Actual generated role review records may contain confidential identities and data; keep private. The local retrieval view now shows role candidates and exact span highlights before the separate scope review. It warns when caller scope product or installed release disagrees; it does not modify scope. No actual upstream acceptance or device validation established.

Run from the repository root:

```sh
python version_role_review.py inspect manifest.json
# Save a new judgment JSON with case_id, both digests, review=CALLER_ASSERTED, exact spans and roles.
python version_role_review.py bind manifest.json --judgment role-judgment.json
python retrieval_view.py manifest.json --version-role-judgment role-judgment.json > new-review.html
```

The HTML is private and inert (no remote links/scripts/forms). Use a new output filename; existing files may otherwise be overwritten by shell redirection. The role judgment is separate from `--judgment` evidence selection; do not substitute one for the other.

## Guided judgment without copying span JSON
The version panel now numbers detected mentions in their displayed order and labels both trace digests. Inspect the numbered context, then explicitly assign roles:

```sh
python review_version_roles.py manifest.json --question-trace EXACT_QUESTION_SHA256 --mentions-trace EXACT_MENTION_SHA256 --assign 1:AFFECTED_REPORTED --assign 2:COMPARISON_REPORTED --assert-roles > new-role-judgment.json
python version_role_review.py bind manifest.json --judgment new-role-judgment.json
```

The example is not a default role assignment. Select only roles you have actually inspected. The helper reconstructs exact spans/literals from the current manifest and reuses the existing binder. An old list/case or duplicate ordinal fails; partial, uncertain or conflicting assignments retain the binder's unresolved status. This creates only a caller judgment and never changes scope, verifies a device, selects an edition, or grants approval. Use a new filename.

## Local proposal: API context role
`API_CONTEXT_REPORTED` is an explicit caller classification of a requested or discussed API family, not a runtime, an edition selection, or a verified compatibility claim. It cannot create an affected-release candidate. A judgment using the additional role outputs `version-role-review/v2`; existing roles preserve v1 output. Older binders reject the unfamiliar role; clients must not silently map it. Uncertainty and conflicts still block candidates. This proposal is not independently reviewed or merged. No automatic role classification.
