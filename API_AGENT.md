# API-backed evidence draft workflow
The same version-sensitive structured intake can use an explicitly operator-configured OpenAI-compatible endpoint. Run the process inside the already-authorized network. This software does not create tunnels, expose internal services, discover credentials, forward requests, or execute model-proposed tools. Use only data permitted for the chosen provider.

The local input is an object with question, evidence (caller-reviewed text with [S1] labels), and bindings (label to official Zebra TechDocs HTTPS URL). The program validates that mapping before the single HTTP request; the response must have the configured model identity, one assistant message, no tool calls, and a bounded response. It maps complete responses into the existing candidate contract and binds source labels to URLs. A provider error, exact configured credential echo, malformed or truncated output cannot approve an answer. The reported model name is a provider assertion, not checkpoint verification. The configured socket timeout is not an absolute wall-clock deadline. Do not automatically replay an unknown transport outcome.

Example, using an approved locally reachable provider and an unused output file:
```sh
python api_agent.py selected-input.json --base-url http://127.0.0.1:8000/v1 --model local-model --output candidate-receipt.json
```
A non-loopback plaintext endpoint requires explicit operator opt-in, only in an authorized environment. Do not send credentials over such an endpoint; use a TLS provider for credentialed requests. Set EVIDENCE_AGENT_API_KEY in the process environment only where appropriate. Exact-token detection is not a general secret scanner. Do not store keys, private inputs, or raw model outputs in the public repository. Without a credential the request sends no authorization header.

This is the draft stage, not full autonomous review or publication. A human-authorized evidence/claim assessment is still required. The implementation never infers the customer's version or certifies source authenticity, technical correctness or device behavior.
