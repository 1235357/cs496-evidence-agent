# Archived source catalog discovery

This optional command searches an existing, caller-pinned public TechDocs
capture **catalog**. It does not request URLs, open raw capture bodies, confirm
publisher authenticity or authorize technical evidence. It is not a full-text
search, a crawler, or a finalized answer.

```sh
python catalog_discovery.py /approved/private/public-docs-index.jsonl \
   --sha256 <exact-catalog-sha256> --query "get scanner status" \
   --product datawedge --version 15.0 --limit 3 \
   --target-url https://techdocs.zebra.com/datawedge/15-0/guide/api/getscannerstatus/
```

The metadata schema describes the existing archive's successful captures,
failed navigation/capture and policy-refusal rows. The command checks the raw
digest, bounds, known statuses, strict official HTTPS paths and raw file
identifier syntax. The command does not open the returned path. Captures with
redirected or ambiguous identities are excluded from the candidate lanes,
and refusal records are never retried. Exact version requires caller-supplied
product and version; absence of a version does not imply latest. Trailing
slashes alone are normalized; path case and editions remain distinct.

Lexical ranking uses title and URL path only; exact-edition results may still
be unrelated operations. A separate optional exact URL lookup reports index
presence or absence, not whether the current official page exists. Latest
aliases and other/unversioned pages are retained in distinct discovery lanes
and are never an exact-edition substitute. The output binds the catalog and
query digests, caller scope, line IDs, pre-limit counts, excluded reasons and
read-only status. Every result is flagged `source_eligible=false`.

To use a discovered candidate as evidence, separately obtain an authorized
exact-version capture, pin its content bytes, inspect the correct section and
validate the operation and applicability. Use the existing reviewed retrieval
and support workflow for that stage. Do not move forum replies, external
customer tickets, internal meetings, or raw archives into this public code
repository.

## Development evidence

A real historical public TechDocs catalog was read in a private work directory:
731 distinct requested addresses, including 690 captured-unclassified entries,
39 navigation/capture failures, and 2 policy-refusal stops. The index contained
no exact requested or final URL for the versioned Scanner Status 15.0 page;
the corresponding latest-alias entry was available as metadata only. This
does not establish that the official exact edition is unavailable. No raw page
bodies or network requests were made by the command. All 12 initial regression
tests were run in both standard and optimized Python.
