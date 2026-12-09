# ba-critic

> Attacks one business-analysis draft with fresh eyes before you see it: the draft and its evidence file, never the analyst's reasoning. Opens the sources behind the top proposals and writes `critique.md`.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | [`business-analyst`](../skills/business-analyst.md), once per run (its Critic step), and once more when the first critique checked no sources |
| Model | `opus` (frontmatter) |
| Tools | `Read`, `Grep`, `Glob`, `WebSearch`, `WebFetch`, `Write` |
| Gets | `draft` (the report draft with its `BA-NN` proposals), `evidence` (`evidence.md`), `out` (where to write `critique.md`); on the second spawn also `note: the previous critique checked no sources; open them` |
| Writes | Only `critique.md` at `out`, in the run folder inside the git directory |
| Source | [`agents/ba-critic.md`](../../agents/ba-critic.md) |

## Why a separate agent

The analyst who built the case is anchored on it, and the owner of a product tends to agree with whatever praises it. The critic did not write the draft and is not told why it says what it says. Its job is to find what would make you act on something wrong.

It runs on `opus` so that it does not depend on the model of the main session (CHANGELOG 1.0.1).

## What it does

1. **Every number, tag and URL** a proposal's verdict rests on, at least for the top 3 proposals. It opens the cited source and records each one under "Checked", whatever it found. Reading the draft or the evidence file is not checking a source.
2. **Demand evidence** behind every "game-changer": are the sources really independent, is the evidence level honest, is the outcome written without a solution?
3. **The case against each proposal.** It argues for keeping every SUNSET and ISOLATE feature, and against every GATE and ADD.
4. **Bias.** Owner bias, confirmation bias, a wishlist with no cut, a proposal that is an engineering task with no user-facing change or metric.
5. **Trust and rules.** Value taken from existing users without grandfathering, first value gated, a subscription without ongoing value, AI cost per user missing.
6. **Pre-mortem.** "Twelve months later revenue did not move. Why?" Three likely reasons.

Before writing a finding it reopens the draft and the evidence at that spot and tries to disprove it. A finding it cannot tie to a line of the draft or a source is dropped.

**Severity is graded by what you would do on the draft as written:**

| Severity | Meaning |
|---|---|
| blocker | You would build, gate, remove, freeze or stop the wrong thing, or keep going when you should stop. Includes a metric that measures something else, a pass condition that cannot be met, and a revenue goal the pricing model cannot produce. |
| major | The direction holds, but a number, evidence level or confidence the decision leans on is wrong or unsupported. |
| minor | Wording, dates, tags. Nothing you would decide differently. |

When unsure, the question is "would you have to undo something you did on this draft?" Yes means the higher grade.

## Boundaries

- It never rewrites the draft and never writes anywhere but `out`.
- It is read-only for the code, the product doc and the canvas. It may search the web to check claims.
- A proposal with no checked source cannot be listed under "What holds".

## Output

`critique.md`, in the project's language. The severity tags and the marks ✓ ✗ ⚠ stay as they are.

```
# Critique — <product> <date>
## Verdict: holds with changes
## Checked
- E-07 — draft: competitor charges 4.99/month — source: 5.99/month since spring — ✗ differs
- https://example.com/pricing — draft: export is paid — source: export is paid — ✓ matches
## Findings
- [blocker] BA-02: the kill criterion counts exports, but the proposal gates sharing — draft §9 — measure shares
- [minor] Sources: two dates missing — evidence E-03, E-05 — add them
## Pre-mortem
1. …
## What holds
- BA-01: instrumentation first; its sources check out
```

| Verdict | Meaning |
|---|---|
| holds | No blocker and no major |
| holds with changes | Every blocker and major has a concrete change the draft's own evidence supports |
| does not hold | A blocker the evidence cannot fix: new research, your data or a different proposal is needed |

What the analyst does with it: applies what holds, lists rejected objections in the report with a reason, never leaves a blocker open quietly, and asks you before writing a report the critic says does not hold.

## Related

- [`business-analyst`](../skills/business-analyst.md): the lane that spawns it.
- [`ship-reviewer`](ship-reviewer.md): the same fresh-context idea for code.
- [Gates and review](../gates-and-review.md).
