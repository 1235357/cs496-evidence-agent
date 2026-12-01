# Stateless draft service adapter (development candidate)

This adapter is intended for a host application that already authenticates and
authorizes callers and enforces request rate and size limits. It implements no
listener, tunnel, user authentication, new permissions, or deployed endpoint.
The caller cannot choose the provider or supply a credential in the request;
those are bound by trusted host configuration.

The request is the same source-bound question/evidence/bindings object used by
the extension. The adapter returns a reduced browser receipt, with a declared
projection marker and a backend trace digest. Neither is an authenticated
signature or proof of source truth. The response omits provider raw content and
configuration. The original independent local response contract remains in
force, and no output is approved. Provider rejection, refusal/filter and
ambiguous transport outcomes remain visible; no automatic retry occurs.

The `--structured-json-schema` option is explicit and off by default in the
single request and workbench CLIs. It sends a JSON Schema request to a
compatible provider; the provider may reject or ignore it. The local validation
gate is always applied. Do not treat structured output as semantic correctness,
verified provider support, or a model quality result.

Run `python -B -m unittest discover` on the exact source tree. The new tests
cover authored mock provider fixtures, structured option propagation,
preflight/unknown outcome separation, refusal handling and reduced receipts.
They are not real hosted API or Chrome tests. An approved HTTPS host, scoped
authentication and customer data policy plus browser integration are required
before deployment.

This schema profile follows the vLLM OpenAI-compatible request convention, not
a universal OpenAI Structured Outputs guarantee. Some providers support only a
subset of JSON Schema, and reasoning parser or template behavior can affect
which tokens are constrained. Check the deployed provider's official version,
backend and model configuration in an approved environment. Keep the default
off and never automatically fall back after provider rejection.

To isolate a schema constraint in experiments, the opt-in changes the request's
response_format only; the system/user messages and token budget are unchanged.
Prompt strategy must be a separate experimental factor. Record refused,
truncated and invalid outcomes in the denominator.

The optional schema profile v2 omits provider-side uniqueItems because a real authorized compatible grammar backend rejected the prior key with HTTP 400 (unsupported keyword). The independent local validator still rejects duplicate source labels and duplicate fields; the enum, maximum source count, required fields and object restriction remain. A new provider config digest distinguishes this opt-in profile. It does not alter baseline requests or trigger a retry. One subsequent separate authorized development request using the modified schema completed and passed the local format/source-binding gate. This is one exposed public development case, not independent holdout evidence, general provider compatibility, semantic approval, or a speed/cost comparison. No automatic fallback or replay occurred.
