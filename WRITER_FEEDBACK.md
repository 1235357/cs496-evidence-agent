# Offline technical-writer feedback

Candidate generation is not customer acceptance. Record a disposition concerning a specific reviewed candidate without modifying the original bundle:

```sh
python writer_feedback.py batch.json private-delivery feedback-01.json \
  --ordinal 2 --decision REQUEST_CHANGES --reviewer "local reviewer" \
  --rationale "Clarify which operation this applies to" --reviewed-at 2026-11-30T12:00:00-06:00
python writer_feedback.py batch.json private-delivery feedback-01.json --verify
```

Supported decisions are REVIEW_ACCEPTABLE, REQUEST_CHANGES and REJECTED. No receipt means pending; a row without an eligible candidate cannot receive patch feedback. Every receipt binds the recomputed batch, case, handoff trace, exact ZIP digest and source section. Write outside the original delivery, to a fresh file; prior receipts are not overwritten. The command performs full writer-batch verification and separate receipt readback. Preserve separate receipts for subsequent assessments, including changed opinions; do not collapse them into a single latest state.

The reviewer name, reason and timestamp are caller assertions, not authenticated identity, customer authorization or proof of review duration. This is a private engineering artifact; never place actual reviewer feedback in the public repository. It does not confer permission to publish, call models, test devices, or sign evidence. No signatures or tamper-proof historical ledger are claimed. It verifies the current inputs and the exact receipt fields, not the truth of reviewer assertions.
