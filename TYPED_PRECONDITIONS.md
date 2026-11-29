# Reviewed typed prerequisites

Use `CHECK_TYPED_RULES` in the existing evidence judgment's `preconditions` object when a selected official passage documents numerical minimum releases, integer platform minima, or exact hardware/component labels. This mode does not discover rules automatically and never treats a document edition as an installed version.

Each requirement carries the existing `product`, `version` (document edition), `operation`, `url`, `excerpt_sha256`, and `review: CALLER_REVIEW_ASSERTED` fields, plus a unique `state_key`, `kind`, and `expected`. Supported kinds are `VERSION_AT_LEAST` (bounded dotted numeric components with exact width), `INTEGER_AT_LEAST` (positive integers, not booleans), and `EXACT_LABEL` (exact nonempty strings). Use the corresponding `state` entry for the reported value, or omit it / use null for unknown. Version strings of different widths produce unknown rather than silently padding components. Malformed or suffixed versions require review and are rejected, not normalized. Only one rule per state key is supported.

Reserved state keys `installed_release` and `target_release` must use a numeric-version rule and match the separately reviewed task scope exactly, including unknown. Do not use a component-specific key as a substitute for product release. Other state keys are explicitly caller-reported component facts. No rule or observations are independent device telemetry.

The surrounding judgment uses the existing fields:

```json
{
  "mode": "CHECK_TYPED_RULES",
  "review": "CALLER_ASSERTED",
  "requirements": [],
  "state": {}
}
```

The empty rule set intentionally routes to retrieval of a reviewed rule, not approval. Populate requirements only after reviewing the exact selected passage and scope. `case_workbench.py` and `api_workbench.py` recompute selected evidence and stop before inference if any asserted requirement is unmet or unknown. When all are satisfied, the remaining gates still apply. The model receives the exact caller-reviewed typed comparisons; satisfaction is not proof of device behavior, answer correctness, or permission to deploy.

This is a conservative candidate workflow. Standard existing `CHECK_RULES` and document-fact applicability modes remain separate; the new mode does not automatically combine boolean and typed rules. Review all required conditions explicitly before making applicability claims. No new client data or model outputs are included.
