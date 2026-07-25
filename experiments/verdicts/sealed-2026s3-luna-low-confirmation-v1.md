# Luna low-reasoning harness confirmation

**Verdict: supported, with substantial hosted-model variability.** With
`gpt-5.6-luna` fixed at low reasoning effort, the unchanged Sir Thaddeus full
harness beat the identical production prompt without tools in both repeats.
The family-level effect was statistically clear in repeat 1 but not repeat 2.

| Arm | Repeat 1 | Repeat 2 |
| --- | ---: | ---: |
| Raw | 4/25 families; 22/100 cases | 4/25; 21/100 |
| Production prompt, no tools | 5/25; 24/100 | 5/25; 23/100 |
| Same prompt, direct tools | 9/25; 55/100 | 9/25; 58/100 |
| Full harness | 12/25; 66/100 | 9/25; 58/100 |

Against no-tools, full harness produced 7 wins, zero losses, and 18 ties in
repeat 1: +28 family points, bootstrap 95% CI +12 to +48, paired sign
p=0.015625. Repeat 2 produced 4 wins, zero losses, and 21 ties: +16 points,
bootstrap 95% CI +4 to +32, paired sign p=0.125.

All 100 full-harness cases proved full production composition and nonzero
provider telemetry in each repeat. Repeat 1 recorded 379 provider calls and
1,926.7 seconds of provider time; repeat 2 recorded 373 calls and 2,078.2
seconds. There were no runtime errors and both stderr logs were empty.

Luna remained nondeterministic: full-harness pass/fail agreement was 82/100,
strict-family agreement was 22/25, and byte-exact output agreement was 36/100.
This is why the honest verdict is positive but variable rather than an exact
replication.

The low-effort full-harness case-latency mean across repeats was approximately
3,174 seconds per 100 cases, versus approximately 3,855 seconds historically
at high effort, an estimated 17.6% reduction. Average full-harness completion
was 62/100 at low effort versus 60/100 historically at high effort; average
strict-family completion was 10.5/25 for both. This high-versus-low comparison
is descriptive because it crosses execution waves.

This evidence supports harness capability for fixed Luna-low. It does not claim
that the harness changed Luna's closed-book capacity, nor that low reasoning is
universally equivalent to high reasoning.
