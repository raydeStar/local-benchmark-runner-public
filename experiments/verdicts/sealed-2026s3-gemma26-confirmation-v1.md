# Gemma 4 26B-A4B harness confirmation

**Verdict: supported.** The unchanged Sir Thaddeus full harness produced a
large, repeatable improvement over the identical production prompt without
tools on the frozen `sealed-2026s3` bank.

| Arm | Repeat 1 | Repeat 2 |
| --- | ---: | ---: |
| Raw | 5/25 families; 23/100 cases | 5/25; 23/100 |
| Production prompt, no tools | 0/25; 5/100 | 0/25; 8/100 |
| Same prompt, direct tools | 6/25; 43/100 | 7/25; 46/100 |
| Full harness | 10/25; 56/100 | 10/25; 56/100 |

Against the primary no-tools control, full harness produced 10 family wins,
zero losses, and 15 ties in each repeat: a +40-point strict-family delta,
bootstrap 95% CI +20 to +60, exact paired sign p=0.001953125.

The full-harness case pass/fail agreement was 94/100 across repeats, while all
25 strict family outcomes agreed. Byte-exact output agreement was 69/100, so
the outcome reproduced more strongly than the generated wording.

The host restarted after repeat 1 had completed all four 100-case artifacts.
The first repeat-2 process printed its plan but created no scored run directory.
It was excluded without salvaging partial work. After reboot, the exact model
was reloaded alone, all four non-bank sentinels passed, and repeat 2 restarted
from case 1. Both accepted grids have zero runtime errors and zero stderr.

This confirms harness capability for this fixed model and configuration. It
does not claim that the harness changed Gemma's closed-book model capacity.
