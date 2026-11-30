# Evidence-bound callback editorial review

The diagnostic is tied to a freshly rebuilt reviewed handoff for DataWedge DOCUMENT_FACT, an explicit `GET_ACTIVE_PROFILE callback result source` or `GET_SCANNER_STATUS callback result source` operation, exact edition URL/section, one original caller-reviewed passage, capture hash and registry blob, and exact result key. Only a unique direct PRE under the selected section is analyzed. Unsupported shape or other result key stops at REVIEW_REQUIRED; no conflict or correction is inferred. The caller must verify the enclosing Java binding, because a custom method can share the getter name.

```sh
python callback_review_handoff.py manifest.json --judgment judgment.json --output private-callback-review.json
python callback_review_handoff.py manifest.json --judgment judgment.json --output private-callback-review.json --verify
```

Verification reopens original local manifest and evidence and recomputes the exact receipt. This is current-input integrity, not a cryptographic signature, publisher authentication, reviewer identity or historical attestation. The private output contains reviewed code when recognized, its node hash and selected evidence binding; do not commit it. The CLI does not invoke the model, modify documents, approve a correction or publish. It is a separate specialized evidence-review entry point, not automatically routed by the main API planner yet.
