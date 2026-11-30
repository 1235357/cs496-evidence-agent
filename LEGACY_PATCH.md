# Legacy reference candidate export

The narrow D4 rule can produce a source-bound, reversible three-state revision candidate without inference or publication. The source must be the exact visible list item in a reviewed same-edition notes capture. The destination must be the rule's corresponding reviewed setup guidance. Changes elsewhere in the source are not allowed by the patch itself.

Generate a fresh private ZIP:
```sh
python legacy_patch.py manifest.json --judgment judgment.json --output candidate.zip
```
Recompute the candidate from the same input before trusting the ZIP:
```sh
python legacy_patch.py manifest.json --judgment judgment.json --output candidate.zip --verify
```
If an explicit version-role judgment was used, pass it in both commands. Open only the escaped `review.html`; raw/marked/clean captures are inert text. The receipt binds the reviewed handoff, lint, exact original, output digests and location. No full-page fidelity, source authenticity, HTTP availability, device execution or publication is asserted.
