# ship

> The protocol behind every wave: who does what (one integrator, workers, a reviewer), how large a wave may be, which model a worker gets, the budget check, integration one change at a time, gates relayed to you, and resuming workers after a restart.

| | |
|---|---|
| Kind | Reference skill |
| Start | None. You never type it. [`ship-wave`](ship-wave.md) and `ship-change all` load it before they run. |
| Starts on its own | No. It is not user-invocable; it is loaded by those two lanes. |
| Reads | The product doc (through the snapshot), the router mirror, context packs, `report.json` and `review.json` of each change |
| Writes | Through the integrator only: the doc (claim, gate state, doc push), worktrees and packs under `.claude/`, change branches, archives, fast-forwards of the base branch |
| Source | [`skills/ship/SKILL.md`](../../skills/ship/SKILL.md) |

## What it is for

A plain `ship-change <id>` builds one change inline and does not use this skill. Everything else (`ship-change all` and `ship-wave`) follows it. It splits the work so that what may run side by side does, and what must not, never does.

## Roles

| Role | Runs where | Does | Never |
|---|---|---|---|
| Integrator (your main session) | The main checkout, on `ship.base` | Routes, claims, builds packs and worktrees, spawns workers, relays gates, integrates one change at a time, cleans up | Writes code for a change |
| Worker ([`ship-worker`](../agents/ship-worker.md)) | Its own worktree, on `change/<id>` | Proposes, self-checks, applies, verifies, collects evidence, all from the pack | Touches the doc, the canvas, `CLAUDE.md`, the main checkout or other worktrees; switches branch, merges, pushes, archives |
| Reviewer ([`ship-reviewer`](../agents/ship-reviewer.md)) | Reads the worktree | For a visible or safety-sensitive change: the brief, the diff and the evidence against each other, a verdict in `review.json` | Edits anything but `review.json`; reads the builder's reasoning |

The doc, the canvas, the sync state, `CLAUDE.md` and focus-taking UI tests each allow one writer at a time, so only the integrator writes them. [`worktree-gate.py`](../scripts/worktree-gate.md) keeps a worker's writes, `cd` and git inside its worktree and pack.

## What it governs

- **Wave size.** N is `--parallel N`, else `ship.parallel` (default 2), and never more than `ship.parallel`: it is a ceiling, not a default your words override. "All" or "everything" means every ready change, N at a time.
- **The first change goes alone.** In a project's first wave, and whenever the last shipped change is more than a week old, one change is integrated and shown to you before the rest are spawned.
- **A ceiling on unseen work.** When the open `review` and `verify` Inbox rows reach `ship.review_limit` (default 8), no new change starts. Running workers finish; you are offered [`decide`](decide.md) and [`verify`](verify.md).
- **Packs before claims.** Every pack is built first, so nothing is claimed that cannot be built. A missing brief, an undrawn board or a decision that is only proposed takes the change out of the wave.
- **Two workers per change.** The first proposes, passes the self-check and stops at `proposed`. A fresh one, started with `resume: apply`, builds from the brief and the artifacts. This keeps the context of the apply run small: see [Cost](../cost.md).
- **Answers given up front.** [`readiness.py`](../scripts/readiness.md) `check` returns what [`readiness`](readiness.md) recorded with you for these changes: the focus answer (now, later, skip) and a 5-hour cap for the wave (the same rolling amount as `ship.budget`, which it replaces for this wave). They are used instead of asking again, as long as the changes' briefs and Tracker rows are unchanged and the record is under 7 days old; otherwise the questions are asked as usual and `/readiness` is mentioned once. A brief that already says "V3 after archive" answers the verification question too.
- **Forecasts frozen at the claim.** Right after the claim commit, `forecast.py estimate <ids> --freeze` writes each change's `forecast.json` into its pack, once. See [Cost](../cost.md).
- **Worker models.** The router decides: [`forecast.py`](../scripts/forecast.md) `model <id>`. The Tracker's `Model` cell when you filled it (`user`); `ship.models.heavy` (default opus) only for a `spike-*` change or a brief whose Size line carries the tag `spike`, `protocol`, `format`, `journal` or `performance`; everything else `ship.models.default` (default sonnet), a new package or dependency included. "It feels big" is not a reason, and the integrator never overrides the router on its own.
- **The budget check.** With `ship.budget` (USD at API price per 5 hours, for the whole account), [`usage.py`](../scripts/usage.md) runs before each spawn. Over the budget nothing new is spawned; running workers finish, and you choose: wait, continue over the budget for this wave, or stop. With a 5-hour cap `/readiness` recorded for this wave, the check uses that cap instead of `ship.budget` (also when the key is not set) and asks nothing below it.
- **Integration, one change at a time,** in the order workers finish. A gate never holds up the others. Each integration: guard the checkout, rebase (the integrator resolves conflicts, never a worker), full checks in a slot, evidence and review (the reviewer is spawned with the description `review <id>`, so its cost counts for the change), fold the worker's `CLAUDE.md` notes in within `ship.claude_md_budget`, the `## Cost` section (`forecast.py actual`; beyond `ship.forecast.variance` with a category and a reason from the facts it prints), archive, fast-forward merge, quiet doc push, clean-up. The `Shipped` block shows the cost against the forecast.
- **Gates relayed.** A worker at a gate sets its `report.json` to `gate`; the integrator marks the Tracker row and shows you the gate block. Your answer goes back to that worker, or to a fresh one with `resume: <answer>` if it is gone. A gate the brief's `Pre-answered` line settles does not stop the worker: it applies the answer and records it under `## Agent decisions` ([Gates and review](../gates-and-review.md#pre-answered-gates)).
- **Resume after a restart.** `report.json` outlives the session. A worker whose agent is gone is resumed in its worktree with `resume: continue`; one that stopped at `proposed` gets its apply worker. Before that, [`ship-reap.sh`](../scripts/ship-reap.md) stops the test runners, browsers and servers it left behind. A resumed change is never claimed again.
- **Heavy commands only in a slot,** for the integrator and the workers alike: [`ship-check.sh`](../scripts/ship-check.md) or [`ship-lock.sh`](../scripts/ship-lock.md). See [Shared machine](../shared-machine.md).

