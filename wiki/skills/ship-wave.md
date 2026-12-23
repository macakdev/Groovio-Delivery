# ship-wave

> Ships ready changes side by side: each one is built by its own `ship-worker` subagents in a git worktree, and the main session integrates them one at a time on the base branch. Gates are relayed to you while the other workers keep going.

| | |
|---|---|
| Kind | Lane |
| Start | `/groovio-delivery:ship-wave [--parallel N] [--until-empty] [--dry-run] [<change-id> ...]`, or say "in parallel", "run a wave", "ship those two at once" |
| Starts on its own | Only when you ask for parallel or batch delivery, or when `ship-change all` hands over to it. It starts several full agents, so it is never chosen on the model's own initiative for a single change. |
| Reads | The product doc (through the snapshot), the router mirror, `report.json` of workers left from earlier sessions |
| Writes | The claim of every change in the doc, worktrees and context packs under `.claude/`, change branches, archives, fast-forwards of the base branch, and a quiet doc push after each integration. Never pushes. |
| Source | [`skills/ship-wave/SKILL.md`](../../skills/ship-wave/SKILL.md), which loads [`skills/ship/SKILL.md`](../../skills/ship/SKILL.md) |

## When to use it

- Several changes are ready and the router lists them under Parallel.
- You want everything ready shipped, N at a time, until nothing is left: "ship everything" means `--until-empty`.
- A wave from an earlier session was cut off: the next wave resumes its workers first.

Not for one change you want to watch in this conversation: use [`ship-change`](ship-change.md). Not for a quick fix: use [`fix`](fix.md).

## What happens

This lane only sets the inputs. The procedure is the [`ship`](ship.md) skill's integrator part. In short:

1. **Preflight.** The same checks as `ship-change`, plus [`wave-preflight.sh`](../scripts/wave-preflight.md): `.gitignore` lines, a clean main checkout on `ship.base`, and allow rules for the integration commands. Missing rules are shown once, with the offer to add them. It also finds workers and processes left from an earlier session; [`ship-reap.sh`](../scripts/ship-reap.md) stops processes no live worker owns.
2. **Choose the wave.** [`route.py`](../scripts/route.md) gives the Parallel list, at most N changes. Changes without a brief or paused are never started. In a project's first wave, or after more than a week without a shipped change, one change goes alone first and you see its result. **Your verification is asked here, once,** for every change in the wave that needs you, unless the brief already says it ("V3 after archive"). The answers [`readiness`](readiness.md) recorded with you (focus steps, a budget cap) come from [`readiness.py`](../scripts/readiness.md) `check` and are not asked again while the briefs and Tracker rows are unchanged and the record is under 7 days old.
3. **Packs, then the claim.** [`pack.py`](../scripts/pack.md) builds a context pack per change; a change whose pack warns of a missing brief, an undrawn board or an unaccepted decision leaves the wave. Then every change is claimed in one pass and one commit, and each change's forecast is frozen ([`forecast.py`](../scripts/forecast.md) `estimate --freeze`).
4. **Worktrees.** Each change gets its own worktree under `.claude/worktrees/`, on its change branch.
5. **Workers.** Each change gets two [`ship-worker`](../agents/ship-worker.md) subagents, one after the other: one proposes, a fresh one applies. Their model is the router's (`forecast.py model`, see [Cost](../cost.md)). With `ship.budget`, [`usage.py`](../scripts/usage.md) checks the 5-hour window before every spawn, against the cap `/readiness` recorded when there is one.
6. **Gates.** A worker that stops at a gate is shown to you in the same gate block as `ship-change`; several at once come on [one page](../scripts/decisions.md#the-page) you answer in one go. The others keep running. A gate the brief pre-answers does not stop the worker.
7. **Integrate, one at a time.** In the order workers finish: rebase, full checks in a slot ([`ship-check.sh`](../scripts/ship-check.md)), evidence and a [`ship-reviewer`](../agents/ship-reviewer.md) where required, the `## Cost` section against the frozen forecast, archive, fast-forward merge, quiet [`doc-push`](doc-push.md), clean-up.
8. **Next.** With `--until-empty`, each free place is filled with a newly ready change. Otherwise, and always with `ship.fresh_session: true`, the wave ends when it is integrated; the report then names `/clear` and the command that continues.

With `ship.models.integrator` set, a wave started in a session of another model says so and stops before step 3.

## Arguments

| Argument | Meaning |
|---|---|
| `--parallel N` | At most N workers at once. Default `ship.parallel`, else 2. Never more than `ship.parallel`: a larger N is clamped with one line. `1` ships one change after another, each in fresh workers; this is what `ship-change all` runs. |
| `--until-empty` | After each integration, route again and start newly ready changes, until nothing is ready or every worker waits on a gate. |
| `<change-id> ...` | Ship exactly these. Each must be ready per the router; one that is not is left out with the reason. |
| `--dry-run` | Route, show the wave, the packs that would be built and the worker models, and stop. Nothing is written. |

Words never raise N: "all in parallel" still means `ship.parallel` at a time.

## Before it starts

- Everything `ship-change` needs (the connector for a Claude Doc; a Markdown doc needs none).
- `python3`, `jq` and `git` on the PATH.
- No inline `ship-change` running in the main checkout.
- `.gitignore` lists `.claude/worktrees/` and `.claude/ship/`.

The optional `ship:` keys a wave reads are listed in the [SKILL.md](../../skills/ship-wave/SKILL.md) (`ship.budget` in the [`ship`](../../skills/ship/SKILL.md) skill) and in [Configuration](../configuration.md): `ship.parallel`, `ship.review_limit`, `ship.slots`, `ship.heavy`, `ship.models`, `ship.fresh_session`, `ship.budget`, the `ship.ui` scope and retry keys, and the `exclusive`, `focus` and `scope` options of `ship.hooks`.

## Recommended first run

1. `/groovio-delivery:readiness`: finds what would stop the wave, settles it with you in one sitting and shows what the wave will cost.
2. `/groovio-delivery:ship-wave --dry-run`: proves routing, the packs and the model choice.
3. `/groovio-delivery:ship-wave --parallel 1` on one ready change: proves the workers.
4. `--parallel 2`: proves the lock and integration one at a time.

## What you get

One `Shipped` block per integrated change (as in `ship-change`, with its evidence, review and cost against the forecast), one line per change still at a gate, what waits on you ([`verify`](verify.md), [`decide`](decide.md), open `review` rows), and the router's next line.

## Related

- [`ship`](ship.md): the integrator, worker and reviewer protocol this lane follows.
- [`readiness`](readiness.md): run it before a wave.
- [Cost](../cost.md): what a wave spends and how `ship.budget` limits it.
- [Shared machine](../shared-machine.md): check slots, the heavy-command gate, the reaper.
- [Troubleshooting](../troubleshooting.md): a worker that died, a wave cut off by a restart.
