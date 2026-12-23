# ship-worker

> Builds one OpenSpec change in its own git worktree from a context pack, up to just before archive. Two workers per change: one proposes and stops, a fresh one applies, verifies and collects evidence. Never touches the product doc.

| | |
|---|---|
| Kind | Subagent |
| Spawned by | The integrator of [`ship-wave`](../skills/ship-wave.md) and `/ship-change all` (the procedure is in the [`ship`](../skills/ship.md) skill). Never by you directly. |
| Model | Picked at each spawn by the model router, [`forecast.py`](../scripts/forecast.md) `model`: the Tracker's `Model` cell when you filled it; else `ship.models.heavy` (default opus) only for a `spike-*` change or a brief whose Size line carries the tag `spike`, `protocol`, `format`, `journal` or `performance`; everything else `ship.models.default` (default sonnet). The agent file has no `model:` line. See [Cost](../cost.md). |
| Tools | The agent file has no `tools:` line. |
| Gets | `change`, `worktree`, `pack`, `plugin`, `lang`, `resume` (`no`, `apply`, `continue` or your answer to a gate), `verify` |
| Writes | Code, tests and OpenSpec artifacts in its worktree, on branch `change/<id>`; `<pack>/report.json`; logs in `<pack>/logs/` |
| Source | [`agents/ship-worker.md`](../../agents/ship-worker.md) |

## Why a separate agent

- **Parallel work.** Each change of a wave is built in its own worktree at the same time. One context for all of them would grow without limit.
- **Small context.** Every call reads the whole context again, so a long worker costs more per step as it goes. The worker starts from a context pack of a few kB instead of the doc.
- **Two runs per change.** The propose run ends at `proposed`. A fresh worker with `resume: apply` starts from the brief and the change's artifacts, not from everything the first one read. See [Cost](../cost.md).
- **One writer.** The integrator in the main session is the only one who touches the doc, the base branch and `CLAUDE.md`. Workers only build.

## What it does

1. **Propose run** (`resume: no`). Reads `<pack>/brief.md` once and only the boards it names. Writes the OpenSpec artifacts with the OpenSpec CLI, in the project's language, from the brief. Each task names the file and symbol to change, so the apply run can start from `tasks.md`. Runs the self-check ([`change-check.py`](../scripts/change-check.md)), commits `<id>: propose`, sets `"status": "proposed"` and ends.
2. **Apply run** (`resume: apply`). Works through the tasks with a per-task check (`ship.ci_task`, or the tests of what it touched, inside a check slot). Commits after each task group. Then the full checks through [`ship-check.sh`](../scripts/ship-check.md).
3. **Verify.** Every task is done, every requirement has code and a test or scenario, the artifacts match the code.
4. **Evidence**, for a change you can see. Runs what shows the result, reads every image itself, compares it with the boards, and writes `## Evidence` in `design.md`.
5. **Final self-check** with `change-check.py --final`. Every red line except the missing review is its to fix.
6. **Stops before archive** with everything committed. The integrator reviews, archives and merges.

At a gate from the pack, it commits `WIP <id>: gate G<n>`, writes the gate under `## Gate` in `design.md`, sets `"status": "gate"` and ends its turn with the question. The integrator relays it to you and sends back the answer. Everything outside the gates the worker decides itself and records under `## Agent decisions`.

**Pre-answered gates.** The brief's `Pre-answered` line in the pack holds answers you gave before the wave, in [`readiness`](../skills/readiness.md) (for example `G2: may add the package X`). When the situation is the one a line names, the worker applies the answer, records `pre-answered G<n>: <answer>` under `## Agent decisions` and goes on without stopping. It covers only what it names. Money, accounts, contracts, secrets, the data of real users and a security warning are a gate even with a line that seems to cover them. See [Gates and review](../gates-and-review.md#pre-answered-gates).

With `resume: continue` it replaces a worker that died: it keeps what is committed and goes on from the first unticked task.

The commands it uses, with the real `ship:` values filled in:

```sh
python3 -I scripts/change-check.py <id> --pack <pack>
python3 -I scripts/change-check.py <id> --pack <pack> --final
scripts/ship-check.sh --logs <pack>/logs "ci=<ship.ci>" "ui=<scoped ship.ui.run>"
scripts/ship-lock.sh run --shared -- bash -c '<command>'
```

## Boundaries