The command shapes, as the integrator runs them:

```sh
scripts/wave-preflight.sh main
python3 -I scripts/route.py --parallel 2
python3 -I scripts/readiness.py check add-export add-sync
python3 -I scripts/forecast.py estimate add-export add-sync --freeze
python3 -I scripts/forecast.py model add-export
python3 -I scripts/usage.py --window --budget 150
python3 -I scripts/forecast.py actual add-export --write
scripts/ship-reap.sh --kill .claude/worktrees/<change-id>
```

## Files of a wave

All in the main checkout and ignored by git; the project's `.gitignore` must list `.claude/worktrees/` and `.claude/ship/`.

| Path | Holds |
|---|---|
| `.claude/worktrees/<change-id>/` | The worker's worktree |
| `.claude/ship/<change-id>/brief.md` | The context pack |
| `.claude/ship/<change-id>/boards/` | The board files, or the board images without a canvas |
| `.claude/ship/<change-id>/report.json` | The worker's state and result; it outlives the session |
| `.claude/ship/<change-id>/review.json` | The reviewer's verdict and findings |
| `.claude/ship/<change-id>/forecast.json` | The forecast frozen at the claim; the actual cost is measured against it |
| `.claude/ship/<change-id>/logs/` | Check logs of the worker and of the integration |

See [Files](../files.md).

## Rules for the whole run

- One doc writer: the integrator, and only at the claim, a gate, and after each integration. With a Markdown doc each of those writes is committed on the base at once.
- Integration only: work the wave did not ask for (drawing a board, fixing the base branch, cleaning up `CLAUDE.md`) is asked about and done in a subagent or after the wave.
- No orchestrator beyond this: waves are started by you; there is no unattended loop across days.

## Related

- [`ship-wave`](ship-wave.md), [`ship-change`](ship-change.md): the lanes that use this protocol.
- [`readiness`](readiness.md): settles a wave's questions before it starts.
- [`forecast.py`](../scripts/forecast.md): the model router, the frozen forecast and the `## Cost` section.
- [`ship-worker`](../agents/ship-worker.md), [`ship-reviewer`](../agents/ship-reviewer.md): the two subagents.
- [How it works](../how-it-works.md), [Gates and review](../gates-and-review.md), [Cost](../cost.md), [Shared machine](../shared-machine.md).
