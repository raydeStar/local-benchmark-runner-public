# Structured-output headroom v1

## Verdict

**Invalid diagnostic design; no product conclusion.** The unconstrained and
one-repair arms were 0/10 schema-valid while provider-constrained decoding was
10/10 valid and 7/10 semantically exact. That apparent gain is not accepted.

All unconstrained responses copied the literal JSON-Schema envelope
(`properties`, `required`, and `additionalProperties`) or a malformed variant
instead of returning the requested record. Because the same literal schema was
embedded in the prompt, the comparison measured a schema-echo failure that is
not representative of an ordinary product response contract.

The run is retained as invalid infrastructure evidence. It did not touch Sir
Thaddeus production code, use benchmark answers in runtime, consume a holdout,
or authorize a product candidate. Version 2 is a new predeclared diagnostic:
the tasks and semantic scorer remain frozen, while both arms receive the same
natural-language field contract and only the constrained arm receives the
provider-native schema.

Artifact: `runs/structured-output-headroom-v1/lfm-1.2b-r1.json`  
SHA-256: `aca323bf680761eb4cd9ed44776f77e7efbca99cfea7c9ee6f7293f6ff283105`

