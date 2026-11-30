# TargetURI role consistency: bounded development checker

The same StageNow parameter has different documented roles in particular
editions. The [2.5 reference](https://techdocs.zebra.com/stagenow/2-5/csp/file/#target-uri)
associates it with copying to the device. The [5.4](https://techdocs.zebra.com/stagenow/5-4/csp/file/#target-uri)
and [5.22](https://techdocs.zebra.com/stagenow/5-22/csp/file/#target-uri) references
associate it with upload from the device. A global text replacement would
therefore be inappropriate.

The caller supplies a bounded reviewed excerpt projection. The checker
recognizes only the three reviewed version/operation combinations;
unknown or mismatched scope produces no edit candidate. A contradiction
between the remote role and input rule yields a candidate for editorial
review, never a direct modification. A corrected destination-rule sentence
used by the tests is authored synthetic wording, not an official quote.
The model's caller-reviewed annotations are compared using MATCH,
CONFLICT, or UNKNOWN, so an ambiguous recommendation is not a false
definitive answer.

Run the isolated coverage with:

```sh
python -B -m unittest test_direction_review test_capture_review
python -B -O -m unittest test_direction_review test_capture_review
```

The checker is not a general language classifier, a device test, or an
approval mechanism. Hashes bind projections to their input values, not the
publisher or annotator. No private capture, model output, customer data, or
trained model is included. No downstream automatic editing is enabled.
The tests are authored development regression checks, not a held-out
benchmark or evidence of general model accuracy.
