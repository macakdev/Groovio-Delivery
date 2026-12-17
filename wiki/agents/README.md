# Agents

The plugin uses ten subagents. Each one starts with a fresh context and gets only a short prompt with paths: a context pack, a diff, a draft. It never sees the reasoning of the session that spawned it. That keeps builders cheap, because every call reads the whole context again and a fresh one is small. It also keeps reviewers honest: whoever built something is anchored on its own decisions, and a reviewer that never saw them looks at what you will see. The main session stays the only one that writes the product doc.

| Agent | Spawned by | Does | Writes |
|---|---|---|---|
| [`ship-worker`](ship-worker.md) | The integrator of [`ship-wave`](../skills/ship-wave.md) and `/ship-change all` | Builds one change in its own worktree: one worker proposes, a fresh one applies, verifies and collects evidence. Stops before archive. | Code and artifacts in its worktree, `report.json` in the pack |
| [`ship-reviewer`](ship-reviewer.md) | [`ship-change`](../skills/ship-change.md) and the integrator, for visible or safety-sensitive changes | Checks the brief, the diff and the evidence against each other before archive | `review.json` in the pack |
| [`ba-critic`](ba-critic.md) | [`business-analyst`](../skills/business-analyst.md) | Attacks a business-analysis draft, opens the sources behind its top proposals | `critique.md` in the run folder |
| [`readiness-auditor`](readiness-auditor.md) | [`readiness`](../skills/readiness.md), one per batch of at most five changes | Reads the packs and the code as the builder would: likely gates with a proposed pre-answer, briefs that cannot be checked, missing infrastructure, files two changes share | One JSON file in the readiness run folder |
| [`genesis-market`](genesis-market.md) | [`genesis`](../skills/genesis.md), step 2 (skipped with `--no-market`) | Competitors, prices, table stakes, what the platform gives away, a demand map with graded evidence | `market.md` in the run folder |
| [`genesis-scope`](genesis-scope.md) | [`genesis`](../skills/genesis.md), step 2 | Candidate requirements with checkable criteria and the smallest first phase that delivers the core value | `scope.md` in the run folder |
| [`genesis-architect`](genesis-architect.md) | [`genesis`](../skills/genesis.md), step 2 | Stacks with a recommendation, the first phase's architecture, AD candidates, the skeleton and its check commands, spikes | `architecture.md` in the run folder |
| [`genesis-design`](genesis-design.md) | [`genesis`](../skills/genesis.md), step 2 | Screens as `Screen.State` boards, flows, Design › Principles, which boards must be drawn first | `design.md` in the run folder |
| [`genesis-critic`](genesis-critic.md) | [`genesis`](../skills/genesis.md), step 4 | Attacks the synthesis of the four research files before you see it | `critique.md` in the run folder |
| [`genesis-planner`](genesis-planner.md) | [`genesis`](../skills/genesis.md), step 9 | Slices the first phase, as the doc defines it, into changes with briefs, sizes, dependencies and boards | `plan.json` in the run folder |

See also [How it works](../how-it-works.md) and [Gates and review](../gates-and-review.md).
