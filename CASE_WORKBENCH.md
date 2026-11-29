# Local evidence workbench
This thin local CLI wraps the existing review authorities. It does not collect sources, execute a model, act on a device, approve a claim, or publish anything. Use existing manifest and captured source files in a trusted local directory; do not render raw source captures as HTML. Generated output may contain private questions/excerpts; keep it private.

```sh
python case_workbench.py inspect manifest.json --output new-inspection
# Read new-inspection/review.html. Resolve missing scope first if no selection template.
# Prepare a separate explicit judgment using review_selection.py or by filling a new file.
# Optionally use review_version_roles.py to review numeric version mentions separately.
python case_workbench.py review manifest.json --judgment new-evidence-judgment.json --version-role-judgment new-role-judgment.json --output new-handoff
```

`--version-role-judgment` is optional. A template is not a valid completed judgment. The second invocation recomputes the original input; selection and role must still bind to the exact original traces. It does not consume exported receipts as authority. The final output is still a pending or reviewed *candidate* (see status), never approval. Each directory must be new. All contents are prepared and bounded before directory creation; members use exclusive create, and `COMPLETE.json` is written last. On interruption or write failure, a partial directory is possible; do not reuse or trust it. Check that the completion JSON parses, every listed file exists with exact length/digest, and there are no unexpected members. The manifest digest is from the bytes actually parsed; capture digests are from bytes actually loaded, registry and any explicitly supplied judgment digests are from parsed canonical JSON. These bind local inputs, not source authenticity. Treat the destination parent as trusted and do not concurrently change it. No external write or network action.
