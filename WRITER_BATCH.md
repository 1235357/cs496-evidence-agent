# Offline one-command documentation writer

With a batch of already reviewed evidence manifests, explicitly authorize candidate export for every eligible ordinal:

```sh
python3 writer_batch.py batch.json --all-eligible --output private-delivery
python3 writer_batch.py batch.json --all-eligible --output private-delivery --verify
```

Open `private-delivery/index.html` to see review and export status for every case. The output contains the exact evidence review queue, safe standalone candidate previews and the existing review-bound ZIP files. It preserves invalid and ineligible rows and explicitly reports export failures. A new directory is required. No model call, publication, whole-page authenticity or device test occurs.

The verification command recomputes the complete artifact tree from the original reviewed inputs. The default command also writes and immediately performs this readback. This is reproducible current-input verification, not a signature or authentication of a historical failure. If a transient error no longer reproduces, verification fails; that result is not by itself proof of tampering. An incomplete or inconsistent delivery must not be represented as a completed verified run. Keep private source material and all output local.
