# Reviewed evidence to live model candidate
This local workflow recomputes the original manifest, retrieval ranking, reviewed passage selection and scope. It calls the configured model API exactly once **only** when the existing support workflow reaches DRAFT_REVIEW_REQUIRED with no conflicting reported version, no existing draft, and explicit prerequisite review. Other cases produce a useful stopped handoff instead of generating unsupported advice.

Use the same original manifest and separate caller judgments as case_workbench.py. Run inside the approved provider network:
```sh
python api_workbench.py original-manifest.json --judgment reviewed-judgment.json --base-url http://127.0.0.1:8000/v1 --model local-model --output unused-run-directory
```
Open review.html locally. The original pre-inference handoff, exact section-label mapping, model candidate receipt and bound alignment are separate artifacts. No source is automatically approved, no device action or external publication occurs, and no model-generated tools run. A candidate still needs semantic review. If blocked, no model request is made.

STARTED.json is an exclusive reservation written after validation and before model execution; it binds the precise selected payload and provider configuration digest without secrets. COMPLETE.json is written last and binds each file plus the reservation. Do not retry a run because a receipt is missing or failed. Inspect the original run, especially unknown provider transport outcomes. The Python verify(directory) helper checks bundle integrity, deterministic correspondence between the structured records and rendered review pages, not provider/source authenticity or claim truth. Keep all output private. 
