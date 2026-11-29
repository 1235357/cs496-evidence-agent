# Local scope handoff candidate (not an upstream adapter)
Requires CS496 core as of PR13. Build/verify a JSON candidate from trusted local manifest, optionally with reviewed selection. The projection is informational and **not** the framework wire format. The original explicit scope and source status are preserved; legacy DOCUMENT_FACT and UNCERTAIN remain unmapped (unknown). Runtime/planning remain provisional, contradictory role combinations unmapped. Never promote relevance into source applicability, device verification, answer or publication approval. No raw capture text included; exact source bindings refer to local captures. Verification requires the original manifest and judgment, recomputes receipts and compares canonical JSON digest; this is not signature/authenticity verification. Without reviewed selection, the candidate digest covers candidate projection, not all unobserved capture bytes.

```sh
python scope_handoff.py build manifest.json --judgment judgment.json > handoff.json
python scope_handoff.py verify manifest.json --judgment judgment.json --handoff handoff.json
```

Local development replay states: SDK RETRIEVE_OR_CLARIFY, lifecycle DOCUMENTED_PRECONDITION_NOT_MET, scanner selected edition DRAFT_REVIEW_REQUIRED, scanner unknown edition CLARIFY_DOCUMENT_EDITION. 12 focused synthetic tests + 244 core tests passed. Actual upstream acceptance, complete schema mapping and full end-to-end roundtrip NOT_RUN. Do not transfer private case files to a public repository. Generated handoffs may contain case identifiers, caller scope, source URLs, nested results or other sensitive metadata: never publish them by default. Only publish reviewed code/tests/documentation; not any actual generated handoff or capture.
