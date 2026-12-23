---
name: ship-wave
description: Ship ready changes side by side — each built by its own ship-worker subagent in a git worktree, integrated one at a time on the base branch (checks, exclusive steps, archive, merge, quiet doc-push); gates are relayed to the user while the others keep going. Also runs ship-change all.
when_to_use: Only when the user explicitly asks for parallel or batch delivery — "in parallel", "run a wave", "ship those two at once", "/ship-wave"; in Slovak „paralelne“, „pusti vlnu“, „shipni tie dve naraz“ — or when ship-change all hands over to it. It starts several full agents, so never choose it on your own for a single change.
argument-hint: "[--parallel N] [--until-empty] [--dry-run] [<change-id> ...]"
---

# Ship a wave

Arguments: `$ARGUMENTS`. Load the bundled `ship` skill first and follow its Integrator section; this skill only sets its inputs (from the user's words when the arguments are empty: "those two" (sk „tie dve“) = the router's wave; "everything", "all", "all in parallel" (sk „všetko“, „všetky“, „paralelne všetky“) = `--until-empty` with N = `ship.parallel`: words never raise N). The user asking for it authorizes, for every change of the wave, what `/ship-change` authorizes for one: claiming it in the doc, planning artifacts, code, local commits on its branch, archive and a local fast-forward merge. It never pushes.

**Language and labels.** The names of tabs, columns, values and brief lines below are the English labels. The project's doc uses the labels of its language (`ship.lang`, listed by `preflight.py` under `vocab`): read and write those. Speak to the user in that language; write the doc and the OpenSpec artifacts in it (the workers get it as `lang:` in their prompt).

| Argument | Effect |
|---|---|
| `--parallel N` | at most N workers at once (default `ship.parallel`, else 2), never more than `ship.parallel`: a larger N is clamped with one line. `1` = one change after another, each in fresh workers (one proposes, one applies): what `/ship-change all` runs |
| `--until-empty` | after each integration, route again and start newly ready changes, until nothing is ready or every worker waits on a gate |
| change-ids | ship exactly these (each must be ready per the router; one that is not → say why and leave it out) |
| `--dry-run` | route, show the wave, the context packs that would be built and the worker models, and stop; writes nothing (no doc, no worktree, no branch) |

## Preconditions (stop and name what is missing)

- Everything `/ship-change` preflight needs (for a Claude Doc the connector; a Markdown doc needs none), plus in `openspec/config.yaml`, all optional: `ship.parallel` (the ceiling of workers at once); `ship.review_limit` (open `review` and `verify` rows at which the wave stops starting changes, default 8); `ship.models.review` (the reviewer's model; unset: `opus` when `ship.models.integrator` is set, else the session's model); `ship.models.integrator` and `ship.fresh_session` (below); `ship.slots` (heavy checks at once across worktrees and sessions, default 1); `ship.heavy` (a regex of heavy commands the hook keeps inside a slot); `ship.ui.scope` + `ship.ui.scope_env` (workers run only the UI tests their change touched) and `ship.ui.retry` (the second run of a red `ui`, e.g. only its failed tests); `ship.ci_task` (a fast, parallel-safe check workers run per task; without it they run the tests of what they touched); `ship.ci_exclusive: true` when `ship.ci` has timing suites; `exclusive: true` on `ship.hooks` entries that must never run twice at once, `focus: true` on those that take the keyboard, mouse or screen, `scope` + `scope_env` on those that can run a subset; `ship.env_error` (a regex of output that means the machine is not ready).
- `"<plugin>/scripts/wave-preflight.sh" <ship.base>` passes: `.gitignore` lists `.claude/worktrees/` and `.claude/ship/`, the main checkout is clean and on `ship.base` (a Markdown doc's uncommitted edits count: commit or stop), the integration commands have allow rules (the `ship` skill, Integrator step 1, says what to do when they do not). It also lists workers left from an earlier session, which the wave resumes first, and processes still running in worktrees, which the wave stops (`ship-reap.sh`) when no live worker owns them.
- `python3`, `jq` and `git` on the PATH.
- No inline `/ship-change` runs in the main checkout.

## The integrator's session (optional keys)

The integrator is this session: its model and its context are paid on every call of the wave. Without these keys nothing changes.

- **`ship.models.integrator`** (`sonnet`, `opus`): the model the project wants the integrator on. This session runs another family → before anything is claimed say so and stop: "This project integrates waves on <model>. Type `/model <model>`, then `<the same command>`." A skill cannot switch the model itself. When the user says to go on with this one, go on and say it in the report.
- **`ship.fresh_session: true`**: one wave per session, also with `--until-empty`. Start no change beyond the first N; when they are integrated (one at a gate stays with its report, the next session resumes it), print the report and end it with: "Next: `/clear`, then `<the same command>`" and the router's next ready changes. Everything the next session needs is in the doc, git and the packs.

## Recommended first run

`/ship-wave --dry-run`, then `/ship-wave --parallel 1` on one ready change, then `--parallel 2`. Each step proves one more part (packs and workers; then the lock and one-at-a-time integration).

## Report

In the user's language: one `Shipped` block per integrated change (as `/ship-change`, with its evidence and review), then one line per change still at a gate, then what now waits on the user (`/verify`, `/decide`, open `review` rows), then the router's next line.
