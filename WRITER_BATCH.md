# Offline one-command documentation writer

With a batch of already reviewed evidence manifests, explicitly authorize candidate export for every eligible ordinal:

```sh
python3 writer_batch.py batch.json --all-eligible --output private-delivery
python3 writer_batch.py batch.json --all-eligible --output private-delivery --verify
```

Open `private-delivery/index.html` to see review and export status for every case. The output contains the exact evidence review queue, safe standalone candidate previews and the existing review-bound ZIP files. It preserves invalid and ineligible rows and explicitly reports export failures. A new directory is required. No model call, publication, whole-page authenticity or device test occurs.

The verification command recomputes the complete artifact tree from the original reviewed inputs. The default command also writes and immediately performs this readback. This is reproducible current-input verification, not a signature or authentication of a historical failure. If a transient error no longer reproduces, verification fails; that result is not by itself proof of tampering. An incomplete or inconsistent delivery must not be represented as a completed verified run. Keep private source material and all output local.

Schema v2 adds the reviewed product and document edition, per-case evidence link, and candidate target-section identity taken from the verified patch receipt. A target cell links to the local candidate review, not the official live page. Unknown or ineligible cases have no invented target. Recompute prior v1 outputs with the corresponding old code; v2 byte verification intentionally does not accept v1. The table uses native row/column headers, a keyboard-focusable horizontal scrolling region, and sticky headings; computed rendering, screen-reader behavior and field performance still require a real browser run.

For the recognized Target URI candidate, matching is limited to the reviewed heading, its containing markup scope and the next heading boundary; the same wording in distinct sections is not a global replacement target. The marked candidate preview has an explicit fragment anchor and links to original and clean candidate views. This is a local fragment-based review, not full browser-rendered or vendor-site mirroring.
