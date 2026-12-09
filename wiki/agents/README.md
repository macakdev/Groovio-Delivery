# Agents

The plugin uses three subagents. Each one starts with a fresh context and gets only a short prompt with paths: a context pack, a diff, a draft. It never sees the reasoning of the session that spawned it. That keeps builders cheap, because every call reads the whole context again and a fresh one is small. It also keeps reviewers honest: whoever built something is anchored on its own decisions, and a reviewer that never saw them looks at what you will see. The main session stays the only one that writes the product doc.

| Agent | Spawned by | Does | Writes |
|---|---|---|---|
| [`ship-worker`](ship-worker.md) | The integrator of [`ship-wave`](../skills/ship-wave.md) and `/ship-change all` | Builds one change in its own worktree: one worker proposes, a fresh one applies, verifies and collects evidence. Stops before archive. | Code and artifacts in its worktree, `report.json` in the pack |
| [`ship-reviewer`](ship-reviewer.md) | [`ship-change`](../skills/ship-change.md) and the integrator, for visible or safety-sensitive changes | Checks the brief, the diff and the evidence against each other before archive | `review.json` in the pack |
| [`ba-critic`](ba-critic.md) | [`business-analyst`](../skills/business-analyst.md) | Attacks a business-analysis draft, opens the sources behind its top proposals | `critique.md` in the run folder |

See also [How it works](../how-it-works.md) and [Gates and review](../gates-and-review.md).
