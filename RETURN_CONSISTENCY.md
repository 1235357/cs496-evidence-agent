# Narrow documentation consistency lint

This offline candidate lint compares a reviewed DataWedge API page's direct overview paragraph, direct Return Values assertion, documented result-extra key and result-handling Java example. It currently recognizes the observed wording and exact key/variable pairs for GET_SCANNER_STATUS and GET_ACTIVE_PROFILE only; it is not a general semantic checker. The three structural cues are from one source, not three independent sources or proof of actual behavior.

```sh
python return_consistency.py manifest.json --judgment reviewed-judgment.json --output new-lint.json
```

Include separately selected overview, Return Values and result-handling example sections in the same exact versioned capture. The CLI recomputes the reviewed handoff from original inputs. Where an optional role judgment exists, supply it consistently. This lint requires a reviewed document fact and no scope mismatch. It compares only direct visible-markup paragraphs before the next heading and exact bounded tokenized Java-like read assignment cue; comments, quoted assignment text, marked ancestry, missing/mixed/qualified wording, unrecognized result keys, missing reviewed roles and ambiguous evidence fail conservatively. Computed CSS visibility, arbitrary Java semantics and actual execution are not checked.

- `CANDIDATE_INTERNAL_RETURN_DESCRIPTION_CONTRADICTION`: the overview, result key and example consumption agree on a recognized meaning, while the exact return prose independently asserts another recognized meaning.
- `NO_CONTRADICTION_DETECTED`: those narrowly recognized cues agree. This does not certify a page or example.
- `INSUFFICIENT_OR_AMBIGUOUS`: no candidate decision. This is not a claim of no defect.

The receipt includes exact capture and selection bindings, source anchors, node and text digests and the identified cue. It does not call a model, change the source, authenticate the publisher, verify runtime behavior or approve a revision. Review the precise source and candidate with an editor. Use a trusted input directory and exclusive new output path. No raw public forum material or captured vendor pages are distributed with this code; tests use authored controls.
