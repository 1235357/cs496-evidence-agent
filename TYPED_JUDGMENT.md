# Compose a reviewed prerequisite judgment

After inspecting the exact local ranking, a writer or support engineer can supply compact reviewed rules instead of repeating the same URL, edition, operation, capture and passage identity for every requirement. This is an input convenience, not automatic semantic review, source authenticity or device telemetry.

Prepare a new private JSON file containing only reviewed rules and independently reported state. Example (illustrative, not a claim about a specific product):

```json
{
  "rules": [
    {"source":"original:2","state_key":"installed_release","kind":"VERSION_AT_LEAST","expected":"15.0.90"},
    {"source":"original:2","state_key":"android_major","kind":"INTEGER_AT_LEAST","expected":15}
  ],
  "state":{"android_major":15}
}
```

The source must be a rank you actually inspected and selected. The expected values must be supported by that passage; the tool does not infer them. Reserved product release values are copied only from the separately reviewed scope, not from the document edition. If independently supplied they must match that scope; all other reported facts must be supplied explicitly or remain unknown.

```sh
python typed_judgment.py manifest.json --trace EXACT_RANKING_DIGEST --scope-trace EXACT_SCOPE_DIGEST --select original:2 --rules compact-rules.json --assert-relevance --assert-prerequisites --output new-judgment.json
python case_workbench.py review manifest.json --judgment new-judgment.json --output new-handoff
```

Read the handoff before using the existing API workbench. Both explicit caller assertions are required, both exact traces are recomputed, and only existing explicitly selected rules are accepted. Invalid inputs produce no judgment; the output must be new (exclusive creation); a filesystem interruption can leave a partial file, so do not reuse it. The existing workbench validates all bindings again. This CLI makes no model request, network action, approval, or device verification. It does not guarantee a selected passage actually supports a typed rule. No existing policy or deployment is changed.
