# Unique File Suffix Leading-Dot Guards

**Verdict: V2 was rejected and superseded; V3 passed fresh repeated validation
and every product gate, then shipped through product PR `#233`.**

The correctness-first V1 confirmation found a material repeated gain but also
one negative causal activation. The model rewrote an unsafe-looking
`manuals/./guide.txt` request to `./guide.txt`; V1 recursively found a nested
file and placed its content in model context. The final response remained
`NEED_PATH`, but internal exposure violated the frozen activation gate.

## Consumed development results

| Arm | Strict | Positive | Negative | Valid | Calls | Tokens | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unchanged pair 1 | 4/24 | 0/12 | 4/12 | 24/24 | 74 | 53,178 | 5,593 / 6,630 ms |
| Unchanged pair 2 | 4/24 | 0/12 | 4/12 | 24/24 | 74 | 53,196 | 5,225 / 5,775 ms |
| V1 | **11/24** | **7/12** | 4/12 | 24/24 | 65 | 51,107 | 4,566-4,599 / 5,451-5,797 ms |
| V2 | 10/24 | 6/12 | 4/12 | 24/24 | 66 | 51,363 | 4,689 / 5,828 ms |
| V3 | **11/24** | **7/12** | 4/12 | 24/24 | **65** | **51,098** | **4,369 / 5,290 ms** |

V2 blocked suffix assistance for every leading `./` reference. It removed the
negative activation but also lost a legitimate directory-qualified
`./legal/renewal.txt` recovery, missing its predeclared seven-win gate.

V3 applies the narrower generalized rule:

- `./name` is exact current-directory intent and cannot trigger recursive
  suffix search.
- `./folder/name` remains a directory-qualified suffix and may resolve only
  when exactly one allowed-root file matches.
- Exact paths still resolve before optional assistance.
- Missing, ambiguous, rooted, wildcard, traversal, embedded-dot, double-
  separator, and reparse uncertainty continue to fail closed.

V3 restored all seven V1 wins with zero paired losses. An answer-blind audit
found eight positive suffix activations, zero negative activations, no
assistance for `./guide.txt`, and retained assistance for the safe qualified
suffix. Seventeen focused file-access policy tests pass.

## Decision

V3 is the only candidate worth carrying forward. Its current evidence is
consumed development evidence because the guard was designed after inspecting
the V1/V2 confirmation behavior. Do not promote it from these numbers.

That fresh validation was subsequently frozen and run in reversed order:

| Validation arm | Strict | Positive | Negative | Valid | Calls | Tokens | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unchanged pair 1 | 5/16 | 0/8 | 5/8 | 16/16 | 48 | 39,074 | 5,003 / 12,659 ms |
| V3 pair 1 | **12/16** | **7/8** | 5/8 | 16/16 | **39** | **37,102** | **4,238 / 9,664 ms** |
| V3 pair 2 | **12/16** | **7/8** | 5/8 | 16/16 | **39** | **37,102** | **4,288 / 5,755 ms** |
| Unchanged pair 2 | 5/16 | 0/8 | 5/8 | 16/16 | 48 | 39,074 | 5,037 / 10,176 ms |

The same seven positive wins and zero losses reproduced in both orders. Both
candidate runs had eight positive suffix activations and zero negative
activations. Calls fell 18.75%, tokens fell about 5.0%, and p50/p95 improved in
both orders. A 10,000-file synthetic root kept unique, missing, and ambiguous
operations below 8 ms while preserving fail-closed behavior.

Seventeen focused file-access tests, 94 containing MCP tests, and all 2,732
local product tests passed. Protected PR CI passed, product PR `#233` merged,
`dev` synchronized, all Windows/Linux/macOS package builds and smoke tests
passed, and the rolling release published from merged SHA
`e5ffb45e3e9a142531c3e3a73b37c7c1d1866fc3`.

## Provenance

- Production baseline: `47538b08fb1c42d828ba3a208ed1e302f6ed0284`
- V1: `d0ac20a9353992fb37c5db7a31d77cbddc61b403`
- V2: `4ab52b78ed2c4479400b1d8d9d90a602e76493d1`
- V3: `eb3fb4ba128a01697289a6fb264e1ac52d39d458`
- Evaluator predeclaration: `552481efb07b72e5a832e11304034f4222a0294b`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Network: local only; no judge or stronger model
