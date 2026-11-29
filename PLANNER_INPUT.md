# Offline upstream planner input
This narrow adapter recomputes local scope and any explicit evidence judgment from the original manifest. For caller-reviewed unresolved runtime/planning cases only, it constructs an inert JSON input for the Zebra evidence-framework deterministic planner (tested against upstream commit 29c75f27a91aa74deb67be6be138311a9fbd0a4c). It is a local handoff, not a deployed integration or a model run.

```sh
python planner_input.py manifest.json --judgment judgment.json --source-url https://techdocs.zebra.com/datawedge/8-1/guide/licensing/ > new-private-input.json
```

The judgment is optional; if present it must be a valid object. Choose one or two exact official source URLs explicitly. Empty lists are rejected because the upstream planner otherwise uses its topic router. Reported runtime release and document edition remain separate. Planning target release alone is insufficient to assert a complete target configuration. Document facts, uncertain intent, conflicts and other local states are not supported by this adapter. A successful export does not validate source applicability, and upstream clarification is expected. Never pass the output to a live model or publish it by default. It can contain case identifiers and question text. No write to the source manifest is performed.

## Private offline replay receipt

With a separately obtained, trusted upstream checkout at the pinned revision, run:

```sh
python planner_replay.py manifest.json --upstream-dir /path/to/upstream/classroom --source-url https://techdocs.zebra.com/datawedge/8-1/guide/licensing/ --output NEW_PRIVATE_DIRECTORY
```

The runner binds both upstream JavaScript files by SHA-256, runs the deterministic planner in a temporary directory, verifies its response identity, source selection and exact clarification questions, and writes input/output and COMPLETE.json using the private workbench convention. It records source manifest, registry, capture and optional evidence judgment hashes. Exact selected URL matches are marked locally captured; unmatched URLs are not captured. Neither is an applicability or authenticity judgment. No device, model, network retrieval or publication is performed. A missing or inconsistent receipt is not a completed replay. Keep the bundle private.