What the agent file tells it never to do:

- Work outside its worktree and pack. Every shell command starts with `cd <worktree> &&`, git always runs as `git -C <worktree> …`, every file path is absolute.
- Read or edit the product doc (a Markdown doc's folder in the worktree is a stale copy) or the canvas; edit `CLAUDE.md` or `.claude/doc-state.json`. What a future agent should know goes to `## For CLAUDE.md` in `design.md`.
- `git switch` or `checkout` of another branch, `merge`, `rebase`, `push`, `openspec archive`, `git worktree`.
- Weaken a check: edit, copy or wrap a check script to skip or loosen tests, or change production code only to satisfy a test that pins a safety property.
- Stop a process it did not start, or pick a port by hand. A check gets its port from `SHIP_SLOT`.
- Run an exclusive or focus step from `ship.hooks`. Those are the integrator's.
- Replace a platform convention (navigation, tab bar, sheets, alerts, dark mode, text sizes) with its own. That is a design gate.
- Run a heavy command outside a slot. With `ship.heavy` set, [`heavy-gate.py`](../scripts/heavy-gate.md) refuses it. See [Shared machine](../shared-machine.md).

What [`worktree-gate.py`](../scripts/worktree-gate.md) enforces. It is a PreToolUse hook on Edit, Write, MultiEdit, NotebookEdit and Bash, and acts only when the hook input's `agent_type` ends in `ship-worker`:

| Refused | Detail |
|---|---|
| A file write outside its own worktree and pack | Edit, Write, MultiEdit or NotebookEdit of an absolute path not under `.claude/worktrees/<id>/` or `.claude/ship/<id>/` of its own change; another change's folders are refused too |
| The integrator's steps | `git push`, `git merge`, `git rebase`, `openspec archive`, wherever they run |
| A redirect into the main checkout | `> file` or `>> file` with an absolute path there, or in another change's worktree or pack |
| `CLAUDE.md` or the Markdown doc inside a worktree | Edit, Write, MultiEdit or NotebookEdit of the worktree's copy of `CLAUDE.md` or of the folder the `Product doc:` line names |
| `cd` outside the roots | `cd <absolute path>` to anywhere else |
| `git -C` outside the roots | `git -C <absolute path>` to anywhere else |
| `git` without `-C` | When no allowed `cd` came before it in the same command, because it would run in the main checkout |

It follows `bash -c '…'` up to three levels deep. It lets through what it cannot resolve: relative paths, paths with `$` variables, commands it cannot parse.

What the hook does not catch, so only the prompt holds it:

- Which change is the worker's own, when neither its description nor a pack's `report.json` says it: then every worktree and pack is allowed.
- A shell command that writes `CLAUDE.md` or the doc folder of its worktree, and a file written by a program (`tee`, `cp`, a script) or through a variable.
- `git switch` or `checkout` of another branch and `git worktree` inside the worktree.
- Stopping other processes.

## Output

`<pack>/report.json`. The integrator creates it at spawn (`agentId`, `startedAt`, `model`, `modelReason`: `default`, `user`, `spike`, `protocol`, `format`, `journal` or `performance`). The worker keeps the fields it did not set. `status` is `proposed`, `ready`, `gate` or `failed`. The full schema is in the [`ship` skill](../../skills/ship/SKILL.md).

```json
{
  "change": "add-export",
  "status": "ready",
  "tasks": { "done": 9, "total": 9 },
  "heartbeat": "2026-11-05T11:42:00+01:00",
  "touches": ["Sources/UI/ExportView.swift"],
  "evidence": [{"file": "out/ui/export.png", "shows": "export dialog, three pages, matches Export.Dialog"}],
  "review": "required — visible: the Tracker row names boards",
  "flaky": [],
  "notes": ""
}
```

Its final message is three lines: the status, tasks done of total, and the one thing the integrator must know.

## Related

- [`ship`](../skills/ship.md): the integrator, the spawn, the model rule, the report schema.
- [`ship-reviewer`](ship-reviewer.md): who looks at the result before archive.
- [How it works](../how-it-works.md), [Shared machine](../shared-machine.md), [Cost](../cost.md).
- [`worktree-gate.py`](../scripts/worktree-gate.md), [`ship-check.sh`](../scripts/ship-check.md), [`ship-lock.sh`](../scripts/ship-lock.md).
