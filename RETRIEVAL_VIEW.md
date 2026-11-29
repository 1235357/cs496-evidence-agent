# Offline retrieval reviewer view

Generate a static, human-readable review workbench directly from the same local manifest as the retrieval CLI:

```sh
python retrieval_view.py work/manifest.json > work/search-review.html
python retrieval_view.py work/manifest.json --judgment work/judgment.json > work/reviewed-decision.html
```

Use a shell that preserves UTF-8 stdout (e.g. Bash or `cmd.exe` on Windows). An older PowerShell redirection can change output encoding. Open the generated HTML locally. It has no script, remote resources, active links, forms or editing operations. Source URLs are text so a reviewer can independently navigate to a trusted official page. It does not read old result JSON as authority: it computes candidate lists and, if a judgment is supplied, recomputes the exact selected evidence against the same manifest in memory. Missing or stale judgments do not produce reviewed HTML. Both original and expanded rankings retain the exact lane, rank, selected identity, normalized excerpt, hashes and boundary. Review status is caller-asserted, never an approved answer, semantic verification or publication permission.

The selection template is intentionally empty. Copy an exact candidate selection item only after reviewing its evidence; the normal explicit JSON judgment workflow remains unchanged. The output may include the question and entire normalized candidate excerpts from your local documents. Keep it privately within the approved audience. Do not commit customer captures, confidential questions, private review judgments or generated HTML to a public repository. Browser visual/accessibility validation and real user adoption are separate from these tests.

The caller scope section shows exact reviewed intent, product, operation, document edition and distinct installed/target releases, together with the scope digest and full caller record (including any mapping). Missing values remain unknown; no review is inferred from the model prediction. Selection items remain unreviewed templates even when a separate judgment selected an exact identity.

The view also distinguishes the recorded advisory model intent/revision from caller review and shows agreement or disagreement. Next actions are conservative static explanations of deterministic statuses; prerequisite and claim summaries reflect only existing caller-asserted bindings, never device telemetry or newly inferred claims.
