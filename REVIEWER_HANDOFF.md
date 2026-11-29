# Private reviewer handoff
The CLI recomputes candidate search and any supplied explicit judgment from the original manifest. It exports the selected passage text only when its identity matches the recomputed review, together with its source and anchor, capture/text digests, caller scope, decision, next action, and optional caller version-role review. An unreviewed result exposes no selected passage. This is a private handoff for inspection, not an agreed technical answer.

```sh
python reviewer_handoff.py manifest.json --judgment evidence-judgment.json --version-role-judgment role-judgment.json --format json > new-handoff.json
python reviewer_handoff.py manifest.json --judgment evidence-judgment.json --version-role-judgment role-judgment.json --format html > new-handoff.html
```

Both judgments are optional and independent; absence does not imply review or permission. The role candidate never modifies scope. The HTML has no active external links, scripts or forms, and source text is escaped. Keep output private and use new filenames. A trace binds the generated result; it does not authenticate a source, confirm device behavior, validate semantic entailment, execute a model or approve publication. Do not treat exported handoff receipts as input authority. The stage-specific next action is guidance for a human, not an instruction to execute device changes.
