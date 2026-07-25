# Semantic Wiki Root Selection Confirmation v8

## Verdict

**Rejected for promotion and retained as research evidence.**

On sixteen new root-creation tasks, the frozen semantic parent scored 9/16 and
the root-only selector scored 10/16. The candidate recorded one paired win, zero
losses, and fifteen unchanged outcomes. It was perfect on the eight prompts
inside its deterministic grammar, but both arms scored only 2/8 on natural
fallback wording. The frozen gate required at least 14/16 and a +2 gain.

| Arm | Overall | In-policy | Fallback | Valid | p50 ms | p95 ms | Calls | Tokens | VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Semantic parent | 9/16 | 7/8 | 2/8 | 16/16 | 2458.5 | 4320 | 40 | 36427 | 6911 |
| Root selector | 10/16 | 8/8 | 2/8 | 16/16 | 2104.5 | 3838 | 42 | 35967 | 6911 |

This confirms that deterministic selection helps when it activates, but the
initial language grammar is too narrow for product promotion. Ordinary action
phrases such as set up, establish, initialize, spin up, prepare, provision, and
build remain a generalized capability gap. Expanding that grammar is a new
mechanism and must receive a new candidate SHA and unseen validation slice.

Artifacts:

- `runs/20260715-133841-semantic-wiki-root-selection-confirmation-v8-semantic-r1-harness-full`
- `runs/20260715-133958-semantic-wiki-root-selection-confirmation-v8-candidate-r1-harness-full`
